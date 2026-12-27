import asyncio
import inspect
import sys
import threading
import time
import typing as t
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import pytest
import typing_extensions as te
from atproto_server import Context, XrpcResponse, XrpcServer
from atproto_server.exceptions import ForbiddenError
from atproto_server.middleware import (
    AsyncRedisRateLimitStore,
    MemoryRateLimitStore,
    RateLimit,
    RateLimitStore,
    RedisRateLimitStore,
    Window,
    rate_limit_stores,
)

from tests.test_atproto_server import lexicons
from tests.test_atproto_server.helpers import AnyServer, failing, read_json, returning
from tests.test_atproto_server.middleware.fake_redis import AsyncFakeRedis, FakeRedis
from tests.test_atproto_server.middleware.helpers import bearer, create_auth, create_server, send

PING: t.Final = 'com.example.ping'
PONG: t.Final = returning({'message': 'pong'})
ALICE: t.Final = 'did:plc:alice'


def _create(is_async: bool, *middleware: t.Any, handler: t.Callable[..., t.Any] = PONG, **options: t.Any) -> AnyServer:
    server = create_server(is_async)
    server.add(lexicons.PING, handler, middleware=middleware, **options)
    return server


def _get_statuses(server: AnyServer, count: int, nsid: str = PING, **options: t.Any) -> t.List[int]:
    return [send(server, nsid, **options).status for _ in range(count)]


@pytest.mark.usefixtures('clock')
def test_headers_and_refusal(is_async: bool) -> None:
    server = _create(is_async, RateLimit(Window(2, 300), key='address'))

    first, _, refused = (send(server, PING) for _ in range(3))
    assert first.status == 200
    assert first.headers['ratelimit-limit'] == '2'
    assert first.headers['ratelimit-remaining'] == '1'
    assert first.headers['ratelimit-policy'] == '2;w=300'
    assert int(first.headers['ratelimit-reset']) == time.time() + 300
    assert 'retry-after' not in first.headers

    assert refused.status == 429
    assert read_json(refused)['error'] == 'RateLimitExceeded'
    assert refused.headers['ratelimit-remaining'] == '0'
    assert 295 <= int(refused.headers['retry-after']) <= 300


def test_errors_of_the_method_have_headers(is_async: bool) -> None:
    server = _create(is_async, RateLimit(Window(5, 60), key='address'), handler=failing(ForbiddenError()))
    assert send(server, PING).headers['ratelimit-remaining'] == '4'


def test_the_tightest_window_is_described(is_async: bool) -> None:
    server = _create(is_async, RateLimit(Window(3, 60), Window(100, 3600), key='address'))
    assert send(server, PING).headers['ratelimit-policy'] == '3;w=60'

    server = _create(is_async, RateLimit(Window(1, 60), Window(1, 3600), key='address'))
    assert _get_statuses(server, 1) == [200]
    assert send(server, PING).headers['ratelimit-policy'] == '1;w=3600'


@pytest.mark.parametrize(('tight', 'loose'), [('address', 'did'), ('did', 'address')])
def test_the_tightest_of_several_limits_is_described(is_async: bool, tight: t.Any, loose: t.Any) -> None:
    server = _create(is_async, RateLimit(Window(3, 60), key=tight), RateLimit(Window(100, 3600), key=loose))
    response = send(server, PING)

    assert response.headers.get_all('ratelimit-policy') == ['3;w=60']
    assert response.headers.get_all('ratelimit-remaining') == ['2']


@pytest.mark.parametrize(
    ('first', 'second', 'is_shared'),
    [
        ('192.0.2.1', '192.0.2.2', False),
        ('192.0.2.1', '::ffff:192.0.2.1', True),
        ('2001:db8:1:2::1', '2001:db8:1:2:ffff::9', True),
        ('2001:db8:1:2::1', '2001:db8:1:3::1', False),
        (None, '192.0.2.1', False),
    ],
)
def test_addresses(is_async: bool, first: t.Optional[str], second: str, is_shared: bool) -> None:
    server = _create(is_async, RateLimit(Window(1, 60), key='address'))

    assert send(server, PING, client=first).status == 200
    assert send(server, PING, client=second).status == (429 if is_shared else 200)


def test_address_is_limited_before_auth_and_did_after_it(is_async: bool) -> None:
    server = _create(is_async, RateLimit(Window(1, 60), key='address'), auth=create_auth(is_async))
    assert _get_statuses(server, 2) == [401, 429]

    server = _create(is_async, RateLimit(Window(1, 60), key='did'), auth=create_auth(is_async))
    assert _get_statuses(server, 2) == [401, 401]
    assert _get_statuses(server, 2, headers=bearer(ALICE)) == [200, 429]


def test_did_is_limited_before_the_body_is_read(is_async: bool) -> None:
    server = create_server(is_async)
    server.add(lexicons.SAVE, PONG, auth=create_auth(is_async), middleware=[RateLimit(Window(1, 60), key='did')])
    options: t.Dict[str, t.Any] = {'method': 'POST', 'body': b'{', 'headers': bearer(ALICE)}
    options['headers']['content-type'] = 'application/json'

    assert [send(server, 'com.example.save', 'folder=a', **options).status for _ in range(2)] == [400, 429]


def test_did_counts_across_addresses_and_others_by_address(is_async: bool) -> None:
    server = _create(is_async, RateLimit(Window(1, 60), key='did'), auth=create_auth(is_async))

    assert send(server, PING, headers=bearer(ALICE), client='192.0.2.1').status == 200
    assert send(server, PING, headers=bearer(ALICE), client='192.0.2.2').status == 429
    assert send(server, PING, headers=bearer('did:plc:bob'), client='192.0.2.1').status == 200
    assert _get_statuses(server, 2, headers=bearer('admin')) == [200, 429]


def test_callbacks_for_the_key_and_the_price(is_async: bool) -> None:
    def get_key(ctx: Context[t.Any]) -> t.Optional[str]:
        return ctx.request.headers.get('x-key')

    def get_points(ctx: Context[t.Any]) -> int:
        return int(ctx.request.headers.get('x-points', '1'))

    server = _create(is_async, RateLimit(Window(5, 60), key=get_key, points=get_points))

    assert _get_statuses(server, 9) == [200] * 9
    assert _get_statuses(server, 3, headers={'x-key': 'a', 'x-points': '3'}) == [200, 429, 429]
    assert _get_statuses(server, 3, headers={'x-key': 'a', 'x-points': '0'}) == [200] * 3
    assert 'ratelimit-limit' not in send(server, PING).headers


def test_asynchronous_callbacks() -> None:
    async def get_key(_: Context[t.Any]) -> str:
        return 'everyone'

    limit = RateLimit(Window(1, 60), key=get_key)
    assert _get_statuses(_create(True, limit), 2) == [200, 429]
    with pytest.raises(TypeError, match='needs AsyncXrpcServer'):
        _create(False, limit)


def test_one_object_counts_its_methods_together(is_async: bool) -> None:
    server = create_server(is_async)
    server.middleware(RateLimit(Window(2, 60), key='address'))
    server.add(lexicons.PING, PONG)
    server.add(lexicons.WAIT, PONG)

    assert [send(server, nsid).status for nsid in (PING, 'com.example.wait', PING)] == [200, 200, 429]
    assert _get_statuses(server, 2, '_health') == [200, 200]


def test_window_starts_again(monkeypatch: pytest.MonkeyPatch) -> None:
    now = 1000.0
    monkeypatch.setattr(rate_limit_stores.time, 'monotonic', lambda: now)
    store = MemoryRateLimitStore()

    assert store.consume('a', 1, [60])[0].used == 1
    now += 59
    assert store.consume('a', 1, [60])[0] == rate_limit_stores.Usage(2, 1.0)
    now += 1
    assert store.consume('a', 1, [60])[0] == rate_limit_stores.Usage(1, 60.0)


def test_window_never_looks_longer_than_it_is(monkeypatch: pytest.MonkeyPatch) -> None:
    now = 212.007
    monkeypatch.setattr(rate_limit_stores.time, 'monotonic', lambda: now)
    assert now + 300 - now > 300

    assert MemoryRateLimitStore().consume('a', 1, [300])[0].resets_in == 300


def test_memory_store_is_bounded(monkeypatch: pytest.MonkeyPatch) -> None:
    now = 1000.0
    monkeypatch.setattr(rate_limit_stores.time, 'monotonic', lambda: now)
    store = MemoryRateLimitStore(max_keys=3)
    for key in 'abcd':
        store.consume(key, 1, [60, 3600])

    assert [list(windows) for windows in store._windows.values()] == [['b', 'c', 'd']] * 2

    now += 60
    store.consume('e', 1, [60])
    assert list(store._windows[60]) == ['e']


def test_memory_store_counts_threads() -> None:
    store = MemoryRateLimitStore()
    threads = [threading.Thread(target=lambda: [store.consume('a', 1, [60]) for _ in range(500)]) for _ in range(8)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert store.consume('a', 1, [60])[0].used == 4001


def test_memory_store_counts_one_call_at_a_time(monkeypatch: pytest.MonkeyPatch) -> None:
    running, most = 0, 0

    def read_clock() -> float:
        nonlocal running, most
        running += 1
        most = max(most, running)
        time.sleep(0.05)
        running -= 1
        return 1000.0

    monkeypatch.setattr(rate_limit_stores, 'time', SimpleNamespace(monotonic=read_clock))
    store = MemoryRateLimitStore()
    with ThreadPoolExecutor(4) as pool:
        for _ in range(4):
            pool.submit(store.consume, 'a', 1, [60])

    assert most == 1


def _end_first_window(redis: t.Any) -> None:
    (key,) = redis.keys('*:60')
    redis.delete(key)


def test_script_on_redis(is_async: bool) -> None:
    pytest.importorskip('lupa')
    fakeredis: t.Any = pytest.importorskip('fakeredis')

    server = fakeredis.FakeServer()
    redis = fakeredis.FakeRedis(server=server)

    async def consume(store: RateLimitStore, points: int) -> t.List[int]:
        usages = store.consume('a', points, [60, 3600])
        usages = await usages if inspect.isawaitable(usages) else usages
        for usage, period in zip(usages, (60, 3600)):
            assert 0 < usage.resets_in <= period

        return [usage.used for usage in usages]

    async def run() -> None:
        store = (
            AsyncRedisRateLimitStore(fakeredis.FakeAsyncRedis(server=server))
            if is_async
            else RedisRateLimitStore(redis)
        )
        assert [await consume(store, points) for points in (1, 2)] == [[1, 1], [3, 3]]

        _end_first_window(redis)
        assert await consume(store, 1) == [1, 4]

    asyncio.run(run())


def _create_redis_store(is_async: bool, redis: FakeRedis) -> RateLimitStore:
    return AsyncRedisRateLimitStore(AsyncFakeRedis(redis)) if is_async else RedisRateLimitStore(redis)


def test_redis_is_shared_by_servers(is_async: bool) -> None:
    redis = FakeRedis()

    def create(name: str) -> AnyServer:
        store = _create_redis_store(is_async, redis)
        limit = RateLimit(
            Window(2, 60), Window(9, 3600), key='address', store=store, name=name, on_store_failure='refuse'
        )
        return _create(is_async, limit)

    first, second, other = create('calls'), create('calls'), create('other')
    assert [send(server, PING).status for server in (first, second, first, other)] == [200, 200, 429, 200]
    assert send(second, PING).headers['ratelimit-policy'] == '2;w=60'
    assert all('192.0.2.1' not in key for key in redis.counters)


@pytest.mark.parametrize(('on_store_failure', 'status'), [('allow', 200), ('refuse', 503)])
def test_failure_of_the_store(is_async: bool, on_store_failure: t.Any, status: int) -> None:
    redis = FakeRedis()
    redis.failure = ConnectionError('redis://:password@host')
    store = _create_redis_store(is_async, redis)
    limit = RateLimit(Window(2, 60), key='address', store=store, name='calls', on_store_failure=on_store_failure)
    response = send(_create(is_async, limit), PING)

    assert response.status == status
    assert isinstance(response.body, bytes)
    assert b'password' not in response.body


def test_blocking_store_does_not_hold_the_event_loop() -> None:
    threads: t.List[int] = []

    class Redis(FakeRedis):
        @te.override
        def eval(self, script: str, numkeys: int, /, *keys_and_args: t.Union[str, bytes, int]) -> t.List[int]:
            threads.append(threading.get_ident())
            return super().eval(script, numkeys, *keys_and_args)

    store = RedisRateLimitStore(Redis())
    limit = RateLimit(Window(2, 60), key='address', store=store, name='calls', on_store_failure='allow')
    assert send(_create(True, limit), PING).status == 200
    assert threads != [threading.get_ident()]


def test_mistakes_are_refused_at_once(monkeypatch: pytest.MonkeyPatch) -> None:
    window = Window(1, 60)
    create: t.Any = RateLimit

    with pytest.raises(TypeError, match='on_store_failure'):
        create(window, key='address', store=MemoryRateLimitStore())
    with pytest.raises(TypeError, match='on_store_failure'):
        create(window, key='address', store=MemoryRateLimitStore(), name='a', on_store_failure='open')
    with pytest.raises(ValueError, match='at least one window'):
        create(key='address')
    with pytest.raises(ValueError, match='different lengths'):
        create(window, window, key='address')
    with pytest.raises(ValueError, match='Key must be'):
        create(window, key='ip')
    with pytest.raises(ValueError, match='at least one point'):
        create(window, key='address', points=0)
    with pytest.raises(ValueError, match='at least one point'):
        Window(0, 60)

    store = AsyncRedisRateLimitStore(AsyncFakeRedis(FakeRedis()))
    limit = RateLimit(window, key='address', store=store, name='a', on_store_failure='allow')
    with pytest.raises(TypeError, match='needs AsyncXrpcServer'):
        XrpcServer().middleware(limit)

    monkeypatch.setitem(sys.modules, 'redis', None)
    with pytest.raises(ImportError, match=r'pip install "atproto\[redis\]"'):
        RedisRateLimitStore('redis://localhost')


def test_function_middleware_sees_limits_in_between(is_async: bool) -> None:
    order: t.List[str] = []

    def get_key(_: Context[t.Any]) -> str:
        order.append('after auth')
        return 'a'

    def outer(ctx: Context[object], call_next: t.Callable[[Context[object]], XrpcResponse]) -> XrpcResponse:
        order.append('function')
        return call_next(ctx)

    async def outer_async(ctx: Context[object], call_next: t.Any) -> XrpcResponse:
        order.append('function')
        return t.cast('XrpcResponse', await call_next(ctx))

    server = _create(
        is_async,
        RateLimit(Window(9, 60), key=get_key),
        outer_async if is_async else outer,
        RateLimit(Window(1, 60), key='address'),
    )
    assert _get_statuses(server, 2) == [200, 429]
    assert order == ['function', 'after auth', 'function']
