import asyncio
import base64
import json
import threading
import time
import typing as t
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest
import typing_extensions as te
from atproto_client import models
from atproto_core.cid import CID
from atproto_indexer import AccountEvent, HandlerError, IdentityEvent, InvalidRecord, TapError, TapSource, tap
from atproto_subscription.websocket import WebsocketClientBase
from websockets.sync.server import serve

from .conftest import MakeRunner, MakeServer
from .harness import WebSocketServer, wait_until

Post = models.AppBskyFeedPost
_CID = 'bafyreidwaivazkwu67xztlmuobx35hs2lnfh3kolmgfmucldvhd3sgzcqi'


def record_frame(number: int, rkey: str = 'a', action: str = 'create', did: str = 'did:plc:alice') -> str:
    record: t.Dict[str, t.Any] = {
        'live': False,
        'did': did,
        'rev': '3kb3fge5lm32x',
        'collection': 'app.bsky.feed.post',
        'rkey': rkey,
        'action': action,
    }
    if action != 'delete':
        record['cid'] = _CID
        record['record'] = {'$type': 'app.bsky.feed.post', 'text': rkey, 'createdAt': '2026-12-05T00:00:00.000Z'}

    return json.dumps({'id': number, 'type': 'record', 'record': record})


def identity_frame(number: int, is_active: bool, status: str) -> str:
    identity = {'did': 'did:plc:alice', 'handle': 'alice.test', 'is_active': is_active, 'status': status}
    return json.dumps({'id': number, 'type': 'identity', 'identity': identity})


def acks(server: WebSocketServer) -> t.List[int]:
    messages = [json.loads(message) for message in server.received]
    assert all(message['type'] == 'ack' for message in messages)
    return [message['id'] for message in messages]


def test_events_are_acknowledged_after_their_handlers(
    make_runner: MakeRunner, make_server: MakeServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    server = make_server(
        [
            record_frame(1),
            record_frame(2, action='delete'),
            identity_frame(3, True, 'active'),
            identity_frame(4, False, 'takendown'),
        ]
    )
    runner = make_runner(TapSource(server.url.replace('ws:', 'http:') + '/', password='secret'))  # noqa: S106
    seen: t.List[t.Any] = []
    handled_before_ack: t.List[int] = []
    to_ack = tap._to_ack

    def note_ack(position: int) -> str:
        handled_before_ack.append(len(seen))
        return to_ack(position)

    monkeypatch.setattr(tap, '_to_ack', note_ack)
    runner.on(Post, seen.append)
    runner.on_delete(Post, seen.append)
    runner.indexer.on_identity(runner.adapt(seen.append))
    runner.indexer.on_account(runner.adapt(seen.append))
    runner.run_until(lambda: len(acks(server)) == 4)

    assert handled_before_ack == [1, 2, 4, 6]
    assert acks(server) == [1, 2, 3, 4]
    assert server.paths == ['/channel']
    assert server.headers[0]['Authorization'] == 'Basic ' + base64.b64encode(b'admin:secret').decode()
    created, deleted, *others = seen
    assert (created.record.text, str(created.cid), created.live) == ('a', _CID, False)
    assert deleted.rkey == 'a'
    assert others == [
        IdentityEvent('did:plc:alice', 'alice.test'),
        AccountEvent('did:plc:alice', active=True),
        IdentityEvent('did:plc:alice', 'alice.test'),
        AccountEvent('did:plc:alice', active=False, status='takendown'),
    ]


def change_record(frame: str, **changes: t.Any) -> str:
    message = json.loads(frame)
    message['record'].update(changes)
    return json.dumps(message)


def test_a_record_that_tap_can_not_decode_is_invalid(make_runner: MakeRunner, make_server: MakeServer) -> None:
    server = make_server([change_record(record_frame(1, 'broken'), record=None), record_frame(2, 'b')])
    runner = make_runner(TapSource(server.url))
    seen: t.List[t.Any] = []
    runner.on(Post, seen.append)
    runner.on_delete(Post, seen.append)
    runner.indexer.on_invalid(runner.adapt(seen.append))
    runner.run_until(lambda: len(acks(server)) == 2)

    invalid, valid = seen
    assert isinstance(invalid, InvalidRecord)
    assert (invalid.rkey, invalid.record, str(invalid.error)) == ('broken', None, 'could not be decoded')
    assert valid.rkey == 'b'
    assert runner.indexer.stats.invalid == 1


def test_links_and_bytes_are_those_of_dag_cbor(make_runner: MakeRunner, make_server: MakeServer) -> None:
    record = {
        '$type': 'com.example.note',
        'items': [{'link': {'$link': _CID}, 'data': {'$bytes': 'AAEC'}, 'empty': {'$bytes': ''}}],
        'no link': {'$link': 'nonsense'},
        'no bytes': {'$bytes': 1},
        'map': {'$link': _CID, 'more': 1},
    }
    server = make_server([change_record(record_frame(1), collection='com.example.note', record=record)])
    runner = make_runner(TapSource(server.url))
    seen: t.List[t.Any] = []
    runner.on('com.example.note', seen.append)
    runner.run_until(lambda: seen)

    assert seen[0].record == {
        **record,
        'items': [{'link': CID(_CID), 'data': b'\x00\x01\x02', 'empty': b''}],
    }


def test_a_failed_event_is_not_acknowledged(make_runner: MakeRunner, make_server: MakeServer) -> None:
    server = make_server([record_frame(1), record_frame(2, 'poison')])
    runner = make_runner(TapSource(server.url), max_retries=0)

    def handle(event: t.Any) -> None:
        if event.rkey == 'poison':
            wait_until(lambda: acks(server) == [1])
            raise ValueError

    runner.on(Post, handle)
    with pytest.raises(HandlerError):
        runner.run_until(lambda: False)

    assert acks(server) == [1]


def test_events_sent_again_while_they_are_handled_are_handled_once(
    make_runner: MakeRunner, make_server: MakeServer
) -> None:
    server = make_server([record_frame(1)], [record_frame(1), record_frame(2, 'b', did='did:plc:bob')], closes=True)
    runner = make_runner(TapSource(server.url))
    release = threading.Event()
    seen: t.List[str] = []

    def handle(event: t.Any) -> None:
        if event.rkey == 'a':
            assert release.wait(20)

        seen.append(event.rkey)

    runner.on(Post, handle)
    runner.start()
    wait_until(lambda: seen == ['b'])
    release.set()
    wait_until(lambda: len(acks(server)) == 2)
    runner.stop()

    assert seen == ['b', 'a']


def test_acknowledgements_made_while_disconnected_are_sent_later(
    make_runner: MakeRunner, make_server: MakeServer, monkeypatch: pytest.MonkeyPatch
) -> None:
    def wait_a_second(_: object) -> float:
        return 1.0

    monkeypatch.setattr(WebsocketClientBase, '_get_reconnection_delay', wait_a_second)
    server = make_server([record_frame(1)], [record_frame(1), record_frame(2, 'b')], closes=True)
    runner = make_runner(TapSource(server.url))
    seen: t.List[str] = []

    def handle(event: t.Any) -> None:
        if event.rkey == 'a':
            # the server closes the connection right after the event
            time.sleep(0.5)

        seen.append(event.rkey)

    runner.on(Post, handle)
    runner.run_until(lambda: len(acks(server)) == 2)

    assert seen == ['a', 'b']
    assert sorted(acks(server)) == [1, 2]


def test_deliveries_have_the_size_of_their_frames(
    make_runner: MakeRunner, make_server: MakeServer, delivered: t.List[t.Any]
) -> None:
    frame = record_frame(1)
    server = make_server([frame])
    runner = make_runner(TapSource(server.url))
    runner.on(Post, lambda _: None)
    runner.run_until(lambda: acks(server))

    assert [delivery.size for delivery in delivered] == [len(frame)]


def test_malformed_events_are_passed_over(
    make_runner: MakeRunner, make_server: MakeServer, caplog: pytest.LogCaptureFixture
) -> None:
    unknown = json.dumps({'id': 1, 'type': 'new'})
    server = make_server(['{', '[]', unknown, record_frame(2, action='rename'), record_frame(3)])
    runner = make_runner(TapSource(server.url))
    runner.on(Post, lambda _: None)
    runner.run_until(lambda: acks(server))

    assert acks(server) == [3]
    assert caplog.text.count('malformed event of Tap') == 4


def test_a_wrong_password_is_fatal(make_runner: MakeRunner) -> None:
    server = serve(lambda _: None, '127.0.0.1', 0, process_request=lambda connection, _: connection.respond(401, 'no'))
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    runner = make_runner(TapSource(f'http://127.0.0.1:{server.socket.getsockname()[1]}'))

    with pytest.raises(TapError, match='401'):
        runner.run_until(lambda: False)

    server.shutdown()
    thread.join()


@pytest.mark.parametrize('url', ['localhost:2480', 'ftp://localhost', 'http://'])
def test_the_url_is_checked(url: str) -> None:
    with pytest.raises(ValueError, match='url must be'):
        TapSource(url)


class _TapApi:
    """Local HTTP server that notes the requests."""

    def __init__(self) -> None:
        self.status = 200
        self.requests: t.List[t.Tuple[str, t.Optional[str], t.List[str]]] = []
        api = self

        class Handler(BaseHTTPRequestHandler):
            def do_POST(self) -> None:
                body = json.loads(self.rfile.read(int(self.headers['content-length'])))
                api.requests.append((self.path, self.headers['authorization'], body['dids']))
                self.send_response(api.status)
                self.send_header('content-length', '0')
                self.end_headers()

            @te.override
            def log_message(self, format: str, *args: t.Any) -> None:
                pass

        self._server = HTTPServer(('127.0.0.1', 0), Handler)
        self.url = f'http://127.0.0.1:{self._server.server_port}'
        self._thread = threading.Thread(target=self._server.serve_forever, daemon=True)
        self._thread.start()

    def close(self) -> None:
        self._server.shutdown()
        self._server.server_close()
        self._thread.join(20)


@pytest.fixture
def api() -> t.Iterator[_TapApi]:
    server = _TapApi()
    yield server
    server.close()


@pytest.fixture(params=['sync', 'async'])
def manage(request: pytest.FixtureRequest) -> t.Callable[..., None]:
    def call(source: TapSource, action: str, dids: t.Any) -> None:
        if request.param == 'sync':
            getattr(source, f'{action}_repos')(dids)
        else:
            asyncio.run(getattr(source, f'{action}_repos_async')(dids))

    return call


def test_accounts_are_added_and_removed(manage: t.Callable[..., None], api: _TapApi) -> None:
    dids = [f'did:web:{number}.test' for number in range(1500)]
    source = TapSource(f'{api.url.replace("http:", "ws:")}/tap/', password='secret')  # noqa: S106
    manage(source, 'add', iter(dids))
    manage(source, 'remove', dids[:1])
    manage(source, 'add', [])

    authorization = f'Basic {base64.b64encode(b"admin:secret").decode()}'
    assert api.requests == [
        ('/tap/repos/add', authorization, dids[:1000]),
        ('/tap/repos/add', authorization, dids[1000:]),
        ('/tap/repos/remove', authorization, dids[:1]),
    ]


def test_accounts_that_can_not_be_added(manage: t.Callable[..., None], api: _TapApi) -> None:
    source = TapSource(api.url)
    with pytest.raises(TypeError, match='iterable'):
        manage(source, 'add', 'did:web:alice.test')
    with pytest.raises(ValueError, match='is not a DID'):
        manage(source, 'add', ['did:web:bob.test', 'alice.test'])
    assert api.requests == []

    api.status = 401
    with pytest.raises(TapError, match='401'):
        manage(source, 'add', ['did:web:alice.test'])

    api.close()
    with pytest.raises(TapError, match='reach'):
        manage(source, 'add', ['did:web:alice.test'])
