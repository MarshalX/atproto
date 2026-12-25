"""Numbers about requests."""

import importlib
import typing as t
from dataclasses import dataclass

import typing_extensions as te

from atproto_server.middleware._base import Exchange, Observer


@dataclass(frozen=True)
class CallRecord:
    """One finished request.

    Attributes:
        method: Registered NSID or path. ``_unknown`` stands for all methods that the server does not have,
            ``_proxied`` for those that it passes to another service, and ``_health`` for the health check.
        status: HTTP status code. 101 is an accepted subscription, and 499 a client that did not wait.
        duration: Seconds until the response is ready to be sent.
    """

    method: str
    status: int
    duration: float


class Metrics(Observer):
    """Calls a function after each request. :func:`prometheus_metrics` creates one for Prometheus.

    Args:
        record: Function that takes a :class:`CallRecord`. It must not block.
    """

    def __init__(self, record: t.Callable[[CallRecord], object]) -> None:
        self._record = record

    @te.override
    def _observe(self, exchange: Exchange, status: int, duration: float) -> None:
        self._record(CallRecord(exchange.name, status, duration))


class MetricRegistry(te.Protocol):
    """Method used of ``prometheus_client.CollectorRegistry``."""

    def register(self, collector: t.Any, /) -> None: ...


def prometheus_metrics(registry: t.Optional[MetricRegistry] = None) -> Metrics:
    """Count requests and their durations for Prometheus.

    The metrics are ``xrpc_requests_total`` with the labels ``method`` and ``status``, and
    ``xrpc_request_duration_seconds`` with the label ``method``.

    Args:
        registry: ``CollectorRegistry`` to add the metrics to. The default one of ``prometheus_client`` if omitted.

    Raises:
        :class:`ModuleNotFoundError`: ``prometheus_client`` is not installed.
    """
    try:
        prometheus: t.Any = importlib.import_module('prometheus_client')
    except ModuleNotFoundError as e:
        raise ModuleNotFoundError(
            'Metrics for Prometheus need prometheus-client. Run: pip install prometheus-client'
        ) from e

    options: t.Dict[str, t.Any] = {} if registry is None else {'registry': registry}
    requests = prometheus.Counter('xrpc_requests', 'XRPC requests', ['method', 'status'], **options)
    durations = prometheus.Histogram(
        'xrpc_request_duration_seconds', 'Duration of XRPC requests', ['method'], **options
    )

    def record(call: CallRecord) -> None:
        requests.labels(call.method, str(call.status)).inc()
        durations.labels(call.method).observe(call.duration)

    return Metrics(record)
