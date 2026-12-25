import typing as t

from pydantic import BaseModel

from atproto_lexicon import models
from atproto_lexicon.exceptions import LexiconResolutionError

_MAX_REFERENCE_DEPTH: t.Final = 64
_MAX_REFERENCED_LEXICONS: t.Final = 5_000

T = t.TypeVar('T')


def _iter_refs(node: object) -> t.Iterator[str]:
    if isinstance(node, models.LexRef):
        yield node.ref
    elif isinstance(node, models.LexRefUnion):
        yield from node.refs
    elif isinstance(node, BaseModel):
        for name in type(node).model_fields:
            yield from _iter_refs(getattr(node, name))
    elif isinstance(node, (dict, list)):
        children: t.Iterable[object] = node.values() if isinstance(node, dict) else node
        for child in children:
            yield from _iter_refs(child)


def _split_ref(doc_id: str, ref: str) -> t.Tuple[str, str]:
    nsid, _, def_name = ref.partition('#')
    return nsid or doc_id, def_name or 'main'


def get_referenced_nsids(doc: models.LexiconDoc) -> t.Set[str]:
    """Get the NSIDs of the other lexicons that a lexicon refers to directly."""
    return {_split_ref(doc.id, ref)[0] for ref in _iter_refs(doc.defs)} - {doc.id}


def _collect_with_references(
    roots: t.Collection[str],
    load: t.Callable[[t.List[str]], t.Iterable[T]],
    get_references: t.Callable[[T], t.Set[str]],
) -> t.Dict[str, T]:
    """Load lexicons and everything that they refer to, level by level.

    Args:
        roots: NSIDs to start from.
        load: Function that loads the lexicons with the given NSIDs, in the same order.
        get_references: Function that gets the NSIDs that a loaded lexicon refers to.

    Raises:
        :class:`LexiconResolutionError`: The references do not end within the limits.
    """
    loaded: t.Dict[str, T] = {}
    level = sorted(roots)
    for _ in range(_MAX_REFERENCE_DEPTH + 1):
        loaded.update(zip(level, load(level)))
        references = {reference for nsid in level for reference in get_references(loaded[nsid])}
        level = sorted(references - loaded.keys())
        if not level:
            return loaded
        if len(loaded) + len(level) - len(roots) > _MAX_REFERENCED_LEXICONS:
            raise LexiconResolutionError(f'The lexicons refer to more than {_MAX_REFERENCED_LEXICONS} others')

    raise LexiconResolutionError(f'References are deeper than {_MAX_REFERENCE_DEPTH} levels, down to {level[0]}')


def find_unresolved_refs(docs: t.Iterable[models.LexiconDoc]) -> t.Dict[str, t.List[str]]:
    """Find references to definitions that the given lexicons do not define.

    Returns:
        Each missing target mapped to the sorted NSIDs of the lexicons referencing it. A target is the NSID
        of a missing lexicon, or ``nsid#def`` for a def missing from a present one.
    """
    docs = list(docs)
    defs_by_nsid = {doc.id: doc.defs for doc in docs}

    unresolved: t.Dict[str, t.Set[str]] = {}
    for doc in docs:
        for ref in _iter_refs(doc.defs):
            nsid, def_name = _split_ref(doc.id, ref)

            defs = defs_by_nsid.get(nsid)
            if defs is None:
                unresolved.setdefault(nsid, set()).add(doc.id)
            elif def_name not in defs:
                unresolved.setdefault(f'{nsid}#{def_name}', set()).add(doc.id)

    return {target: sorted(referrers) for target, referrers in sorted(unresolved.items())}
