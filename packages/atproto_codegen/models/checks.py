"""Checks for what a valid lexicon may say but the generated code can not."""

import sys
import typing as t

from atproto_core.nsid import NSID
from atproto_lexicon import models
from pydantic import BaseModel

from atproto_codegen.models.generator import get_field_name
from atproto_codegen.utils import find_equal_name, find_repeated, get_module_path_parts

_GENERATED_MODULES = frozenset({'type_conversion', 'unknown_type'})
_PYDANTIC_LIMITS = ('min_length', 'max_length', 'max_graphemes')
_LIMITS = (*_PYDANTIC_LIMITS, 'min_graphemes', 'max_size')


def _iter_nodes(node: object) -> t.Iterator[BaseModel]:
    children: t.Iterable[object] = ()
    if isinstance(node, BaseModel):
        yield node
        children = [getattr(node, name) for name in type(node).model_fields]
    elif isinstance(node, dict):
        children = t.cast('t.Dict[str, object]', node).values()
    elif isinstance(node, list):
        children = t.cast('t.List[object]', node)

    for child in children:
        yield from _iter_nodes(child)


def _describe_equal_name(name: str) -> str:
    return f'{name!r} has the same name in Python as another one next to it'


def _find_limit_problem(node: BaseModel) -> t.Optional[str]:
    # pydantic gets the limits of these types and can not build a model with a larger one
    is_checked_by_pydantic = isinstance(node, (models.LexString, models.LexArray))
    for name in _LIMITS:
        limit: t.Optional[int] = getattr(node, name, None)
        if limit is None:
            continue
        if limit < 0:
            return f'{name} is negative'
        if limit > sys.maxsize and is_checked_by_pydantic and name in _PYDANTIC_LIMITS:
            return f'{name} is too large'

    return None


def _find_node_problem(node: BaseModel) -> t.Optional[str]:
    if isinstance(node, (models.LexObject, models.LexXrpcParameters)):
        name = find_repeated(node.properties, get_field_name)
        return _describe_equal_name(name) if name is not None else None

    if isinstance(node, models.LexRefUnion):
        return 'a closed union has no members' if node.closed and not node.refs else None

    return _find_limit_problem(node)


def _find_module_problem(nsid: NSID, modules: t.Dict[str, NSID]) -> t.Optional[str]:
    path_parts = get_module_path_parts(nsid)
    if path_parts[0] in _GENERATED_MODULES:
        return f"its module would replace '{path_parts[0]}' of the package"

    # file systems may not tell the case apart
    other = modules.setdefault('.'.join(path_parts).lower(), nsid)
    return f"its module would replace the one of '{other}'" if other != nsid else None


def find_problem(lexicon: models.LexiconDoc, modules: t.Dict[str, NSID]) -> t.Optional[str]:
    """Return why a lexicon can not be generated, or :obj:`None` if it can.

    Args:
        lexicon: Lexicon to check.
        modules: Lexicons that passed, by their modules. The lexicon is added to them.
    """
    name = find_equal_name(lexicon.defs)
    if name is not None:
        return _describe_equal_name(name)

    problems = map(_find_node_problem, _iter_nodes(lexicon.defs))
    problem = next((problem for problem in problems if problem is not None), None)
    return problem or _find_module_problem(NSID.from_str(lexicon.id), modules)
