"""Requests per second of a server against a hand-written handler in the same framework.

    poetry run python -m tests.benchmarks.bench_server starlette

Applications are called directly, without a web server and sockets, so the numbers show what the server itself costs.
"""

import asyncio
import io
import json
import typing as t

from atproto_client import models
from atproto_server import AsyncXrpcServer, Context, XrpcServer
from atproto_server._base import ValidateOutput

from tests.benchmarks.interleaved import Work, build_parser, compare

if t.TYPE_CHECKING:
    from atproto_client.models.app.bsky.feed.get_feed_skeleton import Params, Response

_FEED: t.Final = 'at://did:plc:kvwvcn5iqfooopmyzvb4qzba/app.bsky.feed.generator/whats-alf'
_POSTS: t.Final = [
    f'at://did:plc:kvwvcn5iqfooopmyzvb4qzba/app.bsky.feed.post/3jsmsuspri{index:03}' for index in range(1_000)
]
_PATH: t.Final = '/xrpc/app.bsky.feed.getFeedSkeleton'
_QUERY: t.Final = f'feed={_FEED}&limit=50&cursor=100'
_MODES: t.Final[t.Tuple[ValidateOutput, ...]] = ('off', 'log', 'raise')

_Json = t.Dict[str, t.Any]


def _get_page(limit: int, cursor: t.Optional[str]) -> t.Tuple[t.List[str], str]:
    start = int(cursor or 0)
    return _POSTS[start : start + limit], str(start + limit)


def _answer_by_hand(query: t.Mapping[str, str]) -> _Json:
    limit = int(query.get('limit', 50))
    if query['feed'] != _FEED or not 1 <= limit <= 100:
        raise ValueError('Invalid parameters')

    posts, cursor = _get_page(limit, query.get('cursor'))
    return {'feed': [{'post': post} for post in posts], 'cursor': cursor}


def _get_feed_skeleton(params: 'Params', ctx: Context[None]) -> 'Response':
    posts, cursor = _get_page(params.limit or 50, params.cursor)
    feed = [models.AppBskyFeedDefs.SkeletonFeedPost(post=post) for post in posts]
    return models.AppBskyFeedGetFeedSkeleton.Response(feed=feed, cursor=cursor)


async def _get_feed_skeleton_async(params: 'Params', ctx: Context[None]) -> 'Response':
    return _get_feed_skeleton(params, ctx)


def _create_async_server(mode: ValidateOutput) -> AsyncXrpcServer[None]:
    server = AsyncXrpcServer(validate_output=mode)
    server.add(models.AppBskyFeedGetFeedSkeleton, _get_feed_skeleton_async)
    return server


def _create_server(mode: ValidateOutput) -> XrpcServer[None]:
    server = XrpcServer(validate_output=mode)
    server.add(models.AppBskyFeedGetFeedSkeleton, _get_feed_skeleton)
    return server


def _drive_asgi(app: t.Any) -> Work:
    scope = {
        'type': 'http',
        'asgi': {'version': '3.0'},
        'http_version': '1.1',
        'method': 'GET',
        'scheme': 'http',
        'path': _PATH,
        'raw_path': _PATH.encode(),
        'root_path': '',
        'query_string': _QUERY.encode(),
        'headers': [(b'host', b'example.com'), (b'accept', b'*/*'), (b'user-agent', b'benchmark')],
        'client': ('127.0.0.1', 5000),
        'server': ('127.0.0.1', 8000),
    }

    async def request_all(count: int) -> None:
        sent: t.List[_Json] = []
        read_bodies: t.List[bytes] = []
        never = asyncio.Event()

        async def receive() -> _Json:
            if not read_bodies:
                read_bodies.append(b'')
                return {'type': 'http.request', 'body': b'', 'more_body': False}

            # the client stays connected
            await never.wait()
            return {'type': 'http.disconnect'}

        async def send(message: _Json) -> None:
            sent.append(message)

        for _ in range(count):
            sent.clear()
            read_bodies.clear()
            await app(dict(scope), receive, send)

        _check_answer(sent[0]['status'], b''.join(message.get('body', b'') for message in sent[1:]))

    return lambda count: asyncio.run(request_all(count))


def _drive_wsgi(app: t.Any) -> Work:
    environ = {
        'REQUEST_METHOD': 'GET',
        'SCRIPT_NAME': '',
        'PATH_INFO': _PATH,
        'QUERY_STRING': _QUERY,
        'SERVER_NAME': 'example.com',
        'SERVER_PORT': '80',
        'SERVER_PROTOCOL': 'HTTP/1.1',
        'HTTP_HOST': 'example.com',
        'REMOTE_ADDR': '127.0.0.1',
        'wsgi.version': (1, 0),
        'wsgi.url_scheme': 'http',
        'wsgi.errors': io.StringIO(),
        'wsgi.multithread': True,
        'wsgi.multiprocess': False,
        'wsgi.run_once': False,
    }

    def request_all(count: int) -> None:
        statuses: t.List[str] = []
        body = b''

        def start_response(status: str, *_: object) -> None:
            statuses.append(status)

        for _ in range(count):
            chunks = app({**environ, 'wsgi.input': io.BytesIO()}, start_response)
            body = b''.join(chunks)
            if hasattr(chunks, 'close'):
                chunks.close()

        _check_answer(int(statuses[-1].split()[0]), body)

    return request_all


def _check_answer(status: int, body: bytes) -> None:
    if status != 200 or len(json.loads(body)['feed']) != 50:
        raise RuntimeError(f'Unexpected answer {status}: {body[:200]!r}')


def _get_asgi_variants() -> t.Dict[str, t.Any]:
    from urllib.parse import parse_qsl

    async def app(scope: _Json, receive: t.Any, send: t.Any) -> None:
        body = json.dumps(_answer_by_hand(dict(parse_qsl(scope['query_string'].decode())))).encode()
        headers = [(b'content-type', b'application/json'), (b'content-length', str(len(body)).encode())]
        await send({'type': 'http.response.start', 'status': 200, 'headers': headers})
        await send({'type': 'http.response.body', 'body': body})

    return {'hand-written': app, **{f'validate_output={mode}': _create_async_server(mode).asgi() for mode in _MODES}}


def _get_starlette_variants() -> t.Dict[str, t.Any]:
    from atproto_server.ext.starlette import mount_xrpc
    from starlette.applications import Starlette
    from starlette.requests import Request
    from starlette.responses import JSONResponse
    from starlette.routing import Route

    async def endpoint(request: Request) -> JSONResponse:
        return JSONResponse(_answer_by_hand(request.query_params))

    variants = {'hand-written': Starlette(routes=[Route(_PATH, endpoint)])}
    for mode in _MODES:
        variants[f'validate_output={mode}'] = app = Starlette()
        mount_xrpc(app, _create_async_server(mode))

    return variants


def _get_flask_variants() -> t.Dict[str, t.Any]:
    from atproto_server.ext.flask import mount_xrpc
    from flask import Flask, Response, jsonify, request

    by_hand = Flask('by-hand')

    @by_hand.get(_PATH)
    def endpoint() -> Response:
        return jsonify(_answer_by_hand(request.args))

    variants = {'hand-written': by_hand}
    for mode in _MODES:
        variants[f'validate_output={mode}'] = app = Flask('server')
        mount_xrpc(app, _create_server(mode))

    return variants


_FRAMEWORKS: t.Final = {
    'asgi': (_get_asgi_variants, _drive_asgi),
    'starlette': (_get_starlette_variants, _drive_asgi),
    'flask': (_get_flask_variants, _drive_wsgi),
}


def main() -> None:
    parser = build_parser(__doc__, rounds=15, operations=2_000)
    parser.add_argument('framework', choices=_FRAMEWORKS)
    options = parser.parse_args()

    get_variants, drive = _FRAMEWORKS[options.framework]
    works = {name: drive(app) for name, app in get_variants().items()}
    compare(works, rounds=options.rounds, operations=options.operations, unit='requests')


if __name__ == '__main__':
    main()
