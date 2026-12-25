"""The written pages and the README are ready for search engines and AI agents."""

import ast
import importlib
import re
import typing as t
from pathlib import Path

import atproto
import pytest

_ROOT = Path(__file__).parents[2]
_SOURCE = _ROOT / 'docs' / 'source'
_LLMS_TXT = _SOURCE / 'llms-txt.md'
_WRITTEN_PAGES = sorted(path for path in _SOURCE.rglob('*.md') if path != _LLMS_TXT)
_README = (_ROOT / 'README.md').read_text(encoding='UTF-8')


def _find_page(name: str) -> t.Optional[Path]:
    return next((path for path in (_SOURCE / f'{name}.md', _SOURCE / f'{name}.rst') if path.exists()), None)


@pytest.mark.parametrize('path', _WRITTEN_PAGES, ids=lambda path: path.relative_to(_SOURCE).as_posix())
def test_page_has_description(path: Path) -> None:
    match = re.match(
        r'---\ndescription: "([^"\n]+)"\n(?:seo_title: "([^"\n]+)"\n)?---\n', path.read_text(encoding='UTF-8')
    )

    assert match is not None


def test_descriptions_and_titles_are_unique() -> None:
    texts = [path.read_text(encoding='UTF-8') for path in _WRITTEN_PAGES]
    for name in ('description', 'seo_title'):
        values = re.findall(rf'^{name}: (.+)$', '\n'.join(texts), re.MULTILINE)
        assert len(values) == len(set(values))


def test_pages_of_llms_txt_exist() -> None:
    names = re.findall(r'{doc}`[^<`]+<([^>]+)>`', _LLMS_TXT.read_text(encoding='UTF-8'))

    assert names
    assert [name for name in names if _find_page(name) is None] == []


def test_guides_are_in_llms_txt() -> None:
    llms_txt = _LLMS_TXT.read_text(encoding='UTF-8')
    guides = [path.stem for path in (_SOURCE / 'guides').glob('*.md') if path.stem != 'index']

    assert [guide for guide in guides if f'<guides/{guide}>' not in llms_txt] == []


def test_pages_that_readme_links_exist() -> None:
    links = re.findall(r'https://atproto\.blue/([\w/-]+)', _README)

    assert links
    assert [link for link in links if not (_find_page(link.strip('/')) or _find_page(f'{link}index'))] == []


@pytest.mark.parametrize('example', re.findall(r'```python\n(.*?)```', _README, re.DOTALL))
def test_names_that_readme_imports_exist(example: str) -> None:
    tree = ast.parse(example)
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom) and node.module and node.module.startswith('atproto'):
            module = importlib.import_module(node.module)
            assert [alias.name for alias in node.names if not hasattr(module, alias.name)] == []
        if isinstance(node, ast.Attribute) and isinstance(node.value, ast.Name) and node.value.id == 'models':
            assert hasattr(atproto.models, node.attr)
