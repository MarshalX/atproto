"""Messages that one core sends per second to the subscribers of a log of events.

    poetry run python -m tests.benchmarks.bench_fan_out --readers 100

The baseline encodes an event once and puts the frame into a queue of every reader: no store, no cursors, no typed
messages, no limits.
"""

import asyncio
import tempfile
import typing as t

from atproto_client import models
from atproto_server import AsyncXrpcServer, Context, Limits, XrpcResponse
from atproto_server.events import AsyncEventLog, MemoryEventStore, SQLiteEventStore
from atproto_server.routing import SUBPROTOCOL_CBOR
from atproto_server.subscriptions import Frame, encode_message

from tests.benchmarks.interleaved import Work, build_parser, compare
from tests.test_atproto_server.helpers import make_request

if t.TYPE_CHECKING:
    from atproto_client.models.com.atproto.label.subscribe_labels import Params

_NSID: t.Final = 'com.atproto.label.subscribeLabels'


class _Socket:
    """Client that takes everything at once and is gone after a number of messages."""

    def __init__(self, count: int) -> None:
        self._left = count
        self.is_accepted = asyncio.Event()
        self._is_done = asyncio.Event()

    async def accept(self, subprotocol: t.Optional[str]) -> None:
        self.is_accepted.set()

    async def reject(self, response: XrpcResponse) -> None:
        raise RuntimeError(f'Refused with {response.status}')

    async def send(self, frame: Frame) -> None:
        self._left -= 1
        if self._left == 0:
            self._is_done.set()

    async def receive(self) -> t.Optional[Frame]:
        await self._is_done.wait()
        return None

    async def close(self, code: int, reason: str) -> None: ...


def _create_event() -> t.Any:
    label = models.ComAtprotoLabelDefs.Label(
        cts='2026-01-01T00:00:00.000Z', src='did:plc:labeler', uri='at://did:plc:alice', val='spam'
    )
    return models.ComAtprotoLabelSubscribeLabels.Labels(seq=0, labels=[label])


async def _fan_out_by_hand(readers: int, events: int) -> None:
    queues: t.List[asyncio.Queue[Frame]] = [asyncio.Queue() for _ in range(readers)]
    sockets = [_Socket(events) for _ in range(readers)]

    async def read(queue: 'asyncio.Queue[Frame]', socket: _Socket) -> None:
        for _ in range(events):
            await socket.send(await queue.get())

    tasks = [asyncio.create_task(read(*pair)) for pair in zip(queues, sockets)]
    for _ in range(events):
        frame = encode_message(_create_event(), _NSID, SUBPROTOCOL_CBOR)
        for queue in queues:
            queue.put_nowait(frame)
        await asyncio.sleep(0)

    await asyncio.gather(*tasks)


async def _fan_out(store: t.Any, readers: int, events: int) -> None:
    log = AsyncEventLog(models.ComAtprotoLabelSubscribeLabels, store)
    server = AsyncXrpcServer(limits=Limits(stream_timeout=60))

    async def subscribe(params: 'Params', ctx: Context[None]) -> t.AsyncIterator[t.Any]:
        async for message in log.subscribe(params.cursor, ctx):
            yield message

    server.add(models.ComAtprotoLabelSubscribeLabels, subscribe)
    # reads from the first event of this round, whatever is stored already
    first = await log.append(_create_event())
    query = f'cursor={first}'

    sockets = [_Socket(events) for _ in range(readers)]
    tasks = [asyncio.create_task(server.connect(make_request(_NSID, query, is_async=True), item)) for item in sockets]
    await asyncio.gather(*(socket.is_accepted.wait() for socket in sockets))
    for _ in range(events):
        await log.append(_create_event())

    await asyncio.gather(*tasks)


def _build_work(run: t.Callable[[int, int], t.Coroutine[t.Any, t.Any, None]], readers: int) -> Work:
    return lambda messages: asyncio.run(run(readers, messages // readers))


def main() -> None:
    parser = build_parser(__doc__, rounds=10, operations=20_000)
    parser.add_argument('--readers', type=int, default=100, help='subscribers of the log')
    options = parser.parse_args()

    with tempfile.TemporaryDirectory() as directory:
        works = {
            'queues': _build_work(_fan_out_by_hand, options.readers),
            'MemoryEventStore': _build_work(
                lambda readers, events: _fan_out(MemoryEventStore(), readers, events), options.readers
            ),
            'SQLiteEventStore': _build_work(
                lambda readers, events: _fan_out(SQLiteEventStore(f'{directory}/events.db'), readers, events),
                options.readers,
            ),
        }
        compare(works, rounds=options.rounds, operations=options.operations, unit='messages')


if __name__ == '__main__':
    main()
