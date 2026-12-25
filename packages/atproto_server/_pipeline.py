"""How one call is served, without doing any I/O. Both servers run these flows."""

import functools
import logging
import typing as t
from collections import abc
from dataclasses import dataclass
from http import HTTPStatus

from atproto_client.exceptions import RequestErrorBase
from atproto_client.models.data_model import to_data_model_json
from atproto_client.models.dot_dict import DotDict
from atproto_core._effects import Call, Flow, call, call_blocking
from atproto_lexicon.method import Procedure, Query
from pydantic import BaseModel, ValidationError
from pydantic_core import from_json, to_json

from atproto_server._bodies import ProducedBodies
from atproto_server._calls import call_application, is_async_callable
from atproto_server._validation import describe_problems, parse_body, validate_strictly
from atproto_server.auth.base import NO_AUTH, authenticate_flow
from atproto_server.context import Context, get_original_failure, is_late, set_auth, set_deadline, set_failure
from atproto_server.exceptions import (
    AuthRequiredError,
    ForbiddenError,
    HandlerTimeoutError,
    InvalidRequestError,
    MethodNotImplementedError,
    NotFoundError,
    PayloadTooLargeError,
    RateLimitedError,
    UpstreamError,
    XrpcServerError,
)
from atproto_server.http import (
    CONTENT_TYPE_BINARY,
    CONTENT_TYPE_JSON,
    READ_METHODS,
    File,
    Headers,
    Redirect,
    Reply,
    XrpcRequest,
    XrpcResponse,
    check_http_method,
    open_file,
    read_file,
)
from atproto_server.middleware._base import (
    PROXIED_METHOD,
    UNKNOWN_METHOD,
    CallMiddleware,
    Exchange,
    NextAnswer,
    NextCall,
)
from atproto_server.routing import (
    HEALTH_NSID,
    PROXY_HEADER,
    AnyMiddleware,
    Limits,
    Route,
    find_route,
    normalize_nsid,
)

if t.TYPE_CHECKING:
    from atproto_server._base import ServerBase

logger = logging.getLogger('atproto_server')

AnyContext = Context[t.Any]
Inner = t.Callable[[AnyContext], t.Any]
InvokeFlow = t.Callable[['ServerBase', Route, AnyContext, t.List[t.Any]], Flow[XrpcResponse]]

_ANY_ENCODING: t.Final = '*/*'
_KNOWN_BODY_TYPES_COUNT: t.Final = 1024
_STATUSES_WITHOUT_BODY: t.Final = frozenset(
    {HTTPStatus.SWITCHING_PROTOCOLS, HTTPStatus.NO_CONTENT, HTTPStatus.NOT_MODIFIED}
)
_SINGLE_HEADERS: t.Final = frozenset({'content-type', 'content-length', 'location'})

# larger bodies are parsed in a thread, as they would hold the event loop
_MAX_INLINE_BODY: t.Final = 8 * 1024

# a server returns these for any method, so lexicons do not list them
_COMMON_ERRORS: t.Final = frozenset(
    error_type.default_error
    for error_type in (
        XrpcServerError,
        InvalidRequestError,
        AuthRequiredError,
        ForbiddenError,
        NotFoundError,
        PayloadTooLargeError,
        RateLimitedError,
        HandlerTimeoutError,
        UpstreamError,
        MethodNotImplementedError,
    )
) | {'InvalidToken'}


def handle_flow(server: 'ServerBase', request: XrpcRequest) -> Flow[XrpcResponse]:
    """Answer a request to a method or to the health check."""
    exchange = Exchange(request, _get_name(server, request))
    bodies = ProducedBodies(server)
    invoke_flow = functools.partial(_invoke_flow, bodies)

    def answer() -> Flow[XrpcResponse]:
        try:
            if request.nsid == HEALTH_NSID:
                response = yield from _check_health(server, request)
            else:
                route = _get_route(server, request)
                _check_transport(route, request)
                exchange.ctx = Context(route.method, request, None)
                response = yield from _call_with_middleware(server, route, exchange.ctx, bodies, invoke_flow)

            return _finish(server, request, response)
        except Exception as e:  # noqa: BLE001
            return (yield from _answer_error(server, request, exchange.ctx, e))

    return (yield from _answer_exchange(server, exchange, answer, bodies))


def handle_http_route_flow(server: 'ServerBase', path: str, request: XrpcRequest) -> Flow[XrpcResponse]:
    """Answer a request to one of the paths outside of XRPC."""
    bodies = ProducedBodies(server)

    def answer() -> Flow[XrpcResponse]:
        try:
            handler = server.http_routes.get(path)
            if handler is None:
                raise NotFoundError

            is_async = is_async_callable(handler)
            respond = bodies.keep_result(handler, is_async=is_async)
            response: XrpcResponse = yield from call_application(
                respond, request, is_async=is_async, on_result=bodies.keep
            )
            return _finish(server, request, _copy_response(response))
        except Exception as e:  # noqa: BLE001
            return (yield from _answer_error(server, request, None, e))

    exchange = Exchange(request, path if path in server.http_routes else UNKNOWN_METHOD)
    return (yield from _answer_exchange(server, exchange, answer, bodies))


def _get_name(server: 'ServerBase', request: XrpcRequest) -> str:
    if request.nsid == HEALTH_NSID:
        return HEALTH_NSID

    nsid = normalize_nsid(request.nsid)
    if nsid in server.routes:
        return nsid

    return PROXIED_METHOD if server.proxy is not None and PROXY_HEADER in request.headers else UNKNOWN_METHOD


def _answer_exchange(
    server: 'ServerBase',
    exchange: Exchange,
    answer: NextAnswer,
    bodies: ProducedBodies,
    opened: 't.Sequence[Subscribing]' = (),
) -> Flow[XrpcResponse]:
    request = exchange.request
    if server.trusted_proxies is not None:
        request.client = server.trusted_proxies.find_client(request.client, request.headers)

    for middleware in reversed(server.request_middleware):
        answer = functools.partial(middleware.request_flow, exchange, answer)

    try:
        response = yield from answer()
        is_accepted = bool(opened) and response.status == HTTPStatus.SWITCHING_PROTOCOLS
        unsent = bodies.settle(response, opened[0].messages if is_accepted else None)
    except GeneratorExit:
        raise
    except BaseException:
        unsent = bodies.finish()
        if unsent:
            yield call(server.close_bodies, unsent)
        raise

    if unsent:
        yield call(server.close_bodies, unsent)

    return response


@dataclass
class Subscribing:
    """Subscription before its connection is accepted.

    Attributes:
        messages: What the handler returned.
        ctx: Context of the call.
        limits: Limits of the method.
    """

    messages: t.Union[t.Iterable[t.Any], t.AsyncIterable[t.Any]]
    ctx: AnyContext
    limits: Limits


def open_subscription_flow(server: 'ServerBase', request: XrpcRequest) -> Flow[t.Union[XrpcResponse, Subscribing]]:
    """Do everything that precedes the first message of a subscription.

    Returns:
        The subscription, or the response that refuses it.
    """
    exchange = Exchange(request, _get_name(server, request))
    opened: t.List[Subscribing] = []
    bodies = ProducedBodies(server)

    def subscribe_flow(
        server: 'ServerBase', route: Route, ctx: AnyContext, arguments: t.List[t.Any]
    ) -> Flow[XrpcResponse]:
        handler = bodies.keep_result(route.handler, is_async=route.is_async)
        messages = yield from call_application(handler, *arguments, ctx, is_async=route.is_async, on_result=bodies.keep)
        if not isinstance(messages, (abc.Iterable, abc.AsyncIterable)):
            raise TypeError(f'{route.method.nsid} must return an iterator, not {type(messages).__name__}')

        opened.append(Subscribing(messages, ctx, _get_limits(server, route)))
        return XrpcResponse(HTTPStatus.SWITCHING_PROTOCOLS)

    def answer() -> Flow[XrpcResponse]:
        try:
            route = _get_route(server, request)
            if not route.is_subscription:
                raise InvalidRequestError(f'{route.method.nsid} is not a subscription')

            exchange.ctx = Context(route.method, request, None)
            response = yield from _call_with_middleware(server, route, exchange.ctx, bodies, subscribe_flow)
            return _finish(server, request, response)
        except Exception as e:  # noqa: BLE001
            return (yield from _answer_error(server, request, exchange.ctx, e))

    response = yield from _answer_exchange(server, exchange, answer, bodies, opened)
    return opened[0] if opened and response.status == HTTPStatus.SWITCHING_PROTOCOLS else response


def _get_route(server: 'ServerBase', request: XrpcRequest) -> Route:
    target = request.headers.get(PROXY_HEADER)
    if target is None:
        return find_route(server.routes, request.nsid)
    if server.proxy is None:
        raise MethodNotImplementedError(f'This server does not support the {PROXY_HEADER} header')
    if normalize_nsid(request.nsid) in server.routes:
        return find_route(server.routes, request.nsid)

    return server.proxy.create_route(target, request)


def _check_health(server: 'ServerBase', request: XrpcRequest) -> Flow[XrpcResponse]:
    check_http_method(request, READ_METHODS)
    if server.health is None:
        return XrpcResponse.from_json({'status': 'ok'})

    return XrpcResponse.from_json((yield from call_application(server.health)))


def _check_transport(route: Route, request: XrpcRequest) -> None:
    check_http_method(request, route.http_methods)
    if route.is_subscription:
        raise InvalidRequestError(
            f'{route.method.nsid} is only available over WebSocket',
            status=HTTPStatus.UPGRADE_REQUIRED,
            headers={'connection': 'Upgrade', 'upgrade': 'websocket'},
        )


def _call_with_middleware(
    server: 'ServerBase', route: Route, ctx: AnyContext, bodies: ProducedBodies, invoke_flow: InvokeFlow
) -> Flow[XrpcResponse]:
    chain = (*server.server_middleware, *route.middleware)
    if not chain:
        return (yield from _authenticate_and_invoke(server, route, ctx, invoke_flow))

    def call_method(ctx: AnyContext) -> t.Any:
        flow = _authenticate_and_invoke(server, route, ctx, invoke_flow)
        return server.run_inner(_explain_failures(server, ctx, flow))

    inner: Inner = call_method
    for middleware in reversed(chain):
        inner = _wrap(server, middleware, inner, bodies)

    return (yield from _call_inner(inner, bodies, ctx))


def _wrap(server: 'ServerBase', middleware: AnyMiddleware, inner: Inner, bodies: ProducedBodies) -> Inner:
    call_next = functools.partial(_call_inner, inner, bodies)
    if not isinstance(middleware, CallMiddleware):

        def call_inner(ctx: AnyContext) -> t.Any:
            return server.run_inner(call_next(ctx))

        return lambda ctx: middleware(ctx, call_inner)
    if middleware.is_after_auth:
        return inner

    return lambda ctx: server.run_inner(middleware.call_flow(ctx, call_next))


def _call_inner(inner: Inner, bodies: ProducedBodies, ctx: AnyContext) -> Flow[XrpcResponse]:
    response = yield call(inner, ctx)
    if not isinstance(response, XrpcResponse):
        raise TypeError(f'Middleware must return XrpcResponse, not {type(response).__name__}')

    if not isinstance(response.body, bytes):
        bodies.keep(response)

    return _copy_response(response)


def _authenticate_and_invoke(
    server: 'ServerBase', route: Route, ctx: AnyContext, invoke_flow: InvokeFlow
) -> Flow[XrpcResponse]:
    arguments = yield from _check_caller(server, route, ctx)
    chain = [
        middleware
        for middleware in (*server.server_middleware, *route.middleware)
        if isinstance(middleware, CallMiddleware) and middleware.is_after_auth
    ]
    if not chain:
        return (yield from invoke_flow(server, route, ctx, arguments))

    def invoke(ctx: AnyContext) -> Flow[XrpcResponse]:
        return _explain_failures(server, ctx, invoke_flow(server, route, ctx, arguments))

    call_next: NextCall = invoke
    for middleware in reversed(chain):
        call_next = functools.partial(middleware.call_flow, call_next=call_next)

    return (yield from call_next(ctx))


def _explain_failures(server: 'ServerBase', ctx: AnyContext, flow: Flow[XrpcResponse]) -> Flow[XrpcResponse]:
    """Let middleware see every failure as :class:`XrpcServerError`."""
    try:
        return (yield from flow)
    except XrpcServerError:
        raise
    except Exception as e:
        answer = _to_server_error(server, e)
        set_failure(ctx, answer, e)
        raise answer from e


def _to_server_error(server: 'ServerBase', error: Exception) -> XrpcServerError:
    if isinstance(error, XrpcServerError):
        return error

    for error_type in type(error).__mro__:
        mapper = server.error_mappers.get(error_type)
        if mapper is not None:
            answer: object = mapper(error)
            if not isinstance(answer, XrpcServerError):
                raise TypeError(f'Exception handler must return XrpcServerError, not {type(answer).__name__}')

            return answer

    return UpstreamError() if isinstance(error, RequestErrorBase) else XrpcServerError()


def _invoke_flow(
    bodies: ProducedBodies, server: 'ServerBase', route: Route, ctx: AnyContext, arguments: t.List[t.Any]
) -> Flow[XrpcResponse]:
    data = yield from _read_input(server, route, ctx.request)
    result = yield from _call_handler(server, route, ctx, bodies, [*arguments, *data])
    response = yield from _build_response(server, route, ctx, bodies, result)
    _add_headers(response.headers, ctx.response_headers)
    return response


def _call_handler(
    server: 'ServerBase', route: Route, ctx: AnyContext, bodies: ProducedBodies, arguments: t.List[t.Any]
) -> Flow[t.Any]:
    handler = bodies.keep_result(route.handler, is_async=route.is_async)
    flow = call_application(handler, *arguments, ctx, is_async=route.is_async, on_result=bodies.keep)
    timeout = _get_limits(server, route).handler_timeout
    if timeout is None:
        return (yield from flow)

    set_deadline(ctx, timeout)
    result = yield call(server.run_handler, flow, timeout)
    if is_late(ctx):
        raise HandlerTimeoutError

    set_deadline(ctx, None)
    return result


def _add_headers(headers: Headers, extra: Headers) -> None:
    for name, value in extra.multi_items():
        if name in _SINGLE_HEADERS:
            headers[name] = value
        else:
            headers.add(name, value)


def _check_caller(server: 'ServerBase', route: Route, ctx: AnyContext) -> Flow[t.List[t.Any]]:
    """Parse the parameters and authenticate the caller.

    Returns:
        :obj:`list`: The parameters, if the method has any.
    """
    params = route.params.parse(ctx.request.query, _get_limits(server, route).query_length)
    if route.auth is not NO_AUTH:
        set_auth(ctx, (yield from authenticate_flow(route.auth, ctx.request, route.method.nsid, params)))

    return [] if params is None else [params]


def _get_limits(server: 'ServerBase', route: Route) -> Limits:
    return server.limits if route.limits is None else route.limits


def _read_input(server: 'ServerBase', route: Route, request: XrpcRequest) -> Flow[t.List[t.Any]]:
    limits = _get_limits(server, route)
    method = route.method

    if not isinstance(method, Procedure) or method.input_encoding is None:
        body = server.open_body(request, limits.json_body, limits.body_timeout)
        if (yield call(body.read_chunk)):
            raise InvalidRequestError('Request body was provided when none was expected')

        return []

    _check_content_encoding(request)
    is_json = method.input_encoding == CONTENT_TYPE_JSON
    body = server.open_body(request, limits.json_body if is_json else limits.raw_body, limits.body_timeout)
    _check_content_type(request, method.input_encoding)
    if route.is_streamed:
        return [body]

    data: bytes = yield call(body.read)
    if not is_json or method.input is None or method.input is bytes:
        return [] if method.input is None else [data]

    is_large = len(data) > _MAX_INLINE_BODY
    if route.runtime is not None:
        return [(yield Call(route.runtime.parse_body, (data, limits), blocking=is_large))]

    return [(yield Call(parse_body, (method.input, data, limits), blocking=is_large))]


def _check_content_encoding(request: XrpcRequest) -> None:
    if request.headers.get('content-encoding', 'identity').strip().lower() != 'identity':
        raise InvalidRequestError(
            'Compressed request bodies are not supported', status=HTTPStatus.UNSUPPORTED_MEDIA_TYPE
        )


def _check_content_type(request: XrpcRequest, expected: str) -> None:
    content_type = _get_media_type(request.headers.get('content-type', CONTENT_TYPE_BINARY))
    if not _is_encoding_allowed(content_type, expected):
        raise InvalidRequestError(f'Wrong request encoding (Content-Type), expected {expected}')


def _get_media_type(content_type: str) -> str:
    return content_type.partition(';')[0].strip().lower()


def _is_encoding_allowed(encoding: str, expected: str) -> bool:
    if expected == _ANY_ENCODING:
        return '/' in encoding
    if expected.endswith('/*'):
        return encoding.startswith(expected[:-1])

    return encoding == expected.lower()


def _build_response(
    server: 'ServerBase', route: Route, ctx: AnyContext, bodies: ProducedBodies, result: object
) -> Flow[XrpcResponse]:
    method = t.cast('t.Union[Query[t.Any, t.Any], Procedure[t.Any, t.Any, t.Any]]', route.method)

    if isinstance(result, Redirect):
        headers = Headers(result.headers)
        headers['location'] = result.url
        return XrpcResponse(result.status, headers)

    reply = t.cast('Reply[object]', result) if isinstance(result, Reply) else Reply(result)
    body = reply.body
    if method.output_encoding is None:
        if body is not None:
            raise TypeError(f'{method.nsid} has no output, but the handler returned {type(body).__name__}')
        return XrpcResponse(headers=reply.headers)

    encoding = _choose_encoding(server, method.nsid, method.output_encoding, reply.encoding)
    if method.output is bytes:
        return (yield from _build_raw_response(server, ctx, bodies, encoding, reply.headers, body))

    response = XrpcResponse(headers=reply.headers, body=_serialize(server, route, method.output, body))
    response.headers['content-type'] = encoding
    return response


def _build_raw_response(
    server: 'ServerBase', ctx: AnyContext, bodies: ProducedBodies, encoding: str, headers: Headers, result: object
) -> Flow[XrpcResponse]:
    if isinstance(result, File):
        encoding = _choose_encoding(server, ctx.method.nsid, encoding, result.encoding)
        file, size = yield call_blocking(open_file, result.path)
        headers = Headers([*headers.multi_items(), *result.headers.multi_items()])
        headers['content-length'] = str(size)
        result = read_file(file, size)

    headers['content-type'] = CONTENT_TYPE_BINARY if encoding.endswith('/*') else encoding
    if isinstance(result, (bytes, bytearray, memoryview)):
        return XrpcResponse(headers=headers, body=bytes(result))
    if isinstance(result, (str, abc.Mapping)) or not isinstance(result, (abc.Iterable, abc.AsyncIterable)):
        raise TypeError(f'{ctx.method.nsid} has raw output, but the handler returned {type(result).__name__}')

    def report(error: Exception) -> t.Any:
        return server.run_inner(_report(server, ctx, error))

    stream = server.open_response(result, report)
    bodies.replace(result, stream)
    yield call(stream.start)
    return XrpcResponse(headers=headers, body=stream)


def _choose_encoding(server: 'ServerBase', nsid: str, declared: str, chosen: t.Optional[str]) -> str:
    if chosen is None:
        return declared

    if not _is_encoding_allowed(_get_media_type(chosen), declared):
        _report_invalid_output(server, nsid, 'encoding differs from the lexicon')

    return chosen


def _serialize(server: 'ServerBase', route: Route, output: object, result: object) -> bytes:
    nsid = route.method.nsid
    if not isinstance(result, (BaseModel, DotDict, dict)):
        raise TypeError(f'{nsid} has JSON output, but the handler returned {type(result).__name__}')

    body = to_data_model_json(t.cast('t.Union[BaseModel, DotDict, t.Dict[str, t.Any]]', result)).encode('utf-8')
    if server.validate_output != 'off' and isinstance(output, type) and issubclass(output, BaseModel):
        _validate_output(server, nsid, output, body)
    elif server.validate_output != 'off' and route.runtime is not None:
        problem = route.runtime.find_output_problem(from_json(body))
        if problem is not None:
            _report_invalid_output(server, nsid, problem)

    return body


def _validate_output(server: 'ServerBase', nsid: str, output: t.Type[BaseModel], body: bytes) -> None:
    try:
        validate_strictly(output, from_json(body))
        return
    except ValidationError as e:
        problems = describe_problems(e, 'output')

    _report_invalid_output(server, nsid, problems)


def _report_invalid_output(server: 'ServerBase', nsid: str, problems: str) -> None:
    message = f'Invalid output of {nsid}: {problems}'
    if server.validate_output == 'raise':
        raise ValueError(message)
    if server.validate_output == 'log':
        logger.warning(message)


def _copy_response(response: XrpcResponse) -> XrpcResponse:
    """Get a response that can be changed, as an application may return the same object every time."""
    return XrpcResponse(response.status, response.headers, response.body)


def _finish(server: 'ServerBase', request: XrpcRequest, response: XrpcResponse) -> XrpcResponse:
    """Make the response ready to be sent."""
    response.headers.validate()
    if not isinstance(response.body, bytes):
        response.body = _check_body(server, response.body)
    if isinstance(response.body, bytes) and response.status not in _STATUSES_WITHOUT_BODY:
        response.headers['content-length'] = str(len(response.body))
    if request.method == 'HEAD':
        response.body = b''

    return response


@functools.lru_cache(_KNOWN_BODY_TYPES_COUNT)
def _is_iterable(body_type: t.Type[object], is_async: bool) -> bool:
    kinds = (abc.Iterable, abc.AsyncIterable) if is_async else abc.Iterable
    return issubclass(body_type, kinds) and not issubclass(body_type, (str, abc.Mapping))


def _check_body(server: 'ServerBase', body: object) -> t.Any:
    """Refuse what an adapter cannot send while an error can still be answered."""
    if isinstance(body, (bytearray, memoryview)):
        return bytes(body)

    if not _is_iterable(type(body), server.is_async):
        raise TypeError(f'Response body must be bytes or an iterable of them, not {type(body).__name__}')

    return body


def _answer_error(
    server: 'ServerBase', request: XrpcRequest, ctx: t.Optional[AnyContext], error: Exception
) -> Flow[XrpcResponse]:
    answer = yield from explain_error_flow(server, ctx, error)
    try:
        response = build_error_response(answer)
        response.headers.validate()
    except Exception as e:  # noqa: BLE001
        response = build_error_response((yield from explain_error_flow(server, ctx, e)))

    if request.method == 'HEAD':
        response.body = b''

    return response


def explain_error_flow(server: 'ServerBase', ctx: t.Optional[AnyContext], error: Exception) -> Flow[XrpcServerError]:
    """Convert any exception to the error that the client gets, and report it when the server is to blame."""
    try:
        answer = _to_server_error(server, error)
    except Exception as e:  # noqa: BLE001
        error, answer = e, XrpcServerError()

    if ctx is not None:
        error = get_original_failure(ctx, error)

    if answer.status >= HTTPStatus.INTERNAL_SERVER_ERROR and not isinstance(answer, MethodNotImplementedError):
        yield from _report(server, ctx, error)
    if server.debug and ctx is not None and answer.error not in {*_COMMON_ERRORS, *ctx.method.errors}:
        logger.warning('Error %s is not in the lexicon of %s', answer.error, ctx.method.nsid)

    return answer


def build_error_response(error: XrpcServerError) -> XrpcResponse:
    """Get the response that tells the client about an error."""
    body = to_json({'error': error.error, 'message': error.public_message})
    return XrpcResponse(
        error.status, {**error.headers, 'content-type': CONTENT_TYPE_JSON, 'content-length': str(len(body))}, body
    )


def _report(server: 'ServerBase', ctx: t.Optional[AnyContext], error: Exception) -> Flow[None]:
    """Tell the owner of the server about a failure that the client only sees as a status."""
    name, request_id = (ctx.method.nsid, ctx.request.id) if ctx else ('a request', None)
    logger.error('Failed to serve %s', name, exc_info=error, extra={'request_id': request_id})
    if server.on_error is None:
        return

    try:
        yield from call_application(server.on_error, error, ctx)
    except Exception:
        logger.exception('on_error failed')
