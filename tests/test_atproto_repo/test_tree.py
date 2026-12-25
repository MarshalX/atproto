import itertools
import json
import os
import random
import typing as t

import pytest
from atproto_core.cid import CID
from atproto_repo import MutableTree
from atproto_repo._mst import Node, Walker, key_layer
from atproto_repo.exceptions import InvalidTreeError, InvalidWriteError, MissingBlockError
from atproto_repo.tree import _common_prefix_len

from tests.interop_test_files import REPO_TEST_FILES_DIR
from tests.test_atproto_core.car_builder import build_mst
from tests.test_atproto_core.test_mst_interop import KNOWN_TREES

from .repo_builder import Blocks, add_block, entry, value_cid

_VALUE = CID('bafyreie5cvv4h45feadgeuwhbcutmh6t2ceseocckahdoe6uat64zmz454')
_PROOF_FIXTURES: t.List[t.Dict[str, t.Any]] = json.loads(
    REPO_TEST_FILES_DIR.joinpath('commit-proof-fixtures.json').read_text()
)


def _tree(keys: t.Iterable[str], value: CID = _VALUE) -> MutableTree:
    tree = MutableTree()
    for key in keys:
        tree.insert(key, value)

    return tree


def _keys_by_layer(count: int) -> t.Dict[int, t.List[str]]:
    layers: t.Dict[int, t.List[str]] = {}
    for index in range(count):
        key = f'a/{index:05}'
        layers.setdefault(key_layer(key.encode()), []).append(key)

    return layers


def _key(layer: int, after: str = '') -> str:
    return next(key for key in _keys_by_layer(5000)[layer] if key > after)


@pytest.mark.parametrize(('rkeys', 'root'), KNOWN_TREES.values(), ids=KNOWN_TREES.keys())
def test_known_roots(rkeys: t.List[str], root: str) -> None:
    keys = [f'com.example.record/{rkey}' for rkey in rkeys]

    assert str(_tree(keys).root_cid) == root
    assert str(_tree(reversed(keys)).root_cid) == root


@pytest.mark.parametrize('fixture', _PROOF_FIXTURES, ids=lambda fixture: fixture['comment'])
def test_commit_proof_fixtures(fixture: t.Dict[str, t.Any]) -> None:
    value = CID(fixture['leafValue'])
    before, after = CID(fixture['rootBeforeCommit']), CID(fixture['rootAfterCommit'])
    adds, dels = fixture['adds'], fixture['dels']

    tree = _tree(fixture['keys'], value)
    assert tree.root_cid == before

    for key in adds:
        tree.insert(key, value)
    for key in dels:
        assert tree.remove(key) == value
    assert tree.root_cid == after

    proof: Blocks = {}
    for key in [*adds, *dels]:
        proof.update(tree.covering_blocks(key))
    assert {CID(cid) for cid in fixture['blocksInProof']} <= proof.keys()

    for order in itertools.permutations([*adds, *dels]):
        partial = MutableTree(proof, after)
        for key in order:
            if key in adds:
                assert partial.remove(key) == value
            else:
                partial.insert(key, value)

        assert partial.root_cid == before


def _random_keys(rng: random.Random, count: int) -> t.List[str]:
    collections = ['app.bsky.feed.post', 'app.bsky.feed.like', 'app.bsky.graph.follow']
    return list({f'{rng.choice(collections)}/3k{rng.randrange(32**4):07}' for _ in range(count)})


@pytest.mark.parametrize('seed', range(20))
def test_any_order_of_writes_gives_the_tree_built_at_once(seed: int) -> None:
    rng = random.Random(seed)  # noqa: S311
    keys = _random_keys(rng, rng.choice([1, 5, 50, 300]))
    entries: t.Dict[str, CID] = {}
    tree = MutableTree()

    for step in range(len(keys) * 3):
        key = rng.choice(keys)
        if key not in entries:
            entries[key] = value_cid(step)
            tree.insert(key, entries[key])
        elif rng.random() < 0.7:
            assert tree.remove(key) == entries.pop(key)
        else:
            assert tree.update(key, value_cid(step)) == entries[key]
            entries[key] = value_cid(step)

        if rng.random() < 0.1:
            assert tree.root_cid == build_mst(entries, {})

    assert tree.root_cid == build_mst(entries, {})
    assert {key: cid for key in keys if (cid := tree.get(key)) is not None} == entries

    for key in list(entries):
        tree.remove(key)
    assert tree.root_cid == MutableTree().root_cid


@pytest.mark.parametrize('seed', range(20))
def test_partial_tree_acts_like_the_full_one_or_lacks_a_block(seed: int) -> None:
    rng = random.Random(seed)  # noqa: S311
    keys = _random_keys(rng, 120)
    present, absent = keys[:80], keys[80:]
    blocks: Blocks = {}
    root = build_mst({key: value_cid(key) for key in present}, blocks)
    lacking = 0

    for _ in range(40):
        kept = {cid: block for cid, block in blocks.items() if cid == root or rng.random() < 0.9}
        full, partial = MutableTree(blocks, root), MutableTree(kept, root)
        for key in rng.sample(keys, 3):
            name = 'get' if rng.random() < 0.3 else 'insert' if key in absent else rng.choice(['remove', 'update'])
            args = (key,) if name in ('get', 'remove') else (key, value_cid('new'))
            expected = getattr(full, name)(*args)
            try:
                assert getattr(partial, name)(*args) == expected
                assert partial.root_cid == full.root_cid
            except MissingBlockError as e:
                assert e.cid in blocks
                assert e.cid not in kept
                lacking += 1
                break

    assert 0 < lacking < 40


def test_failed_write_changes_nothing() -> None:
    keys = [_key(0), _key(1), _key(2)]
    tree = _tree(keys)
    root = tree.root_cid

    with pytest.raises(InvalidWriteError, match='already exists'):
        tree.insert(keys[0], _VALUE)
    with pytest.raises(InvalidWriteError, match='does not exist'):
        tree.remove('a/none')
    with pytest.raises(InvalidWriteError, match='does not exist'):
        tree.update('a/none', _VALUE)
    for key in ('', 'a', 'a/', '/a', 'a/b/c', 'a/b c', 'a/\u00e9', 'a/' + 'b' * 1023):
        with pytest.raises(InvalidWriteError, match='Not a valid repo path'):
            tree.insert(key, _VALUE)

    assert tree.root_cid == root


def test_copy_is_independent() -> None:
    tree = _tree([_key(1)])
    root = tree.root_cid
    copy = tree.copy()
    copy.insert(_key(2), _VALUE)

    assert tree.root_cid == root
    assert copy.root_cid != root
    assert copy.new_blocks.keys() > tree.new_blocks.keys()


def test_top_that_is_left_with_one_missing_subtree() -> None:
    top = _key(3)
    full = _tree([top, _key(2, after=top)])
    partial = MutableTree({full.root_cid: full.new_blocks[full.root_cid]}, full.root_cid)

    with pytest.raises(MissingBlockError):
        partial.remove(top)


@pytest.mark.parametrize('side', ['before', 'after'])
def test_remove_reads_a_lone_neighbour_that_may_hide_a_key(side: str) -> None:
    keys = [_key(0), _key(1, after=_key(0))]
    keys.append(_key(0, after=keys[1]))
    removed = keys[1]
    blocks: Blocks = {}
    # the subtree is on the wrong side of the removed key
    leaf = add_block(blocks, {'l': None, 'e': [entry(keys[2] if side == 'before' else keys[0], _VALUE)]})
    links = (leaf, None) if side == 'before' else (None, leaf)
    root = add_block(blocks, {'l': links[0], 'e': [entry(removed, _VALUE, links[1])]})

    with pytest.raises(InvalidTreeError, match='outside the range'):
        MutableTree(blocks, root).remove(removed)

    del blocks[leaf]
    with pytest.raises(MissingBlockError):
        MutableTree(blocks, root).remove(removed)


@pytest.mark.parametrize(
    ('a', 'b'),
    [
        ('', ''),
        ('', 'a'),
        ('abc', 'abc'),
        ('abc', 'abcd'),
        ('abcd', 'abxd'),
        ('xbc', 'abc'),
        ('a' * 999, 'a' * 998 + 'b'),
    ],
)
def test_common_prefix_len(a: str, b: str) -> None:
    assert _common_prefix_len(a, b) == _common_prefix_len(b, a) == len(os.path.commonprefix([a, b]))


def test_missing_root_is_not_an_empty_tree() -> None:
    tree = MutableTree({}, _VALUE)

    assert tree.root_cid == _VALUE
    for read in (tree.get, tree.remove, tree.path_blocks):
        with pytest.raises(MissingBlockError):
            read(_key(0))


def _without_link(key: str) -> t.Dict[str, t.Any]:
    return {'p': 0, 'k': key.encode(), 'v': _VALUE}


def _malformed_trees() -> t.Iterator[t.Tuple[str, t.Callable[[Blocks], CID], str]]:
    low, middle, high = _key(0), _key(1, after=_key(0)), _key(0, after=_key(1, after=_key(0)))

    def leaf(blocks: Blocks, *keys: str) -> CID:
        return add_block(blocks, {'l': None, 'e': [entry(key, _VALUE) for key in keys]})

    def parent(blocks: Blocks, left: t.Optional[CID], right: t.Optional[CID]) -> CID:
        return add_block(blocks, {'l': left, 'e': [entry(middle, _VALUE, right)]})

    yield 'keys out of order', lambda blocks: leaf(blocks, high, low), 'out of order'
    yield 'duplicate key', lambda blocks: leaf(blocks, low, low), 'out of order'
    yield 'keys of different layers', lambda blocks: leaf(blocks, low, middle), 'different layers'
    yield 'subtree on the wrong side', lambda blocks: parent(blocks, leaf(blocks, high), None), 'outside the range'
    yield 'subtree too high', lambda blocks: parent(blocks, leaf(blocks, _key(2)), None), 'is on layer'
    yield 'empty subtree', lambda blocks: parent(blocks, leaf(blocks), None), 'is empty'
    yield 'root without keys', lambda blocks: add_block(blocks, {'l': leaf(blocks, low), 'e': []}), 'only points to'
    yield 'subtree below layer 0', lambda blocks: add_block(blocks, {'l': _VALUE, 'e': [entry(low, _VALUE)]}), 'below'
    yield 'long prefix', lambda blocks: add_block(blocks, {'l': None, 'e': [entry(low, _VALUE, None, 1)]}), 'prefix'
    yield (
        'bool prefix',
        lambda blocks: add_block(blocks, {'l': None, 'e': [{**entry(low, _VALUE), 'p': False}]}),
        'not an',
    )
    yield 'no left link', lambda blocks: add_block(blocks, {'e': [entry(low, _VALUE)]}), 'not an MST node'
    yield 'no right link', lambda blocks: add_block(blocks, {'l': None, 'e': [_without_link(low)]}), 'not an MST node'
    yield 'record as a node', lambda blocks: add_block(blocks, {'text': 'hi'}), 'not an MST node'
    yield 'list as a node', lambda blocks: add_block(blocks, []), 'not an MST node'
    yield 'invalid key', lambda blocks: leaf(blocks, 'a'), 'Not a valid MST key'


@pytest.mark.parametrize(
    ('build', 'error'), [case[1:] for case in _malformed_trees()], ids=[case[0] for case in _malformed_trees()]
)
def test_malformed_tree(build: t.Callable[[Blocks], CID], error: str) -> None:
    blocks: Blocks = {}
    root = build(blocks)

    with pytest.raises(InvalidTreeError, match=error):
        MutableTree(blocks, root).get('A/before-all')
    with pytest.raises(InvalidTreeError):
        list(Walker(Node(root, blocks.__getitem__)).drain())


def test_subtree_that_is_linked_twice() -> None:
    low, middle = _key(0), _key(1, after=_key(0))
    blocks: Blocks = {}
    leaf = add_block(blocks, {'l': None, 'e': [entry(low, _VALUE)]})
    root = add_block(blocks, {'l': leaf, 'e': [entry(middle, _VALUE, leaf)]})

    with pytest.raises(InvalidTreeError, match='out of order'):
        list(Walker(Node(root, blocks.__getitem__)).drain())


def test_node_that_is_its_own_subtree() -> None:
    key = _key(4)
    blocks: Blocks = {_VALUE: {'l': _VALUE, 'e': [entry(key, _VALUE)]}}

    with pytest.raises(InvalidTreeError):
        MutableTree(blocks, _VALUE).get('A/before-all')


def test_chain_of_nodes_without_keys_ends_at_layer_0() -> None:
    blocks: Blocks = {_VALUE: {'l': _VALUE, 'e': []}}
    root = add_block(blocks, {'l': _VALUE, 'e': [entry(_key(4), _VALUE)]})

    with pytest.raises(InvalidTreeError, match='below layer 0'):
        MutableTree(blocks, root).get('A/before-all')
