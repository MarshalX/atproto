"""Traces of requests."""

import contextlib
import importlib
import logging
import typing as t
from http import HTTPStatus
from types import TracebackType

import typing_extensions as te
from atproto_core._effects import Flow

from atproto_server.http import XrpcRequest, XrpcResponse
from atproto_server.middleware._base import Exchange, NextAnswer, RequestMiddleware

logger = logging.getLogger('atproto_server')

SetStatus: te.TypeAlias = t.Callable[[int], object]
OpenSpan: te.TypeAlias = t.Callable[[XrpcRequest, str], t.ContextManager[SetStatus]]


class Tracing(RequestMiddleware):
    """Opens a span around each request. :func:`opentelemetry_tracing` creates one for OpenTelemetry.

    A failure of the span is logged and does not affect the response.

    Args:
        open_span: Function that takes the request and the name of the method, and returns a context manager.
            Entering it gives a function for the HTTP status code. Names are the same as in :class:`CallRecord`.
    """

    def __init__(self, open_span: OpenSpan) -> None:
        self._open_span = open_span

    @te.override
    def request_flow(self, exchange: Exchange, call_next: NextAnswer) -> Flow[XrpcResponse]:
        with _Span(self._open_span, exchange) as set_status:
            response = yield from call_next()
            set_status(response.status)
            return response


class _Span:
    """Span whose failures are only logged."""

    def __init__(self, open_span: OpenSpan, exchange: Exchange) -> None:
        self._open_span = open_span
        self._exchange = exchange
        self._stack = contextlib.ExitStack()
        self._set_status: t.Optional[SetStatus] = None

    def __enter__(self) -> SetStatus:
        try:
            span = self._open_span(self._exchange.request, self._exchange.name)
            self._set_status = self._stack.enter_context(span)
        except Exception:
            logger.exception('Tracing failed')

        return self._describe

    def __exit__(
        self,
        error_type: t.Optional[t.Type[BaseException]],
        error: t.Optional[BaseException],
        traceback: t.Optional[TracebackType],
    ) -> None:
        try:
            self._stack.__exit__(error_type, error, traceback)
        except Exception:
            logger.exception('Tracing failed')

    def _describe(self, status: int) -> None:
        if self._set_status is None:
            return

        try:
            self._set_status(status)
        except Exception:
            logger.exception('Tracing failed')


class TracerSource(te.Protocol):
    """Method used of ``opentelemetry.trace.TracerProvider``."""

    def get_tracer(
        self,
        name: str,
        version: t.Optional[str] = None,
        schema_url: t.Optional[str] = None,
        attributes: t.Any = None,
        /,
    ) -> t.Any: ...


def opentelemetry_tracing(tracer_provider: t.Optional[TracerSource] = None) -> Tracing:
    """Trace requests with OpenTelemetry. A span continues the trace of the client, if the request names one.

    Args:
        tracer_provider: ``TracerProvider`` to use. The global one if omitted.

    Raises:
        :class:`ModuleNotFoundError`: ``opentelemetry-api`` is not installed.
    """
    try:
        trace: t.Any = importlib.import_module('opentelemetry.trace')
        propagate: t.Any = importlib.import_module('opentelemetry.propagate')
    except ModuleNotFoundError as e:
        raise ModuleNotFoundError(
            'Tracing with OpenTelemetry needs opentelemetry-api. Run: pip install opentelemetry-api'
        ) from e

    tracer = trace.get_tracer('atproto_server', tracer_provider=tracer_provider)

    @contextlib.contextmanager
    def open_span(request: XrpcRequest, name: str) -> t.Generator[SetStatus, None, None]:
        attributes = {'rpc.system': 'xrpc', 'rpc.method': name}
        parent = propagate.extract(dict(request.headers))
        with tracer.start_as_current_span(
            name, context=parent, kind=trace.SpanKind.SERVER, attributes=attributes
        ) as span:

            def set_status(status: int) -> None:
                span.set_attribute('http.response.status_code', status)
                if status >= HTTPStatus.INTERNAL_SERVER_ERROR:
                    span.set_status(trace.StatusCode.ERROR)

            yield set_status

    return Tracing(open_span)
