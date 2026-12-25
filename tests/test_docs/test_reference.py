"""Every public name of the packages is in the API reference."""

import importlib
import re
import types
import typing as t
from pathlib import Path

import pytest

_SOURCE = Path(__file__).parents[2] / 'docs' / 'source'
_DIRECTIVE = re.compile(
    r'^\.\. (?:py:)?(module|currentmodule|autoclass|autofunction|autodata|type):: (\S+)', re.MULTILINE
)
_NOT_ON_A_PAGE = {
    'atproto_indexer.AccountEvent',  # the page links to the one of atproto_repo.sync
    'atproto_indexer.IdentityEvent',
    'atproto_server.proxy.ProxyBase',
}


def _get_documented_names() -> t.Set[str]:
    names: t.Set[str] = set()
    for page in _SOURCE.glob('atproto_*/*.md'):
        module = ''
        for directive, name in _DIRECTIVE.findall(page.read_text(encoding='UTF-8')):
            if directive in ('module', 'currentmodule'):
                module = name
            else:
                names.add(name if name.startswith('atproto') else f'{module}.{name}')

    return names


def _get_public_names(module: types.ModuleType) -> t.List[str]:
    names: t.Optional[t.List[str]] = getattr(module, '__all__', None)
    if names is not None:
        return names

    return [
        name
        for name, value in vars(module).items()
        if isinstance(value, (type, types.FunctionType))
        and value.__module__ == module.__name__
        and not name.startswith('_')
    ]


@pytest.mark.parametrize(
    'package',
    [
        'atproto_indexer',
        'atproto_repo',
        'atproto_repo.sync',
        'atproto_server',
        'atproto_server.auth',
        'atproto_server.events',
        'atproto_server.feeds',
        'atproto_server.labels',
        'atproto_server.middleware',
        'atproto_server.proxy',
        'atproto_server.well_known',
        'atproto_testing',
    ],
)
def test_every_public_name_is_documented(package: str) -> None:
    public = {f'{package}.{name}' for name in _get_public_names(importlib.import_module(package))}

    # exceptions have a page of their own, which takes them from the modules
    missing = public - _get_documented_names() - _NOT_ON_A_PAGE
    assert sorted(name for name in missing if not name.endswith('Error')) == []
