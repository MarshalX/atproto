import typing as t
from dataclasses import dataclass
from urllib.parse import urlsplit

import httpx
import pytest

from tests.test_atproto_server.conformance.app import Probe, build_server
from tests.test_atproto_server.conformance.harness import Feature, Harness, find_harnesses

_HARNESSES = find_harnesses()


@dataclass
class RunningApp:
    """Application under test.

    Attributes:
        url: URL of the root, without a trailing slash.
        mount: Path prefix of the application.
        http: Client for the root.
        probe: What happened inside of the application.
        harness: Adapter that serves it.
    """

    url: str
    mount: str
    http: httpx.Client
    probe: Probe
    harness: Harness

    @property
    def address(self) -> t.Tuple[str, int]:
        url = urlsplit(self.url)
        assert url.hostname is not None
        assert url.port is not None
        return url.hostname, url.port


def pytest_generate_tests(metafunc: pytest.Metafunc) -> None:
    """Run a case with every harness that has the features that it needs."""
    if 'harness' not in metafunc.fixturenames:
        return

    needed = set(getattr(metafunc.function, 'needed_features', ()))
    if not needed & {Feature.WEBSOCKET, Feature.WEBSOCKET_REFUSAL}:
        needed.add(Feature.HTTP)

    suitable = [harness for harness in _HARNESSES if needed <= harness.features]
    metafunc.parametrize('harness', suitable, indirect=True, ids=lambda harness: harness.name, scope='module')


@pytest.fixture(scope='module')
def harness(request: pytest.FixtureRequest) -> Harness:
    return t.cast('Harness', request.param)


@pytest.fixture(scope='module')
def mount() -> str:
    return ''


@pytest.fixture(scope='module')
def _shared_app(harness: Harness, mount: str, tmp_path_factory: pytest.TempPathFactory) -> t.Iterator[RunningApp]:
    for module in harness.requires:
        pytest.importorskip(module)

    file = tmp_path_factory.mktemp('files') / 'video.bin'
    file.write_bytes(b'0123456789' * 20_000)

    probe = Probe(str(file))
    server = build_server(probe, is_async=harness.is_async)
    with (
        harness.serve(server, mount) as url,
        httpx.Client(base_url=url + mount, timeout=None) as http,
    ):
        yield RunningApp(url, mount, http, probe, harness)


@pytest.fixture
def app(_shared_app: RunningApp) -> t.Iterator[RunningApp]:
    probe = _shared_app.probe
    probe.release.clear()
    probe.errors.clear()
    probe.requests.clear()
    while not probe.events.empty():
        probe.events.get()

    yield _shared_app
    probe.release.set()
