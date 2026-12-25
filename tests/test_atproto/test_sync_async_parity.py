"""Every public ``AsyncX`` has the methods, parameters and defaults of its ``X``. Pairs are found by name."""

import functools
import importlib
import inspect
import pkgutil
import typing as t
from pathlib import Path
from types import ModuleType

import pytest

_PACKAGES: t.Final = Path(__file__).parents[2] / 'packages'
_PREFIX: t.Final = 'Async'

# generated models have no pairs, and adapters import frameworks that may be missing
_SKIPPED_MODULES: t.Final = ('atproto_client.models.', 'atproto_server.ext.')

_RENAMED: t.Final[t.Dict[str, t.Dict[str, t.Optional[str]]]] = {
    'atproto_server.async_server.AsyncXrpcServer': {'wsgi': 'asgi'},
    # httpx names the methods of its transports so
    'atproto_core._guarded_transport.AsyncGuardedTransport': {
        'handle_request': 'handle_async_request',
        'close': 'aclose',
    },
    'atproto_client._guarded_http.AsyncPolicyTransport': {
        'handle_request': 'handle_async_request',
        'close': 'aclose',
    },
    # the asynchronous sweep decodes in a thread, so it takes the undecoded blocks
    'atproto_jetstream.archive.downloader.AsyncArchiveDownloader': {'rows': None},
}

_Parameter = t.Tuple[str, object, object]


def _import_modules() -> t.Iterator[ModuleType]:
    for package in sorted(_PACKAGES.glob('atproto*/__init__.py')):
        name = package.parent.name
        yield importlib.import_module(name)
        for module in pkgutil.walk_packages([str(package.parent)], f'{name}.'):
            if not module.name.startswith(_SKIPPED_MODULES) and not module.name.endswith('__main__'):
                yield importlib.import_module(module.name)


@functools.cache
def _find_classes() -> t.Dict[str, t.List[t.Type[t.Any]]]:
    classes: t.Dict[str, t.List[t.Type[t.Any]]] = {}
    for module in _import_modules():
        members: t.Dict[str, object] = vars(module)
        for name, value in members.items():
            if inspect.isclass(value) and value.__module__ == module.__name__ and value.__name__ == name:
                classes.setdefault(name, []).append(value)

    return classes


def _find_twin(async_class: t.Type[t.Any]) -> t.Type[t.Any]:
    name = async_class.__name__[len(_PREFIX) :]
    candidates = _find_classes().get(name, [])
    neighbours = [item for item in candidates if item.__module__ == async_class.__module__]
    twins = neighbours or candidates

    assert len(twins) == 1, f'{async_class.__module__}.{async_class.__name__} has {len(twins)} classes named {name}'
    return twins[0]


def _get_id(item: t.Type[t.Any]) -> str:
    return f'{item.__module__}.{item.__name__}'


def _find_async_classes() -> t.List[t.Type[t.Any]]:
    return [item for name, items in sorted(_find_classes().items()) if name.startswith(_PREFIX) for item in items]


def _get_members(owner: t.Type[t.Any]) -> t.Dict[str, object]:
    return {name: inspect.getattr_static(owner, name) for name in dir(owner) if not name.startswith('_')}


def _get_parameters(function: t.Callable[..., object]) -> t.List[_Parameter]:
    parameters = inspect.signature(function).parameters.values()
    return [(parameter.name, parameter.kind, parameter.default) for parameter in parameters]


def _find_differences(sync_class: t.Type[t.Any], async_class: t.Type[t.Any]) -> t.List[str]:
    sync_members, async_members = _get_members(sync_class), _get_members(async_class)
    renamed = _RENAMED.get(_get_id(async_class), {})
    expected = {new_name for name in sync_members if (new_name := renamed.get(name, name)) is not None}

    differences = [f'{name} is missing' for name in sorted(expected - set(async_members))]
    differences += [f'{name} is only asynchronous' for name in sorted(set(async_members) - expected)]
    if _get_parameters(sync_class) != _get_parameters(async_class):
        differences.append('the constructors differ')

    for name in sorted(set(sync_members) & set(async_members)):
        differences += _compare_members(sync_class, async_class, name)

    return differences


def _compare_members(sync_class: t.Type[t.Any], async_class: t.Type[t.Any], name: str) -> t.Iterator[str]:
    kinds = [type(inspect.getattr_static(owner, name)).__name__ for owner in (sync_class, async_class)]
    if kinds[0] != kinds[1]:
        yield f'{name} is a {kinds[0]} and a {kinds[1]}'
        return

    sync_member, async_member = getattr(sync_class, name), getattr(async_class, name)
    if not inspect.isroutine(sync_member):
        return

    if _get_parameters(sync_member) != _get_parameters(async_member):
        yield f'the parameters of {name} differ'
    if inspect.isgeneratorfunction(sync_member) and not inspect.isasyncgenfunction(async_member):
        yield f'{name} is not an asynchronous generator'
    if inspect.iscoroutinefunction(sync_member) and not inspect.iscoroutinefunction(async_member):
        yield f'{name} is asynchronous in the synchronous class only'


@pytest.mark.parametrize('async_class', _find_async_classes(), ids=_get_id)
def test_pair_is_the_same(async_class: t.Type[t.Any]) -> None:
    assert _find_differences(_find_twin(async_class), async_class) == []


def test_pairs_are_found() -> None:
    names = {item.__name__ for item in _find_async_classes()}

    assert names >= {
        'AsyncClient',
        'AsyncFeedGenerator',
        'AsyncIndexer',
        'AsyncMemoryReplayStore',
        'AsyncLabeler',
        'AsyncLexiconCatalog',
        'AsyncOAuthWebFlow',
        'AsyncRedisRateLimitStore',
        'AsyncServiceProxy',
        'AsyncSQLiteStorage',
        'AsyncXrpcRouter',
        'AsyncXrpcServer',
    }


class _Store:
    def get(self, key: str, default: int = 0) -> int:
        return default

    def scan(self) -> t.Iterator[int]:
        yield 1

    def close(self) -> None: ...


class _AsyncStore:
    async def get(self, key: str, default: int = 1) -> int:
        return default

    async def scan(self) -> t.List[int]:
        return [1]

    async def wait(self) -> None: ...


def test_differences_are_noticed() -> None:
    assert _find_differences(_Store, _AsyncStore) == [
        'close is missing',
        'wait is only asynchronous',
        'the parameters of get differ',
        'scan is not an asynchronous generator',
    ]
