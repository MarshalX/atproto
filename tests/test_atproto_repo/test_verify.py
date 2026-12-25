import hashlib
import itertools
import random
import time
import typing as t

import libipld
import pytest
from atproto_client import models
from atproto_client.exceptions import ModelError
from atproto_client.models.utils import get_or_create
from atproto_core.car import CAR
from atproto_core.cid import CID
from atproto_repo import (
    CommitDiff,
    CreateRecord,
    DeleteRecord,
    MutableTree,
    RepoWriter,
    UpdateRecord,
    verify_commit,
    verify_sync,
)
from atproto_repo._blocks import block_cid
from atproto_repo._mst import key_layer
from atproto_repo._tid import tid_time
from atproto_repo.exceptions import (
    CommitSignatureError,
    CommitVerificationError,
    InvalidTreeError,
    MissingBlockError,
    NotInductiveError,
    RepoError,
)

from .repo_builder import (
    COLLECTION,
    DID,
    OTHER_SIGNING_KEY,
    PRIVATE_KEY,
    REV,
    SIGNING_KEY,
    Blocks,
    add_block,
    commit_event,
    entry,
    post,
    signed_car,
    sync_event,
    value_cid,
)

_RepoOp = models.ComAtprotoSyncSubscribeRepos.RepoOp


@pytest.fixture(scope='module')
def diff() -> CommitDiff:
    writer = RepoWriter(DID, PRIVATE_KEY)
    writer.apply([CreateRecord(COLLECTION, f'{index:03}', post(str(index))) for index in range(0, 200, 2)])
    return writer.apply(
        [
            CreateRecord(COLLECTION, '051', post('new')),
            UpdateRecord(COLLECTION, '020', post('changed')),
            DeleteRecord(COLLECTION, '100'),
        ]
    )


def test_verified_commit(diff: CommitDiff) -> None:
    verified = verify_commit(commit_event(diff), SIGNING_KEY)

    assert verified.commit == diff.commit
    assert verified.inductive
    assert [verified.blocks[op.cid] for op in diff.ops if op.cid is not None] == [post('new'), post('changed')]


def test_null_op(diff: CommitDiff) -> None:
    event = commit_event(diff).model_dump(by_alias=True)

    with pytest.raises(ModelError, match=r'ops\.0'):
        get_or_create({**event, 'ops': [None, *event['ops']]}, models.ComAtprotoSyncSubscribeRepos.Commit)


def _change_op(diff: CommitDiff, index: int, **changes: t.Any) -> t.List['models.ComAtprotoSyncSubscribeRepos.RepoOp']:
    ops = list(diff.ops)
    ops[index] = ops[index].model_copy(update=changes)
    return ops


_LIES: t.Dict[str, t.Tuple[t.Callable[[CommitDiff], t.Dict[str, t.Any]], str]] = {
    'hidden create': (lambda diff: {'ops': diff.ops[1:]}, 'do not lead back'),
    'hidden update': (lambda diff: {'ops': [diff.ops[0], diff.ops[2]]}, 'do not lead back'),
    'hidden delete': (lambda diff: {'ops': diff.ops[:2]}, 'do not lead back'),
    'all hidden': (lambda diff: {'ops': []}, 'do not lead back'),
    'wrong prev of update': (lambda diff: {'ops': _change_op(diff, 1, prev=value_cid(0))}, 'do not lead back'),
    'wrong prev of delete': (lambda diff: {'ops': _change_op(diff, 2, prev=value_cid(0))}, 'do not lead back'),
    'update as a create': (
        lambda diff: {'ops': _change_op(diff, 1, action='create', prev=None)},
        'do not lead back',
    ),
    'wrong prevData': (lambda diff: {'prev_data': value_cid(0)}, 'do not lead back'),
    'wrong cid': (lambda diff: {'ops': _change_op(diff, 0, cid=value_cid(0))}, 'Tree has'),
    'create of an absent record': (lambda diff: {'ops': _change_op(diff, 0, path=f'{COLLECTION}/0510')}, 'Tree has'),
    'delete of a present record': (lambda diff: {'ops': _change_op(diff, 2, path=f'{COLLECTION}/051x')}, 'do not lead'),
    'repeated path': (lambda diff: {'ops': [*diff.ops, diff.ops[0]]}, 'same path'),
    'too many ops': (lambda diff: {'ops': diff.ops * 67}, 'limit of 200'),
    'unknown action': (lambda diff: {'ops': _change_op(diff, 0, action='move')}, 'Unknown operation'),
    'create without cid': (lambda diff: {'ops': _change_op(diff, 0, cid=None)}, 'Malformed create'),
    'create with prev': (lambda diff: {'ops': _change_op(diff, 0, prev=value_cid(0))}, 'Malformed create'),
    'update without cid': (lambda diff: {'ops': _change_op(diff, 1, cid=None)}, 'Malformed update'),
    'delete with cid': (lambda diff: {'ops': _change_op(diff, 2, cid=value_cid(0))}, 'Malformed delete'),
    'path without rkey': (lambda diff: {'ops': _change_op(diff, 0, path=COLLECTION)}, 'Invalid path'),
    'path without NSID': (lambda diff: {'ops': _change_op(diff, 0, path='posts/051')}, 'Invalid path'),
    'path to a parent': (lambda diff: {'ops': _change_op(diff, 0, path=f'{COLLECTION}/..')}, 'Invalid path'),
    'delete at an invalid path': (lambda diff: {'ops': _change_op(diff, 2, path='a b')}, 'Invalid path'),
    'other repo': (lambda _: {'repo': 'did:plc:other'}, 'not did:plc:other'),
    'other rev': (lambda _: {'rev': REV}, f'not {REV}'),
    'other commit': (lambda _: {'commit': value_cid(0)}, 'Event is for commit'),
    'too large': (lambda diff: {'blocks': diff.car + bytes(2_000_000)}, 'over the limit of 2000000'),
    'no blocks': (lambda _: {'blocks': b''}, 'Invalid CAR file'),
    'truncated length': (lambda diff: {'blocks': diff.car + b'\xb5'}, 'Invalid CAR file'),
}


@pytest.mark.parametrize('policy', ['strict', 'lenient'])
@pytest.mark.parametrize(('changes', 'error'), _LIES.values(), ids=_LIES.keys())
def test_event_that_lies(
    diff: CommitDiff,
    changes: t.Callable[[CommitDiff], t.Dict[str, t.Any]],
    error: str,
    policy: t.Literal['strict', 'lenient'],
) -> None:
    with pytest.raises(CommitVerificationError, match=error) as e:
        verify_commit(commit_event(diff, **changes(diff)), SIGNING_KEY, policy=policy)

    assert not isinstance(e.value, (CommitSignatureError, NotInductiveError))


_NOT_INDUCTIVE: t.Dict[str, t.Callable[[CommitDiff], t.Dict[str, t.Any]]] = {
    'no prevData': lambda _: {'prev_data': None},
    'no prevData and since': lambda _: {'prev_data': None, 'since': None},
    'update without prev': lambda diff: {'ops': _change_op(diff, 1, prev=None)},
    'delete without prev': lambda diff: {'ops': _change_op(diff, 2, prev=None)},
}


@pytest.mark.parametrize('changes', _NOT_INDUCTIVE.values(), ids=_NOT_INDUCTIVE.keys())
def test_policy_decides_on_events_that_are_not_inductive(
    diff: CommitDiff, changes: t.Callable[[CommitDiff], t.Dict[str, t.Any]]
) -> None:
    event = commit_event(diff, **changes(diff))

    assert not verify_commit(event, SIGNING_KEY, policy='lenient').inductive
    with pytest.raises(NotInductiveError):
        verify_commit(event, SIGNING_KEY)


def test_unknown_policy_is_strict(diff: CommitDiff) -> None:
    policy: t.Any = 'Lenient'
    with pytest.raises(NotInductiveError):
        verify_commit(commit_event(diff, prev_data=None), SIGNING_KEY, policy=policy)


def test_first_commit_is_inductive_only_if_its_ops_make_the_whole_tree() -> None:
    first = RepoWriter(DID, PRIVATE_KEY).apply([CreateRecord(COLLECTION, rkey, post(rkey)) for rkey in 'abcdef'])
    empty = RepoWriter(DID, PRIVATE_KEY).apply([])

    assert verify_commit(commit_event(first), SIGNING_KEY).inductive
    assert verify_commit(commit_event(empty), SIGNING_KEY).inductive
    with pytest.raises(NotInductiveError):
        verify_commit(commit_event(first, ops=first.ops[1:]), SIGNING_KEY)
    with pytest.raises(NotInductiveError):
        verify_commit(commit_event(first, since=REV), SIGNING_KEY)


def test_commit_without_ops_needs_no_nodes(diff: CommitDiff) -> None:
    writer = RepoWriter(DID, PRIVATE_KEY)
    writer.apply([CreateRecord(COLLECTION, 'a', post('a'))])
    empty = writer.apply([])

    assert list(CAR.from_bytes(empty.car).blocks) == [empty.cid]
    assert verify_commit(commit_event(empty), SIGNING_KEY).inductive


def test_outdated_key_is_told_from_other_failures(diff: CommitDiff) -> None:
    for signing_key in (OTHER_SIGNING_KEY, 'did:key:z'):
        with pytest.raises(CommitSignatureError):
            verify_commit(commit_event(diff), signing_key)
        with pytest.raises(CommitSignatureError):
            verify_sync(sync_event(diff), signing_key)


def test_missing_blocks(diff: CommitDiff) -> None:
    blocks = CAR.from_bytes(diff.car).blocks

    for cid in blocks:
        car = libipld.encode_car([diff.cid], {other: block for other, block in blocks.items() if other != cid})
        try:
            assert verify_commit(commit_event(diff, blocks=car), SIGNING_KEY).inductive
        except MissingBlockError as e:
            assert e.cid == cid
        else:
            assert cid not in {diff.cid, diff.commit.data, *(op.cid for op in diff.ops)}


def test_unrelated_blocks_are_ignored(diff: CommitDiff) -> None:
    blocks = {**CAR.from_bytes(diff.car).blocks, value_cid(0): {'value': 0}}

    assert verify_commit(commit_event(diff, blocks=libipld.encode_car([diff.cid], blocks)), SIGNING_KEY).inductive


def test_blocks_that_do_not_match_their_cids(diff: CommitDiff) -> None:
    for cid, block in CAR.from_bytes(diff.car).blocks.items():
        blocks = {**CAR.from_bytes(diff.car).blocks, cid: {**block, 'extra': 1}}
        event = commit_event(diff, blocks=libipld.encode_car([diff.cid], blocks))

        with pytest.raises(CommitVerificationError, match='does not match its CID'):
            verify_commit(event, SIGNING_KEY)


def _varint(value: int) -> bytes:
    return bytes([value & 127 | 128]) + _varint(value >> 7) if value > 127 else bytes([value])


def _raw_block(data: bytes) -> bytes:
    cid = b'\x01\x71\x12\x20' + hashlib.sha256(data).digest()
    return _varint(len(cid) + len(data)) + cid + data


@pytest.mark.parametrize(
    'data',
    [b'\x18\x01', b'\xb8\x00', b'\xfa\x3f\x80\x00\x00', b'\xa2\x61b\x01\x61a\x01', b'\x9f\xff', b'\x81' * 100_000],
    ids=['long integer', 'long length', '32-bit float', 'map order', 'indefinite length', 'deep nesting'],
)
def test_block_that_is_not_canonical(diff: CommitDiff, data: bytes) -> None:
    with pytest.raises(CommitVerificationError, match='Invalid CAR file'):
        verify_commit(commit_event(diff, blocks=diff.car + _raw_block(data)), SIGNING_KEY)


def test_rev_in_the_future(diff: CommitDiff) -> None:
    rev_time = tid_time(diff.commit.rev)

    for now in (rev_time - 299, rev_time + 10**9):
        assert verify_commit(commit_event(diff), SIGNING_KEY, now=now).inductive
        assert verify_sync(sync_event(diff), SIGNING_KEY, now=now).commit == diff.commit
    with pytest.raises(CommitVerificationError, match='in the future'):
        verify_commit(commit_event(diff), SIGNING_KEY, now=rev_time - 301)
    with pytest.raises(CommitVerificationError, match='in the future'):
        verify_sync(sync_event(diff), SIGNING_KEY, now=rev_time - 301)


def test_verified_sync(diff: CommitDiff) -> None:
    verified = verify_sync(sync_event(diff), SIGNING_KEY)

    assert verified.commit == diff.commit
    assert not verified.inductive


@pytest.mark.parametrize(
    ('changes', 'error'),
    [
        ({'did': 'did:plc:other'}, 'not did:plc:other'),
        ({'rev': REV}, f'not {REV}'),
        ({'blocks': bytes(10_001)}, 'over the limit of 10000'),
        ({'blocks': b''}, 'Invalid CAR file'),
    ],
)
def test_rejected_sync(diff: CommitDiff, changes: t.Dict[str, t.Any], error: str) -> None:
    with pytest.raises(CommitVerificationError, match=error):
        verify_sync(sync_event(diff, **changes), SIGNING_KEY)


def _event_of_tree(data: CID, blocks: Blocks, op: '_RepoOp') -> 'models.ComAtprotoSyncSubscribeRepos.Commit':
    commit, car = signed_car(data, blocks)
    return models.ComAtprotoSyncSubscribeRepos.Commit(
        blobs=[],
        blocks=car,
        commit=commit,
        ops=[op],
        prev_data=value_cid('previous'),
        rebase=False,
        repo=DID,
        rev=REV,
        seq=1,
        since=REV,
        time='2026-12-05T00:00:00.000Z',
        too_big=False,
    )


def test_signed_tree_with_keys_out_of_order() -> None:
    blocks: Blocks = {}
    record = add_block(blocks, post('a'))
    keys = [f'{COLLECTION}/{rkey}' for rkey in ('b', 'a')]
    root = add_block(blocks, {'l': None, 'e': [entry(key, record) for key in keys]})

    with pytest.raises(InvalidTreeError):
        verify_commit(_event_of_tree(root, blocks, _RepoOp(action='create', path=keys[0], cid=record)), SIGNING_KEY)


def _keys_of_layer(layer: int) -> t.Iterator[str]:
    keys = (f'{COLLECTION}/k{index:05}' for index in itertools.count())
    return (key for key in keys if key_layer(key.encode()) == layer)


def test_commit_that_hides_a_delete_is_not_inductive() -> None:
    record = value_cid('old')
    upper = _keys_of_layer(1)
    first, created = next(upper), next(upper)
    hidden = next(key for key in _keys_of_layer(0) if key > created)
    old = MutableTree()
    old.insert(first, record)
    old.insert(hidden, record)
    subtree = old.new_blocks[old.root_cid]['e'][0]['t']

    # the old subtree stays before the created key, where a reader does not find the hidden one
    blocks: Blocks = {}
    new = add_block(blocks, post('new'))
    root = add_block(blocks, {'l': None, 'e': [entry(first, record, subtree), entry(created, new)]})
    event = _event_of_tree(root, blocks, _RepoOp(action='create', path=created, cid=new))

    with pytest.raises(MissingBlockError):
        verify_commit(event.model_copy(update={'prev_data': old.root_cid}), SIGNING_KEY)


def test_create_of_a_key_that_the_missing_previous_tree_has() -> None:
    key = next(_keys_of_layer(4))
    old = MutableTree()
    old.insert(key, value_cid('old'))
    blocks: Blocks = {}
    new = add_block(blocks, post('new'))
    root = add_block(blocks, {'l': old.root_cid, 'e': [entry(key, new)]})
    event = _event_of_tree(root, blocks, _RepoOp(action='create', path=key, cid=new))

    with pytest.raises(MissingBlockError):
        verify_commit(event.model_copy(update={'prev_data': old.root_cid}), SIGNING_KEY)


def test_first_commit_with_a_missing_empty_subtree_is_not_inductive() -> None:
    key = next(_keys_of_layer(1))
    blocks: Blocks = {}
    new = add_block(blocks, post('new'))
    root = add_block(blocks, {'l': MutableTree().root_cid, 'e': [entry(key, new)]})
    event = _event_of_tree(root, blocks, _RepoOp(action='create', path=key, cid=new))

    with pytest.raises(NotInductiveError):
        verify_commit(event.model_copy(update={'prev_data': None, 'since': None}), SIGNING_KEY)


@pytest.mark.parametrize('value', [None, [], 'text'])
def test_created_record_that_is_not_an_object(value: object) -> None:
    key = next(_keys_of_layer(0))
    blocks: Blocks = {}
    record = add_block(blocks, value)
    root = add_block(blocks, {'l': None, 'e': [entry(key, record)]})

    with pytest.raises(CommitVerificationError, match='is not a record'):
        verify_commit(_event_of_tree(root, blocks, _RepoOp(action='create', path=key, cid=record)), SIGNING_KEY)


def test_node_with_many_long_keys_takes_bounded_time() -> None:
    blocks: Blocks = {}
    record = add_block(blocks, post('a'))
    prefix = f'{COLLECTION}/' + 'a' * 900
    entries = [entry(prefix, record), *({'p': 900, 'k': b'b%06d' % i, 'v': record, 't': None} for i in range(30_000))]
    root = add_block(blocks, {'l': None, 'e': entries})
    event = _event_of_tree(root, blocks, _RepoOp(action='create', path=prefix, cid=record))

    started = time.process_time()
    with pytest.raises(RepoError):
        verify_commit(event, SIGNING_KEY)
    assert time.process_time() - started < 5


def test_random_bytes_changed_in_an_event(diff: CommitDiff) -> None:
    rng = random.Random(1)  # noqa: S311

    for _ in range(1500):
        car = bytearray(diff.car)
        for _ in range(rng.choice([1, 1, 3])):
            position = rng.randrange(len(car))
            if rng.random() < 0.7:
                car[position] = rng.randrange(256)
            else:
                del car[position : position + rng.choice([1, 40])]
        if bytes(car) == diff.car:
            continue

        with pytest.raises(RepoError):
            verify_commit(commit_event(diff, blocks=bytes(car)), SIGNING_KEY)


def _mutate_node(rng: random.Random, node: t.Dict[str, t.Any], cids: t.List[CID]) -> None:
    entries = node['e']
    change = rng.randrange(8)
    if change == 0:
        node['l'] = rng.choice([None, *cids])
    elif change == 1:
        rng.shuffle(entries)
    elif change == 2:
        entries.append(dict(rng.choice(entries)))
    elif change == 3:
        entries.clear()
    elif change == 4:
        malformed: t.List[t.Any] = [None, {}, [None], [{}], 1]
        node['e'] = rng.choice(malformed)
    else:
        name = rng.choice(['p', 'k', 'v', 't'])
        values = {'p': [-1, 0, 1, 2**40, True], 'k': [b'', b'/', b'\xff', 'a'], 'v': [None, *cids], 't': [None, *cids]}
        rng.choice(entries)[name] = rng.choice(values[name])


def _rebuild(cid: CID, source: Blocks, target: Blocks, mutated: CID, mutate: t.Callable[[t.Any], None]) -> CID:
    node = source.get(cid)
    if node is None:
        return cid

    links = [node['l'], *(item['t'] for item in node['e'])]
    left, *rights = (link and _rebuild(link, source, target, mutated, mutate) for link in links)
    copy = {'l': left, 'e': [{**item, 't': right} for item, right in zip(node['e'], rights)]}
    if cid == mutated:
        mutate(copy)

    return add_block(target, copy)


def test_random_changes_in_a_signed_tree(diff: CommitDiff) -> None:
    rng = random.Random(1)  # noqa: S311
    blocks = CAR.from_bytes(diff.car).blocks
    nodes = {cid: block for cid, block in blocks.items() if 'e' in block}
    records = {cid: block for cid, block in blocks.items() if '$type' in block}
    assert len(nodes) > 3

    for _ in range(600):
        changed: Blocks = dict(records)
        data = _rebuild(
            diff.commit.data,
            nodes,
            changed,
            mutated=rng.choice(list(nodes)),
            mutate=lambda node: _mutate_node(rng, node, list(blocks)),
        )
        commit, car = signed_car(data, changed)
        event = commit_event(diff, blocks=car, commit=commit, rev=REV)
        if data == diff.commit.data:
            continue

        with pytest.raises(RepoError):
            verify_commit(event, SIGNING_KEY)


def test_block_cids_match_libipld(diff: CommitDiff) -> None:
    blocks = CAR.from_bytes(diff.car).blocks

    assert all(block_cid(block) == cid for cid, block in blocks.items())
