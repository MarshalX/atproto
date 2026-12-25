"""The examples of the testing guide work as they are printed, one after another."""

import re
import typing as t
from pathlib import Path

import pytest

_GUIDE = Path(__file__).parents[2] / 'docs' / 'source' / 'guides' / 'testing.md'
_EXAMPLES: t.List[str] = re.findall(r'```python\n(.*?)```', _GUIDE.read_text(encoding='UTF-8'), re.DOTALL)
_TESTS = re.findall(r'^def (test_\w+)', '\n'.join(_EXAMPLES), re.MULTILINE)


@pytest.fixture(scope='module')
def guide() -> t.Dict[str, t.Any]:
    namespace: t.Dict[str, t.Any] = {'__name__': 'example'}
    for example in _EXAMPLES:
        exec(compile(example, str(_GUIDE), 'exec'), namespace)  # noqa: S102

    return namespace


@pytest.mark.parametrize('name', _TESTS)
def test_example(guide: t.Dict[str, t.Any], name: str) -> None:
    arguments = [guide['MemoryPds']()] if name == 'test_reply' else []
    guide[name](*arguments)


def test_every_example_has_a_test() -> None:
    assert len(_TESTS) == len(_EXAMPLES)
