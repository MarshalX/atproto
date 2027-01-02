import asyncio
import threading
import typing as t
from datetime import timedelta
from functools import cached_property

import typing_extensions as te
from atproto_core.exceptions import AtProtocolError

from atproto_client.client.base import _ClientCommonMethodsMixin, _handle_base_url
from atproto_client.client.methods_mixin.time import TimeMethodsMixin
from atproto_client.client.session import (
    AsyncSessionChangeCallback,
    Session,
    SessionChangeCallback,
    SessionDispatcher,
    SessionEvent,
    SessionResponse,
    get_session_pds_endpoint,
)
from atproto_client.exceptions import LoginRequiredError

if t.TYPE_CHECKING:
    from atproto_client.client.auth import AuthSession


class SessionMethodsMixin(TimeMethodsMixin, _ClientCommonMethodsMixin):
    def __init__(self, *args: t.Any, **kwargs: t.Any) -> None:
        super().__init__(*args, **kwargs)
        self._session_dispatcher = SessionDispatcher()
        self._register_auth_headers_source()

    @property
    def _session(self) -> t.Optional[Session]:
        return self._session_dispatcher.session

    @property
    def _auth_session(self) -> t.Optional['AuthSession']:
        return self._session_dispatcher.auth_session

    @property
    def _session_did(self) -> t.Optional[str]:
        auth_session = self._auth_session
        if auth_session is not None:
            return auth_session.did

        return None if self._session is None else self._session.did

    @te.override
    def _get_max_json_response_size(self) -> t.Optional[int]:
        return self._session_dispatcher.get_max_json_response_size()

    @te.override
    def _build_url(self, nsid: str) -> str:
        auth_session = self._auth_session
        if auth_session is None:
            return super()._build_url(nsid)

        # read on every request so that every clone follows the account to another PDS
        return f'{_handle_base_url(auth_session.pds_endpoint)}/{nsid}'

    @te.override
    def _inherit_clone_state(self, original: te.Self) -> None:
        super()._inherit_clone_state(original)

        # the request was cloned with the original's auth headers source already in place,
        # so the throwaway dispatcher the constructor registered is swapped for the shared one
        self._unregister_auth_headers_source()
        self._session_dispatcher = original._session_dispatcher
        self._register_auth_headers_source()

    def _register_auth_headers_source(self) -> None:
        request = self.request
        source = self._session_dispatcher.get_auth_headers
        if source not in request._additional_header_sources:
            request.add_additional_headers_source(source)

        request.set_auth_source(self._session_dispatcher.get_httpx_auth)
        request.set_max_response_size_source(self._session_dispatcher.get_max_response_size)
        request.set_network_policy_source(self._session_dispatcher.get_network_policy)

    def _unregister_auth_headers_source(self) -> None:
        sources = self.request._additional_header_sources
        source = self._session_dispatcher.get_auth_headers
        if source in sources:
            sources.remove(source)

    def _should_refresh_session(self) -> bool:
        if not self._session or not self._session.access_jwt_payload or not self._session.access_jwt_payload.exp:
            raise LoginRequiredError

        expired_at = self.get_time_from_timestamp(self._session.access_jwt_payload.exp)
        expired_at = expired_at - timedelta(minutes=15)  # let's update the token a bit earlier than required

        return self.get_current_time() > expired_at

    def _set_or_update_session(self, session: SessionResponse, pds_endpoint: str) -> 'Session':
        current_session = self._session
        if current_session is None:
            current_session = Session(
                access_jwt=session.access_jwt,
                refresh_jwt=session.refresh_jwt,
                did=session.did,
                handle=session.handle,
                pds_endpoint=pds_endpoint,
            )
            self._session_dispatcher.set_session(current_session)
        else:
            current_session.access_jwt = session.access_jwt
            current_session.refresh_jwt = session.refresh_jwt
            current_session.did = session.did
            current_session.handle = session.handle
            current_session.pds_endpoint = pds_endpoint

        return current_session

    def _set_session_common(self, session: SessionResponse, current_pds: str) -> Session:
        pds_endpoint = get_session_pds_endpoint(session)
        if not pds_endpoint:
            # current_pds ends with xrpc endpoint, but this is not a problem
            # overhead is only 4-5 symbols in the exported session string
            pds_endpoint = current_pds

        self._update_pds_endpoint(pds_endpoint)
        return self._set_or_update_session(session, pds_endpoint)

    def _get_access_auth_headers(self) -> t.Dict[str, str]:
        return self._session_dispatcher.get_auth_headers()

    def _get_refresh_auth_headers(self) -> t.Dict[str, str]:
        return self._session_dispatcher.get_refresh_auth_headers()

    def _update_pds_endpoint(self, pds_endpoint: str) -> None:
        self.update_base_url(pds_endpoint)

    def export_session_string(self) -> str:
        """Export session string.

        Note:
            This method is useful for storing the session and reusing it later.

        Warning:
            You should use it if you create the client instance often.
            Because of server rate limits for `createSession`.
            Rate limited by handle.
            30/5 min, 300/day.

        Attention:
            You must export session at the end of the Client`s life cycle!
            Alternatively, you can subscribe to the session change event.
            Use :py:meth:`~atproto_client.client.methods_mixin.session.SessionDispatchMixin.on_session_change`
            to register handler.

        Example:
            >>> from atproto import Client
            >>> # the first time login with login and password
            >>> client = Client()
            >>> client.login('login', 'password')
            >>> session_string = client.export_session_string()
            >>> # store session_string somewhere.
            >>> # for example, in env and next time use it for login
            >>> client2 = Client()
            >>> client2.login(session_string=session_string)

        Returns:
            :obj:`str`: Session string.
        """
        if self._auth_session is not None:
            raise AtProtocolError(
                'An OAuth session can not be exported as a session string. '
                'It is kept in the session store of the OAuth client; restore it from there.'
            )

        if not self._session:
            raise LoginRequiredError

        return self._session.export()


class SessionDispatchMixin(SessionMethodsMixin):
    def __init__(self, *args: t.Any, **kwargs: t.Any) -> None:
        super().__init__(*args, **kwargs)
        self._refresh_lock = threading.Lock()

    def on_session_change(self, callback: SessionChangeCallback) -> None:
        """Register a callback for session change event.

        Args:
            callback: A callback to be called when the session changes.
                The callback must accept two arguments: event and session.

        Note:
            Possible events: `SessionEvent.IMPORT`, `SessionEvent.CREATE`, `SessionEvent.REFRESH`.

        Tip:
            You should save the session string to persistent storage
            on `SessionEvent.CREATE` and `SessionEvent.REFRESH` event.

        Example:
            >>> from atproto import Client, SessionEvent, Session
            >>>
            >>> client = Client()
            >>>
            >>> @client.on_session_change
            >>> def on_session_change(event: SessionEvent, session: Session):
            >>>     print(event, session)
            >>>
            >>> # or you can use this syntax:
            >>> # client.on_session_change(on_session_change)

        Returns:
            :obj:`None`
        """
        self._session_dispatcher.on_session_change(callback)

    def _call_on_session_change_callbacks(self, event: SessionEvent) -> None:
        self._session_dispatcher.dispatch_session_change(event)


class AsyncSessionDispatchMixin(SessionMethodsMixin):
    @cached_property
    def _refresh_lock(self) -> asyncio.Lock:
        # on Python 3.9 a lock can only be created in the event loop that uses it
        return asyncio.Lock()

    def on_session_change(self, callback: t.Union['AsyncSessionChangeCallback', 'SessionChangeCallback']) -> None:
        """Register a callback for session change event.

        Args:
            callback: A callback to be called when the session changes.
                The callback must accept two arguments: event and session.

        Note:
            Possible events: `SessionEvent.IMPORT`, `SessionEvent.CREATE`, `SessionEvent.REFRESH`.

        Note:
            You can register both synchronous and asynchronous callbacks.

        Tip:
            You should save the session string to persistent storage
            on `SessionEvent.CREATE` and `SessionEvent.REFRESH` event.

        Example:
            >>> from atproto import AsyncClient, SessionEvent, Session
            >>>
            >>> client = AsyncClient()
            >>>
            >>> @client.on_session_change
            >>> async def on_session_change(event: SessionEvent, session: Session):
            >>>     print(event, session)
            >>>
            >>> # or you can use this syntax:
            >>> # client.on_session_change(on_session_change)

        Returns:
            :obj:`None`
        """
        self._session_dispatcher.on_session_change(callback)

    async def _call_on_session_change_callbacks(self, event: SessionEvent) -> None:
        await self._session_dispatcher.dispatch_session_change_async(event)
