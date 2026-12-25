"""Login of a web application with accounts of the AT Protocol."""

import hashlib
import hmac
import html
import json
import re
import secrets
import typing as t
from dataclasses import dataclass
from http import HTTPStatus
from urllib.parse import parse_qsl, unquote, urlsplit

import typing_extensions as te
from atproto_core._effects import Flow, call, run_flow, run_flow_async
from atproto_core._safe_http import get_origin
from atproto_oauth import _flow
from atproto_oauth.async_client import AsyncOAuthClient
from atproto_oauth.client import OAuthClient
from atproto_oauth.exceptions import (
    AuthMethodUnsatisfiableError,
    OAuthCallbackError,
    OAuthError,
    OAuthResolverError,
    TokenRefreshError,
    UnsafeUrlError,
)
from atproto_oauth.metadata import is_loopback_redirect_uri
from atproto_oauth.session import AsyncOAuthSession, OAuthSession

from atproto_server._pipeline import build_error_response, logger
from atproto_server.async_server import AsyncXrpcServer
from atproto_server.auth._cookies import BrowserCookie, SignedCookie
from atproto_server.auth.base import AsyncAuth, Auth
from atproto_server.exceptions import (
    ForbiddenError,
    InvalidRequestError,
    MissingCredentialsError,
    UpstreamError,
    XrpcServerError,
)
from atproto_server.http import CONTENT_TYPE_JSON, XrpcRequest, XrpcResponse, check_http_method
from atproto_server.server import XrpcServer

if t.TYPE_CHECKING:
    from atproto_server._base import ErrorCallback, ServerBase

__all__ = ['AsyncOAuthWebFlow', 'LoginFailure', 'OAuthWebFlow', 'SignedCookie']

_CONTENT_TYPE_FORM: t.Final = 'application/x-www-form-urlencoded'
_CONTENT_TYPE_HTML: t.Final = 'text/html; charset=utf-8'

_ATTEMPT_MAX_AGE: t.Final = 30 * 60
_MAX_FORM_SIZE: t.Final = 8 * 1024
_FORM_TIMEOUT: t.Final = 10.0
_MAX_FORM_FIELDS: t.Final = 16
_MAX_PATH_LEN: t.Final = 2048
_MAX_DESCRIPTION_LEN: t.Final = 200
# how many times a proxy or a browser may decode a path on the way
_MAX_DECODINGS: t.Final = 5

_SAFE_METHODS: t.Final = ('GET', 'HEAD', 'OPTIONS')
_URL_CHARACTERS_REGEX: t.Final = re.compile(r'[!-\[\]-~]+')
_PRIVATE_HEADERS: t.Final = {
    'cache-control': 'no-store',
    'referrer-policy': 'no-referrer',
    'x-content-type-options': 'nosniff',
}
_PAGE_POLICY: t.Final = "default-src 'none'; frame-ancestors 'none'"

_START_FAILED: t.Final = 'Could not start the login. Check the handle and try again.'
_LOGIN_FAILED: t.Final = 'The login failed. Please try again.'
_LOGIN_DENIED: t.Final = 'The login was not approved.'
_FOREIGN_LOGIN: t.Final = 'This login was not started in this browser, or it took too long. Please try again.'

_ClientT = t.TypeVar('_ClientT', bound=t.Union[OAuthClient, AsyncOAuthClient])
_Handler = t.Callable[[XrpcRequest], t.Any]
_AnswerFlow = t.Callable[[XrpcRequest], Flow[XrpcResponse]]


@dataclass(frozen=True)
class LoginFailure:
    """What an error page says. Escape every value: the last two come from the authorization server.

    Attributes:
        status: HTTP status code.
        message: Explanation for the user.
        error: OAuth error code.
        description: Description of the error.
    """

    status: int
    message: str
    error: t.Optional[str] = None
    description: t.Optional[str] = None


class _LoginError(InvalidRequestError):
    """The login cannot be completed."""

    def __init__(
        self, message: str, error: t.Optional[str] = None, description: t.Optional[str] = None, status: int = 400
    ) -> None:
        super().__init__(message, error='LoginFailed', status=status)
        self.oauth_error = error
        self.oauth_description = description


@dataclass(frozen=True)
class _LoginForm:
    identifier: str
    next_path: str


def is_local_path(value: str) -> bool:
    """Whether a redirect to the value stays in the application, whoever decodes it on the way."""
    if len(value) > _MAX_PATH_LEN or not _URL_CHARACTERS_REGEX.fullmatch(value):
        return False

    path = value.partition('?')[0].partition('#')[0]
    for _ in range(_MAX_DECODINGS):
        if not path.startswith('/') or path.startswith('//') or '\\' in path or not path.isprintable():
            return False

        decoded = unquote(path)
        if decoded == path:
            return True

        path = decoded

    return False


def _check_local_path(name: str, value: str) -> str:
    if not is_local_path(value):
        raise ValueError(f'{name} must be a path of this application, such as "/home": {value!r}')

    return value


def _get_content_type(request: XrpcRequest) -> str:
    return request.headers.get('content-type', '').partition(';')[0].strip().lower()


def _parse_form(content_type: str, body: bytes) -> t.Dict[str, t.Any]:
    try:
        text = body.decode('UTF-8')
        if content_type == CONTENT_TYPE_JSON:
            fields: t.Any = json.loads(text)
        else:
            fields = dict(parse_qsl(text, keep_blank_values=True, errors='strict', max_num_fields=_MAX_FORM_FIELDS))
    except (ValueError, RecursionError) as e:
        raise InvalidRequestError('Malformed login form') from e

    if not isinstance(fields, dict):
        raise InvalidRequestError('Malformed login form')

    return t.cast('t.Dict[str, t.Any]', fields)


def _hash_browser_id(browser_id: str) -> str:
    return hashlib.sha256(browser_id.encode('UTF-8')).hexdigest()


def _answer_document(request: XrpcRequest, document: t.Mapping[str, t.Any]) -> XrpcResponse:
    check_http_method(request, ('GET', 'HEAD'))
    return XrpcResponse.from_json(document)


def _build_page(failure: LoginFailure, home: str) -> str:
    details = ': '.join(filter(None, (failure.error, failure.description)))
    paragraph = f'<p>{html.escape(details)}</p>' if details else ''
    return (
        '<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>Login failed</title></head>'
        f'<body><h1>{html.escape(failure.message)}</h1>{paragraph}'
        f'<p><a href="{html.escape(home)}">Back to the application</a></p></body></html>'
    )


class _WebFlowBase(t.Generic[_ClientT]):
    def __init__(
        self,
        client: _ClientT,
        cookie: SignedCookie,
        server: 'ServerBase',
        *,
        after_login: str,
        after_logout: str,
        login_path: str,
        logout_path: str,
        mount: str,
        trusted_origins: t.Sequence[str],
        render_error: t.Optional[t.Callable[[LoginFailure], str]],
    ) -> None:
        self._client = client
        self._routes = server
        self._after_login = _check_local_path('after_login', after_login)
        self._after_logout = _check_local_path('after_logout', after_logout)
        self._mount = mount.rstrip('/')
        self._trusted_origins = frozenset(trusted_origins)
        self._render_error = render_error

        self._redirect_uri: str = client.client_metadata['redirect_uris'][0]
        self._is_secure = self._redirect_uri.startswith('https://')
        if not self._is_secure and not is_loopback_redirect_uri(self._redirect_uri):
            raise ValueError('A web application needs a redirect URI with "https", or "http" on a loopback address')

        self._session_cookie = BrowserCookie(cookie, cookie.name, cookie.max_age, is_secure=self._is_secure)
        self._attempt_cookie = BrowserCookie(
            cookie, f'{cookie.name}-login', _ATTEMPT_MAX_AGE, is_secure=self._is_secure
        )
        self._add_routes(login_path, logout_path)

    def _create_handler(self, answer_flow: _AnswerFlow) -> _Handler:
        raise NotImplementedError

    @property
    def http_routes(self) -> t.Mapping[str, _Handler]:
        """Handlers by path. ``server.http_routes.update(login.http_routes)`` adds them to an XRPC server."""
        return self._routes.http_routes

    def _add_routes(self, login_path: str, logout_path: str) -> None:
        self._add_handler(self._get_path(self._redirect_uri), self._create_handler(self._callback_flow))
        self._add_handler(_check_local_path('login_path', login_path), self._create_handler(self._login_flow))
        self._add_handler(_check_local_path('logout_path', logout_path), self._create_handler(self._logout_flow))

        metadata = self._client.client_metadata
        self._add_document(metadata['client_id'], lambda: self._client.client_metadata)
        if metadata.get('jwks_uri') is not None:
            self._add_document(metadata['jwks_uri'], lambda: self._client.jwks)

    def _add_document(self, url: str, get_document: t.Callable[[], t.Mapping[str, t.Any]]) -> None:
        """Serve a document that the metadata of the client refers to, unless another website has it."""
        if get_origin(url) == get_origin(self._redirect_uri):
            self._add_handler(self._get_path(url), lambda request: _answer_document(request, get_document()))

    def _add_handler(self, path: str, handler: _Handler) -> None:
        if path in self._routes.http_routes:
            raise ValueError(f'Path {path} is used twice')

        self._routes.http_routes[path] = handler

    def _get_path(self, url: str) -> str:
        """Get the path of a URL below the mount point."""
        path = urlsplit(url).path or '/'
        if not path.startswith(f'{self._mount}/'):
            raise ValueError(f'{url!r} is outside of the mount point {self._mount!r}')

        return path[len(self._mount) :]

    def _answer_flow(self, request: XrpcRequest, answer_flow: _AnswerFlow) -> Flow[XrpcResponse]:
        """Add the headers of a private response, and show errors in the form that the client understands."""
        try:
            response = yield from answer_flow(request)
        except XrpcServerError as e:
            is_json = _get_content_type(request) == CONTENT_TYPE_JSON
            response = build_error_response(e) if is_json else self._build_error_page(e)

        response.headers.update(_PRIVATE_HEADERS)
        return response

    def _build_error_page(self, error: XrpcServerError) -> XrpcResponse:
        failure = LoginFailure(error.status, error.public_message)
        if isinstance(error, _LoginError):
            failure = LoginFailure(error.status, error.message, error.oauth_error, error.oauth_description)

        headers = {**error.headers, 'content-type': _CONTENT_TYPE_HTML}
        if self._render_error is not None:
            return XrpcResponse(error.status, headers, self._render_error(failure).encode('UTF-8'))

        headers['content-security-policy'] = _PAGE_POLICY
        page = _build_page(failure, self._after_logout)
        return XrpcResponse(error.status, headers, page.encode('UTF-8'))

    def _login_flow(self, request: XrpcRequest) -> Flow[XrpcResponse]:
        check_http_method(request, ('POST',))
        self._check_same_origin(request)
        redirect_uri = self._pick_redirect_uri(request)
        form = yield from self._read_form_flow(request)

        browser_id = self._get_or_create_browser_id(request)
        state = json.dumps({'browser': _hash_browser_id(browser_id), 'next': form.next_path})
        try:
            url: str = yield call(self._client.authorize, form.identifier, state=state, redirect_uri=redirect_uri)
        except (OAuthResolverError, UnsafeUrlError) as e:
            logger.info('Could not start a login', exc_info=e)
            raise _LoginError(_START_FAILED) from e
        except OAuthError as e:
            logger.warning('Authorization server refused to start a login', exc_info=e)
            raise _LoginError(_LOGIN_FAILED, status=HTTPStatus.BAD_GATEWAY) from e

        # a script can not follow a redirect to another origin
        if _get_content_type(request) == CONTENT_TYPE_JSON:
            response = XrpcResponse.from_json({'url': url})
        else:
            response = XrpcResponse(HTTPStatus.SEE_OTHER, {'location': url})

        self._attempt_cookie.write(response, {'id': browser_id})
        return response

    def _get_or_create_browser_id(self, request: XrpcRequest) -> str:
        """Get the identifier that the logins in all tabs of a browser share."""
        attempt = self._attempt_cookie.read(request)
        return attempt['id'] if attempt else secrets.token_urlsafe(32)

    def _read_form_flow(self, request: XrpcRequest) -> Flow[_LoginForm]:
        content_type = _get_content_type(request)
        if content_type not in {CONTENT_TYPE_JSON, _CONTENT_TYPE_FORM}:
            raise InvalidRequestError(
                f'Send the login form as {_CONTENT_TYPE_FORM} or {CONTENT_TYPE_JSON}',
                status=HTTPStatus.UNSUPPORTED_MEDIA_TYPE,
            )

        body: bytes = yield call(self._routes.open_body(request, _MAX_FORM_SIZE, _FORM_TIMEOUT).read)
        fields = _parse_form(content_type, body)

        identifier = fields.get('identifier')
        if not isinstance(identifier, str) or not identifier.strip():
            raise InvalidRequestError('Enter a handle')

        next_path = fields.get('next') or self._after_login
        if not isinstance(next_path, str) or not is_local_path(next_path):
            raise InvalidRequestError('"next" must be a path of this application')

        return _LoginForm(identifier.strip().removeprefix('@'), next_path)

    def _callback_flow(self, request: XrpcRequest) -> Flow[XrpcResponse]:
        check_http_method(request, ('GET',))
        try:
            params = dict(parse_qsl(request.query, keep_blank_values=True, max_num_fields=_MAX_FORM_FIELDS))
        except ValueError as e:
            raise _LoginError(_LOGIN_FAILED) from e

        next_path = yield from self._check_attempt_flow(request, params)
        try:
            result = yield call(self._client.callback, params)
        except OAuthCallbackError as e:
            logger.info('Login failed', exc_info=e)
            message = _LOGIN_DENIED if e.error == 'access_denied' else _LOGIN_FAILED
            description = e.error_description
            raise _LoginError(message, e.error, description and description[:_MAX_DESCRIPTION_LEN]) from e
        except OAuthError as e:
            logger.warning('Could not store a login', exc_info=e)
            raise _LoginError(_LOGIN_FAILED, status=HTTPStatus.BAD_GATEWAY) from e

        session: t.Union[OAuthSession, AsyncOAuthSession] = result.session
        response = XrpcResponse(HTTPStatus.SEE_OTHER, {'location': next_path})
        self._session_cookie.write(response, {'did': session.did, 'id': session._data.login_id or ''})
        return response

    def _check_attempt_flow(self, request: XrpcRequest, params: t.Mapping[str, str]) -> Flow[str]:
        """Check that this browser started the login, before anything is done with the parameters.

        Returns:
            :obj:`str`: Path to go to after the login.
        """
        attempt = self._attempt_cookie.read(request)
        try:
            stored = yield call(self._client._state_store.get, _flow.get_callback_state_key(params))
            state = json.loads(_flow.load_state_data(params, stored).app_state or '') if stored else None
            if attempt and state and hmac.compare_digest(state['browser'], _hash_browser_id(attempt['id'])):
                next_path: str = state['next']
                return next_path
        except (OAuthCallbackError, ValueError, KeyError, TypeError) as e:
            logger.info('Callback does not belong to a login', exc_info=e)

        raise _LoginError(_FOREIGN_LOGIN)

    def _logout_flow(self, request: XrpcRequest) -> Flow[XrpcResponse]:
        check_http_method(request, ('POST',))
        self._check_same_origin(request)

        content = self._session_cookie.read(request)
        if content is not None:
            session = yield from self._restore_flow(content, False)
            if session is not None:
                yield call(self._client.revoke, session.did)

        response = XrpcResponse(HTTPStatus.SEE_OTHER, {'location': self._after_logout})
        self._session_cookie.clear(response)
        self._attempt_cookie.clear(response)
        return response

    def _authenticate_flow(self, request: XrpcRequest) -> Flow[t.Any]:
        content = self._session_cookie.read(request)
        # browsers let any page open a WebSocket, and its handshake is a GET request
        is_safe = request.method in _SAFE_METHODS and 'sec-websocket-version' not in request.headers
        if content is not None and not is_safe:
            self._check_same_origin(request)

        session = None if content is None else (yield from self._restore_flow(content, 'auto'))
        if session is None:
            # browsers send a cookie by themselves, so an old one means the same as none
            raise MissingCredentialsError('Login required', www_authenticate='Cookie')

        return session

    def _restore_flow(
        self, content: t.Mapping[str, str], refresh: '_flow.RefreshMode'
    ) -> Flow[t.Union[OAuthSession, AsyncOAuthSession, None]]:
        """Load the session that a cookie belongs to. There is none after a logout, even if the account is back."""
        try:
            session: t.Union[OAuthSession, AsyncOAuthSession] = yield call(
                self._client.restore, content['did'], refresh
            )
        except (TokenRefreshError, AuthMethodUnsatisfiableError):
            return None
        except OAuthError as e:
            raise UpstreamError('Could not refresh the OAuth session') from e

        is_same_login = hmac.compare_digest(session._data.login_id or '', content['id'])
        return session if is_same_login and content['id'] else None

    def _check_same_origin(self, request: XrpcRequest) -> None:
        """Refuse a request that a page of another site made the browser send."""
        origin = request.headers.get('origin')
        site = request.headers.get('sec-fetch-site')
        if origin in self._trusted_origins:
            return

        if site is not None:
            is_same = site in {'same-origin', 'none'}
        else:
            is_same = origin is None or origin == self._get_own_origin(request)

        if not is_same:
            raise ForbiddenError('Requests from other sites are not allowed')

    def _get_own_origin(self, request: XrpcRequest) -> str:
        # a proxy may hide the public address, and only development has no fixed one
        return get_origin(self._redirect_uri) if self._is_secure else f'http://{request.headers.get("host", "")}'

    def _pick_redirect_uri(self, request: XrpcRequest) -> str:
        """Get the redirect URI, on the port of the application when a loopback one has no port."""
        callback = urlsplit(self._redirect_uri)
        if self._is_secure:
            return self._redirect_uri

        try:
            address = urlsplit(self._get_own_origin(request))
            port = address.port
        except ValueError as e:
            raise InvalidRequestError('Invalid Host header') from e

        host = f'[{callback.hostname}]' if ':' in (callback.hostname or '') else callback.hostname
        if address.hostname != callback.hostname:
            # the browser would not send the cookie of this login to the callback
            raise InvalidRequestError(f'Open the application at http://{host}, not at another name of this computer')

        if callback.port is not None or port is None:
            return self._redirect_uri

        return callback._replace(netloc=f'{host}:{port}').geturl()


class _SessionAuth(Auth[OAuthSession]):
    def __init__(self, authenticate_flow: t.Callable[[XrpcRequest], Flow[OAuthSession]]) -> None:
        self._authenticate_flow = authenticate_flow

    @te.override
    def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> OAuthSession:
        return run_flow(self._authenticate_flow(request))


class _AsyncSessionAuth(AsyncAuth[AsyncOAuthSession]):
    def __init__(self, authenticate_flow: t.Callable[[XrpcRequest], Flow[AsyncOAuthSession]]) -> None:
        self._authenticate_flow = authenticate_flow

    @te.override
    async def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> AsyncOAuthSession:
        return await run_flow_async(self._authenticate_flow(request))


class OAuthWebFlow(_WebFlowBase[OAuthClient]):
    """Routes that log users of a web application in with their account of the AT Protocol, and out again.

    Mount it with ``mount_oauth`` of the adapter for your framework, and guard routes with :attr:`user`.
    The paths of the callback, the client metadata and the JWK Set come from the metadata of the client.

    - ``POST /oauth/login`` takes a form or JSON with ``identifier``, a handle or a DID, and optionally ``next``,
      the path to go to afterwards. It redirects to the authorization server. JSON is answered with ``{"url": ...}``.
    - ``POST /oauth/logout`` revokes the session of the account, which logs out all of its browsers.

    Both refuse other HTTP methods and requests from other sites, so that no link or foreign page logs anyone in or out.

    Args:
        client: OAuth client. Processes that serve one application must share its stores and its lock.
        cookie: Secret and lifetime of the cookie that keeps users logged in. It is only sent over HTTPS,
            unless the redirect URI is on a loopback address.
        after_login: Path to go to after a login.
        after_logout: Path to go to after a logout.
        login_path: Path of the login.
        logout_path: Path of the logout.
        mount: Path prefix that the whole application is served under, such as ``/app``. Paths that the application
            redirects to include it, ``login_path`` and ``logout_path`` do not.
        trusted_origins: Other origins whose pages may send requests with the cookie, such as ``https://example.com``.
        render_error: Returns the HTML of an error page. It must escape what it includes.
        on_error: Called with unexpected exceptions.

    Raises:
        :class:`ValueError`: A path leads out of the application, or the client has no redirect URI for a website.
    """

    def __init__(
        self,
        client: OAuthClient,
        cookie: SignedCookie,
        *,
        after_login: str = '/',
        after_logout: str = '/',
        login_path: str = '/oauth/login',
        logout_path: str = '/oauth/logout',
        mount: str = '',
        trusted_origins: t.Sequence[str] = (),
        render_error: t.Optional[t.Callable[[LoginFailure], str]] = None,
        on_error: t.Optional['ErrorCallback'] = None,
    ) -> None:
        self._server: XrpcServer[None] = XrpcServer(on_error=on_error)
        super().__init__(
            client,
            cookie,
            self._server,
            after_login=after_login,
            after_logout=after_logout,
            login_path=login_path,
            logout_path=logout_path,
            mount=mount,
            trusted_origins=trusted_origins,
            render_error=render_error,
        )
        #: Authentication that gives the session of the logged-in user. Pass it to the guard of your framework.
        #: Other sites can neither send requests that change something nor open a subscription with it.
        self.user: Auth[OAuthSession] = _SessionAuth(self._authenticate_flow)

    @te.override
    def _create_handler(self, answer_flow: _AnswerFlow) -> _Handler:
        def handle(request: XrpcRequest) -> XrpcResponse:
            return run_flow(self._answer_flow(request, answer_flow))

        return handle

    def handle_http_route(self, path: str, request: XrpcRequest) -> XrpcResponse:
        """Answer a request to one of :attr:`http_routes`."""
        return self._server.handle_http_route(path, request)


class AsyncOAuthWebFlow(_WebFlowBase[AsyncOAuthClient]):
    """Asynchronous counterpart of :class:`OAuthWebFlow`."""

    def __init__(
        self,
        client: AsyncOAuthClient,
        cookie: SignedCookie,
        *,
        after_login: str = '/',
        after_logout: str = '/',
        login_path: str = '/oauth/login',
        logout_path: str = '/oauth/logout',
        mount: str = '',
        trusted_origins: t.Sequence[str] = (),
        render_error: t.Optional[t.Callable[[LoginFailure], str]] = None,
        on_error: t.Optional['ErrorCallback'] = None,
    ) -> None:
        self._server: AsyncXrpcServer[None] = AsyncXrpcServer(on_error=on_error)
        super().__init__(
            client,
            cookie,
            self._server,
            after_login=after_login,
            after_logout=after_logout,
            login_path=login_path,
            logout_path=logout_path,
            mount=mount,
            trusted_origins=trusted_origins,
            render_error=render_error,
        )
        #: Authentication that gives the session of the logged-in user. Pass it to the guard of your framework.
        #: Other sites can neither send requests that change something nor open a subscription with it.
        self.user: AsyncAuth[AsyncOAuthSession] = _AsyncSessionAuth(self._authenticate_flow)

    @te.override
    def _create_handler(self, answer_flow: _AnswerFlow) -> _Handler:
        async def handle(request: XrpcRequest) -> XrpcResponse:
            return await run_flow_async(self._answer_flow(request, answer_flow))

        return handle

    async def handle_http_route(self, path: str, request: XrpcRequest) -> XrpcResponse:
        """Answer a request to one of :attr:`http_routes`."""
        return await self._server.handle_http_route(path, request)
