import typing as t
from enum import Enum

import typing_extensions as te
from httpx import Headers

from atproto_client._response_limit import set_max_response_size
from atproto_client.exceptions import RequestErrorBase
from atproto_client.models.common import XrpcError
from atproto_client.models.utils import get_model_as_dict, get_model_as_json
from atproto_client.request import AsyncRequest, Request, RequestBase, Response

if t.TYPE_CHECKING:
    from atproto_client.models.base import ModelBase, ParamsModelBase

# TODO(MarshalX): Generate async version automatically!


class InvokeType(Enum):
    QUERY = 'query'
    PROCEDURE = 'procedure'


_BASE_API_URL = 'https://bsky.social/xrpc'

_METHOD_NOT_SERVED_STATUSES = frozenset({404, 501})
_METHOD_NOT_SERVED_ERRORS = frozenset({'MethodNotImplemented', 'XRPCNotSupported'})

_CONTENT_TYPE_JSON = 'application/json'
_DEFAULT_CONTENT_TYPE = _CONTENT_TYPE_JSON
_CONTENT_TYPE_BINARY = 'application/octet-stream'
_ENCODING_ANY = '*/*'


def _handle_kwargs(kwargs: t.Dict[str, t.Any]) -> None:
    """Mutates input data."""
    headers = Headers(kwargs.get('headers'))  # case-insensitive dict

    content_type = headers.get('Content-Type', _DEFAULT_CONTENT_TYPE)
    # set content type from lexicon only if it's not set by user
    if 'Content-Type' not in headers and 'input_encoding' in kwargs:
        content_type = kwargs['input_encoding']
        if content_type == _ENCODING_ANY:
            # the PDS does not match `*/*` against OAuth blob scopes
            content_type = _CONTENT_TYPE_BINARY
        headers['Content-Type'] = content_type

    data = kwargs.get('data')
    if content_type == _CONTENT_TYPE_JSON and data and not isinstance(data, bytes):
        kwargs['content'] = get_model_as_json(kwargs.pop('data'))

    if kwargs.get('params'):
        kwargs['params'] = get_model_as_dict(kwargs['params'])

    # set headers back
    kwargs['headers'] = dict(headers.items())

    # pop non-request kwargs
    kwargs.pop('input_encoding', None)
    kwargs.pop('output_encoding', None)


def _answers_with_file(invoke_type: InvokeType, output_encoding: t.Optional[str]) -> bool:
    """Return whether the output of a method is declared as something else than JSON.

    Every query has an output, so one without a declaration was called by hand and may download a file.
    A procedure without a declaration has no output.
    """
    if output_encoding is None:
        return invoke_type is InvokeType.QUERY

    return output_encoding != _CONTENT_TYPE_JSON


def is_method_not_served(error: BaseException) -> bool:
    """Return whether the server answered that it does not serve the method, rather than that the call failed."""
    if not isinstance(error, RequestErrorBase) or error.response is None:
        return False

    if error.response.status_code in _METHOD_NOT_SERVED_STATUSES:
        return True

    content = error.response.content
    return isinstance(content, XrpcError) and content.error in _METHOD_NOT_SERVED_ERRORS


def _handle_base_url(base_url: t.Optional[str] = None) -> str:
    if base_url is None:
        return _BASE_API_URL

    if not base_url.endswith('/xrpc'):
        return f'{base_url.rstrip("/")}/xrpc'

    return base_url


class _ClientCommonMethodsMixin:
    def __init__(self, base_url: t.Optional[str] = None) -> None:
        self._base_url = _handle_base_url(base_url)

    @property
    def request(self) -> RequestBase:
        raise NotImplementedError

    def _new_instance(self) -> te.Self:
        """Construct a fresh client with this client's base URL and a clone of its request."""
        raise NotImplementedError

    def _inherit_clone_state(self, original: te.Self) -> None:
        """Take over the state a freshly constructed clone must share with the client it was cloned from."""

    def clone(self) -> te.Self:
        """Clone the client instance.

        Used to customize atproto proxy and set of labeler services.

        Returns:
            Cloned client instance.
        """
        cloned = self._new_instance()
        cloned._inherit_clone_state(self)
        return cloned

    def update_base_url(self, base_url: t.Optional[str] = None) -> None:
        """Update XRPC base URL.

        Typically used for switching between PDSs.

        Args:
            base_url: New base URL.
                Defaults to bsky.social.
        """
        self._base_url = _handle_base_url(base_url)

    def _get_max_json_response_size(self) -> t.Optional[int]:
        """Return the limit of the size of responses that applies only to methods that do not answer with a file."""
        return None

    def _limit_response(self, invoke_type: InvokeType, kwargs: t.Dict[str, t.Any]) -> None:
        max_size = self._get_max_json_response_size()
        if max_size is not None and not _answers_with_file(invoke_type, kwargs.get('output_encoding')):
            set_max_response_size(kwargs, max_size)

    def _build_url(self, nsid: str) -> str:
        return f'{self._base_url}/{nsid}'


class ClientBase(_ClientCommonMethodsMixin):
    """Low-level methods are here."""

    def __init__(self, base_url: t.Optional[str] = None, request: t.Optional[Request] = None) -> None:
        super().__init__(base_url)

        if request is None:
            request = Request()

        self._request = request

    @property
    @te.override
    def request(self) -> Request:
        return self._request

    @te.override
    def _new_instance(self) -> te.Self:
        return type(self)(base_url=self._base_url, request=self.request.clone())

    def invoke_query(
        self,
        nsid: str,
        params: t.Optional['ParamsModelBase'] = None,
        data: t.Optional[t.Union['ModelBase', bytes]] = None,
        **kwargs: t.Any,
    ) -> Response:
        return self._invoke(InvokeType.QUERY, url=self._build_url(nsid), params=params, data=data, **kwargs)

    def invoke_procedure(
        self,
        nsid: str,
        params: t.Optional['ParamsModelBase'] = None,
        data: t.Optional[t.Union['ModelBase', bytes]] = None,
        **kwargs: t.Any,
    ) -> Response:
        return self._invoke(InvokeType.PROCEDURE, url=self._build_url(nsid), params=params, data=data, **kwargs)

    def _invoke(self, invoke_type: InvokeType, **kwargs: t.Any) -> Response:
        self._limit_response(invoke_type, kwargs)
        _handle_kwargs(kwargs)

        if invoke_type is InvokeType.QUERY:
            return self.request.get(**kwargs)
        return self.request.post(**kwargs)


class AsyncClientBase(_ClientCommonMethodsMixin):
    """Low-level methods are here."""

    def __init__(self, base_url: t.Optional[str] = None, request: t.Optional[AsyncRequest] = None) -> None:
        super().__init__(base_url)

        if request is None:
            request = AsyncRequest()

        self._request = request

    @property
    @te.override
    def request(self) -> AsyncRequest:
        return self._request

    @te.override
    def _new_instance(self) -> te.Self:
        return type(self)(base_url=self._base_url, request=self.request.clone())

    async def invoke_query(
        self,
        nsid: str,
        params: t.Optional['ParamsModelBase'] = None,
        data: t.Optional[t.Union['ModelBase', bytes]] = None,
        **kwargs: t.Any,
    ) -> Response:
        return await self._invoke(InvokeType.QUERY, url=self._build_url(nsid), params=params, data=data, **kwargs)

    async def invoke_procedure(
        self,
        nsid: str,
        params: t.Optional['ParamsModelBase'] = None,
        data: t.Optional[t.Union['ModelBase', bytes]] = None,
        **kwargs: t.Any,
    ) -> Response:
        return await self._invoke(InvokeType.PROCEDURE, url=self._build_url(nsid), params=params, data=data, **kwargs)

    async def _invoke(self, invoke_type: InvokeType, **kwargs: t.Any) -> Response:
        self._limit_response(invoke_type, kwargs)
        _handle_kwargs(kwargs)

        if invoke_type is InvokeType.QUERY:
            return await self.request.get(**kwargs)
        return await self.request.post(**kwargs)
