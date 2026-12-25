import asyncio
import importlib
import os
import signal
import sys
import types
import typing as t

import click
from atproto_indexer import AsyncIndexer, Indexer

AnyIndexer = t.Union[Indexer, AsyncIndexer]

_SIGNALS: t.Final = (signal.SIGINT, signal.SIGTERM)


def load_indexer(target: str) -> AnyIndexer:
    """Import an indexer from the current directory or an installed package.

    Args:
        target: Module and name, such as ``package.module:indexer``.

    Raises:
        :class:`click.BadParameter`: There is no indexer in that place.
    """
    module_name, _, attribute = target.partition(':')
    if not module_name or not attribute:
        raise click.BadParameter('Pass the indexer as module:indexer')

    sys.path.insert(0, os.getcwd())
    try:
        module = importlib.import_module(module_name)
    except ModuleNotFoundError as e:
        # an import that fails inside of the module needs its traceback
        if e.name is None or not f'{module_name}.'.startswith(f'{e.name}.'):
            raise

        raise click.BadParameter(f'There is no module {e.name}') from e

    indexer: object = getattr(module, attribute, None)
    if not isinstance(indexer, (Indexer, AsyncIndexer)):
        raise click.BadParameter(f'{target} is not an Indexer or AsyncIndexer')

    return indexer


def _on_signals(stop: t.Callable[[], object]) -> None:
    def handle(_: int, __: t.Optional[types.FrameType]) -> None:
        for number in _SIGNALS:
            # a second signal ends the process at once
            signal.signal(number, signal.default_int_handler)

        stop()

    for number in _SIGNALS:
        signal.signal(number, handle)


async def _run_async(indexer: AsyncIndexer) -> None:
    loop = asyncio.get_running_loop()
    _on_signals(lambda: loop.call_soon_threadsafe(indexer.stop))
    await indexer.run()


def run_indexer(indexer: AnyIndexer) -> None:
    """Run an indexer until SIGINT or SIGTERM."""
    if isinstance(indexer, AsyncIndexer):
        asyncio.run(_run_async(indexer))
    else:
        _on_signals(indexer.stop)
        indexer.run()
