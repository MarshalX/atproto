import typing as t

import pytest
import typing_extensions as te
from atproto_indexer import _run
from atproto_subscription.websocket import WebsocketClientBase

from .harness import Runner, WebSocketServer

MakeRunner = t.Callable[..., Runner]
MakeServer = t.Callable[..., WebSocketServer]


@pytest.fixture(params=['sync', 'async'])
def make_runner(request: pytest.FixtureRequest) -> MakeRunner:
    kind: str = request.param

    def make(source: t.Any, **options: t.Any) -> Runner:
        return Runner(kind == 'async', source, **options)

    return make


@pytest.fixture
def make_server(monkeypatch: pytest.MonkeyPatch) -> t.Iterator[MakeServer]:
    def reconnect_soon(_: object) -> float:
        return 0.01

    monkeypatch.setattr(WebsocketClientBase, '_get_reconnection_delay', reconnect_soon)
    servers = []

    def make(*scripts: t.Any, **options: t.Any) -> WebSocketServer:
        server = WebSocketServer(*scripts, **options)
        servers.append(server)
        return server

    yield make

    for server in servers:
        server.close()


@pytest.fixture
def delivered(monkeypatch: pytest.MonkeyPatch) -> t.List[t.Any]:
    """Deliveries as the schedule gets them."""
    deliveries: t.List[t.Any] = []

    class NotedSchedule(_run.Schedule[t.Any]):
        @te.override
        def add(self, delivery: t.Any) -> None:
            deliveries.append(delivery)
            super().add(delivery)

    monkeypatch.setattr(_run, 'Schedule', NotedSchedule)
    return deliveries
