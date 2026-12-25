"""PDS that keeps everything in memory."""

import contextlib
import functools
import secrets
import socket
import typing as t

from atproto_client import AsyncClient, Client, models
from atproto_server.async_server import AsyncXrpcServer
from atproto_server.events import EventLog
from atproto_server.http import XrpcRequest, XrpcResponse
from atproto_server.routing import Limits
from atproto_server.server import XrpcServer

from atproto_testing._pds_methods import get_methods
from atproto_testing._records import RecordValidator
from atproto_testing._socket import run_in_thread
from atproto_testing._state import PdsState
from atproto_testing.client import test_client
from atproto_testing.identities import Identities
from atproto_testing.sessions import Account, AccountStatus, Sessions

if t.TYPE_CHECKING:
    from atproto_lexicon.models import LexiconDoc

_DEFAULT_ACCESS_LIFETIME: t.Final = 2 * 60 * 60
_DEFAULT_REFRESH_LIFETIME: t.Final = 90 * 24 * 60 * 60
_DEFAULT_BLOB_UPLOAD_LIMIT: t.Final = 5 * 1024 * 1024
_MAX_JSON_BODY: t.Final = 150 * 1024
_PLC_PATH: t.Final = '/plc'

_Subscription = models.ComAtprotoSyncSubscribeRepos
_FunctionT = t.TypeVar('_FunctionT', bound=t.Callable[..., t.Any])


class MemoryPds:
    """PDS for tests of clients, of tools that write records, and of consumers of a firehose.

    .. code-block:: python

        pds = MemoryPds()
        alice = pds.create_account('alice.test')

        client = pds.client()
        client.login(alice.handle, alice.password)
        client.send_post('Hello')

    Both clients work without a network. For other programs :meth:`serve` opens a real socket.

    Args:
        lexicons: Lexicons of records to validate. Records of other types are checked with the models of the SDK.
        identities: Collection for the new accounts, to share them with other servers under test.
        access_lifetime: Seconds until an access token expires.
        refresh_lifetime: Seconds until a refresh token expires.
        blob_upload_limit: Size of a blob in bytes.

    Attributes:
        did: DID of the PDS itself.
        server: Server to mount or to pass to :func:`atproto_testing.subscribe`.

    Raises:
        :class:`atproto_lexicon.exceptions.LexiconCompilationError`: A lexicon refers to a missing one.
    """

    did: t.Final = 'did:web:pds.test'

    def __init__(
        self,
        *,
        lexicons: t.Iterable['LexiconDoc'] = (),
        identities: t.Optional[Identities] = None,
        access_lifetime: float = _DEFAULT_ACCESS_LIFETIME,
        refresh_lifetime: float = _DEFAULT_REFRESH_LIFETIME,
        blob_upload_limit: int = _DEFAULT_BLOB_UPLOAD_LIMIT,
    ) -> None:
        self._state = PdsState(
            self.did,
            Identities() if identities is None else identities,
            Sessions(self.did, access_lifetime, refresh_lifetime),
            RecordValidator(lexicons),
        )

        limits = Limits(json_body=_MAX_JSON_BODY, raw_body=blob_upload_limit)
        self.server: AsyncXrpcServer[None] = AsyncXrpcServer(validate_output='raise', limits=limits)
        self._sync_server: XrpcServer[None] = XrpcServer(validate_output='raise', limits=limits)
        for method in get_methods(self._state, self._create_account, limits):
            handler = self._lock_around(method.handler)
            self.server.add(method.module, handler, auth=method.auth, limits=method.limits)
            self._sync_server.add(method.module, handler, auth=method.auth, limits=method.limits)

    @property
    def url(self) -> str:
        """URL in the DID documents of the accounts. While :meth:`serve` runs, it is the URL of the socket."""
        return self._state.url

    @property
    def plc_url(self) -> str:
        """URL of a PLC directory that knows these accounts, such as for ``IdResolver(plc_url=...)``."""
        return f'{self._state.url}{_PLC_PATH}'

    @property
    def identities(self) -> Identities:
        """Collection whose resolvers know the accounts without a network."""
        return self._state.identities

    @property
    def events(self) -> EventLog[_Subscription.Message]:
        """Log behind ``com.atproto.sync.subscribeRepos``."""
        return self._state.events

    @property
    def access_lifetime(self) -> float:
        """Seconds until a new access token expires. Clients refresh a session 15 minutes before."""
        return self._state.sessions.access_lifetime

    @access_lifetime.setter
    def access_lifetime(self, seconds: float) -> None:
        self._state.sessions.access_lifetime = seconds

    @property
    def refresh_lifetime(self) -> float:
        """Seconds until a new refresh token expires."""
        return self._state.sessions.refresh_lifetime

    @refresh_lifetime.setter
    def refresh_lifetime(self, seconds: float) -> None:
        self._state.sessions.refresh_lifetime = seconds

    def create_account(
        self, handle: str, password: t.Optional[str] = None, *, email: t.Optional[str] = None
    ) -> Account:
        """Create an account with an empty repository.

        Args:
            handle: Handle of the account.
            password: Password for ``client.login()``. A random one by default.
            email: Email address, which also works as a login.

        Raises:
            :class:`ValueError`: The handle is malformed or taken.
        """
        return self._create_account(handle, password or secrets.token_urlsafe(), email)

    def update_handle(self, account: Account, handle: str) -> None:
        """Change the handle of an account, here and in its DID document. It sends ``#identity``.

        Raises:
            :class:`ValueError`: The handle is malformed or taken.
        """
        self._state.update_handle(account, handle)

    def set_status(self, account: Account, status: t.Optional[AccountStatus]) -> None:
        """Deactivate an account, take it down, or make it active again with :obj:`None`.

        It sends ``#account``. When a deactivated account becomes active, ``#identity`` and ``#sync`` follow.
        """
        self._state.set_status(account, status)

    def delete_account(self, account: Account) -> None:
        """Delete an account with its repository. It sends ``#account``."""
        self._state.delete_account(account)

    def client(self) -> Client:
        """Get a client that is connected to this PDS without a network. It is not logged in."""
        return test_client(self._sync_server)

    def async_client(self) -> AsyncClient:
        """Get an asynchronous client that is connected to this PDS without a network. It is not logged in."""
        return test_client(self.server)

    @contextlib.contextmanager
    def serve(self, host: str = '127.0.0.1', port: int = 0) -> t.Generator[str, None, None]:
        """Listen on a socket until the end of the block. It needs ``uvicorn``.

        The DID documents of all accounts point there in the meantime.

        Args:
            host: Address to listen on.
            port: Port to listen on. A free one by default.

        Yields:
            :obj:`str`: URL of the server.

        Raises:
            :class:`RuntimeError`: ``uvicorn`` is not installed.
        """
        is_ipv6 = ':' in host
        family = socket.AF_INET6 if is_ipv6 else socket.AF_INET
        listener = socket.create_server((host, port), family=family)
        with listener, run_in_thread(self.server.asgi(), listener):
            previous_url = self.url
            url_host = f'[{host}]' if is_ipv6 else host
            self._state.move(f'http://{url_host}:{listener.getsockname()[1]}')
            try:
                yield self.url
            finally:
                self._state.move(previous_url)

    def _create_account(self, handle: str, password: str, email: t.Optional[str]) -> Account:
        account = self._state.create_account(handle, password, email)
        for server in (self.server, self._sync_server):
            server.http_routes[f'{_PLC_PATH}/{account.did}'] = functools.partial(self._serve_did_doc, account.did)

        return account

    def _serve_did_doc(self, did: str, _: XrpcRequest) -> XrpcResponse:
        document = self.identities.resolver.resolve_without_validation(did)
        return XrpcResponse.from_json(document)

    def _lock_around(self, function: _FunctionT) -> _FunctionT:
        @functools.wraps(function)
        def call(*args: t.Any) -> t.Any:
            with self._state.lock:
                return function(*args)

        return t.cast('_FunctionT', call)
