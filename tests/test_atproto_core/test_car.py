import itertools
import random
import typing as t

import libipld
import pytest
import typing_extensions as te
from atproto_core.car import CAR, RecordWrite
from atproto_core.cid import CID
from atproto_core.exceptions import InvalidCARFile, RepoVerificationError
from atproto_crypto.did import private_key_to_did_key
from atproto_repo._mst import key_layer
from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec
from cryptography.hazmat.primitives.asymmetric.utils import decode_dss_signature

from .car_builder import build_mst, encode_car, make_cid
from .test_mst_interop import LAYER_CHANGES

_DID = 'did:plc:kvwvcn5iqfooopmyzvb4qzba'
_P256_ORDER = 0xFFFFFFFF00000000FFFFFFFFFFFFFFFFBCE6FAADA7179E84F3B9CAC2FC632551
_OLD_REV, _NEW_REV = '3kaaaaaaaaa22', '3kbbbbbbbbb22'


def test_car() -> None:
    car_bytes = '3aa265726f6f747381d82a582500017112206952534c9d447cf8e0e924ac646a036a3769b3eb755c11adba872e78cec29f916776657273696f6e01'  # noqa: E501
    expected_root = 'bafyreidjkjjuzhkept4ob2jevrsgua3kg5u3h23vlqi23ouhfz4m5qu7se'

    car = CAR.from_bytes(bytes.fromhex(car_bytes))
    assert str(car.root) == expected_root
    assert len(car.blocks) == 0

    with pytest.raises(ValueError, match='Invalid uvarint'):
        CAR.from_bytes(bytes.fromhex(car_bytes + 'b5'))  # truncated


def test_car_rejects_non_cid_root() -> None:
    # header {'roots': [1], 'version': 1}
    with pytest.raises(InvalidCARFile):
        CAR.from_bytes(bytes.fromhex('12a265726f6f747381016776657273696f6e01'))


@pytest.mark.parametrize(
    'data', [b'', b'garbage', b'\x01\x01', b'\x01\xa0'], ids=['empty', 'garbage', 'header not a map', 'empty header']
)
def test_malformed_car(data: bytes) -> None:
    with pytest.raises(InvalidCARFile) as e:
        CAR.from_bytes(data)

    assert isinstance(e.value, ValueError)
    assert isinstance(e.value.__cause__, ValueError)


def _cid(block: t.Any) -> CID:
    return CID(make_cid(libipld.encode_dag_cbor(block)))


def _sign(private_key: ec.EllipticCurvePrivateKey, data: bytes) -> bytes:
    r, s = decode_dss_signature(private_key.sign(data, ec.ECDSA(hashes.SHA256())))
    return r.to_bytes(32, 'big') + min(s, _P256_ORDER - s).to_bytes(32, 'big')


def _post(text: str) -> t.Dict[str, t.Any]:
    return {'$type': 'app.bsky.feed.post', 'text': text, 'createdAt': '2026-12-05T00:00:00.000Z'}


def _posts(*rkeys: str) -> t.Dict[str, t.Dict[str, t.Any]]:
    return {f'app.bsky.feed.post/{rkey}': _post(rkey) for rkey in rkeys}


def _repo(
    records: t.Mapping[str, t.Dict[str, t.Any]],
    rev: str = _OLD_REV,
    did: str = _DID,
    private_key: t.Optional[ec.EllipticCurvePrivateKey] = None,
) -> CAR:
    blocks: t.Dict[CID, t.Any] = {_cid(record): record for record in records.values()}
    data = build_mst({key: _cid(record) for key, record in records.items()}, blocks)

    commit: t.Dict[str, t.Any] = {'did': did, 'version': 3, 'data': data, 'rev': rev, 'prev': None}
    commit['sig'] = _sign(private_key or ec.generate_private_key(ec.SECP256R1()), libipld.encode_dag_cbor(commit))
    blocks[_cid(commit)] = commit

    return CAR(root=_cid(commit), blocks=blocks)


def _since(old: CAR, new: CAR) -> CAR:
    """Get what `getRepo` with `since` returns."""
    return CAR(root=new.root, blocks={cid: block for cid, block in new.blocks.items() if cid not in old.blocks})


def _sync(old: CAR, new: CAR) -> CAR:
    return old.apply(old.diff(_since(old, new)))


def test_to_bytes_round_trips() -> None:
    car = _repo(_posts('a', 'b'))

    decoded = CAR.from_bytes(car.to_bytes())

    assert (decoded.root, decoded.blocks) == (car.root, car.blocks)


def test_to_bytes_matches_reference_encoding() -> None:
    blocks = [{'hello': 'world'}, {'n': 1, 'link': None}]
    car = CAR(root=_cid(blocks[0]), blocks={_cid(block): block for block in blocks})

    assert car.to_bytes() == encode_car(blocks)


def test_to_bytes_rejects_block_not_matching_cid() -> None:
    car = CAR(root=_cid({'a': 1}), blocks={_cid({'a': 1}): {'a': 2}})

    with pytest.raises(InvalidCARFile, match='does not match its CID'):
        car.to_bytes()


def test_diff_lists_writes_and_blocks() -> None:
    old = _repo(_posts('a', 'b', 'c', 'd'))
    new = _repo({**_posts('a', 'd', 'e'), 'app.bsky.feed.post/b': _post('b, edited')}, rev=_NEW_REV)

    diff = old.diff(_since(old, new))

    assert diff.writes == [
        RecordWrite('update', 'app.bsky.feed.post', 'b', _cid(_post('b, edited')), prev=_cid(_post('b'))),
        RecordWrite('delete', 'app.bsky.feed.post', 'c', _cid(_post('c'))),
        RecordWrite('create', 'app.bsky.feed.post', 'e', _cid(_post('e'))),
    ]
    assert (diff.prev, diff.commit, diff.rev) == (old.root, new.root, _NEW_REV)
    assert set(diff.new_blocks) == new.blocks.keys() - old.blocks.keys()
    assert diff.removed_cids == old.blocks.keys() - new.blocks.keys()


_SAME, _OTHER = _post('same'), _post('other')


@pytest.mark.parametrize(
    'states',
    [
        [{'a': _SAME, 'b': _SAME}, {'b': _SAME}, {}],
        [{'a': _SAME, 'b': _SAME}, {'a': _SAME, 'b': _OTHER}, {'a': _OTHER, 'b': _OTHER}],
        [{'a': _SAME}, {'a': _SAME, 'b': _SAME}, {'b': _SAME}],
        [{'a': _SAME, 'b': _OTHER}, {'a': _OTHER, 'b': _SAME}],
    ],
    ids=['delete', 'update', 'create', 'swap'],
)
def test_sync_keeps_blocks_shared_by_equal_records(states: t.List[t.Dict[str, t.Dict[str, t.Any]]]) -> None:
    revs = ['3kaaaaaaaaa22', '3kbbbbbbbbb22', '3kccccccccc22']
    car = _repo({f'app.bsky.feed.post/{rkey}': record for rkey, record in states[0].items()}, rev=revs[0])

    for rev, records in zip(revs[1:], states[1:]):
        new = _repo({f'app.bsky.feed.post/{rkey}': record for rkey, record in records.items()}, rev=rev)
        car = _sync(car, new)

        assert (car.root, car.blocks) == (new.root, new.blocks)
        assert {record.rkey: record.value for record in car.records()} == records


def test_diff_lists_writes_in_tree_order() -> None:
    old = _repo({})
    new = _repo({'com.example.foo/a': _post('a'), 'com.example.foo.bar/b': _post('b')}, rev=_NEW_REV)

    diff = old.diff(_since(old, new))

    assert [write.collection for write in diff.writes] == ['com.example.foo.bar', 'com.example.foo']
    assert [write.collection for write in diff.writes] == [record.collection for record in new.records()]


def test_apply_leads_to_new_commit() -> None:
    old = _repo(_posts('a', 'b', 'c'))
    new = _repo(_posts('a', 'c', 'd'), rev=_NEW_REV)

    synced = _sync(old, new)

    assert (synced.root, synced.blocks) == (new.root, new.blocks)


def test_diff_without_changes_is_empty() -> None:
    old = _repo(_posts('a'))

    diff = old.diff(CAR(root=old.root, blocks={}))

    assert (diff.writes, diff.new_blocks, diff.removed_cids) == ([], {}, frozenset())
    assert old.apply(diff).blocks == old.blocks


def test_apply_keeps_unrelated_blocks() -> None:
    old = _repo(_posts('a'))
    stale = _post('stale')
    old.blocks[_cid(stale)] = stale

    synced = _sync(old, _repo(_posts('a', 'b'), rev=_NEW_REV))

    assert synced.blocks[_cid(stale)] == stale


def test_apply_round_trips_through_bytes() -> None:
    old = _repo(_posts('a'))
    new = _repo(_posts('a', 'b'), rev=_NEW_REV)
    update = CAR.from_bytes(_since(old, new).to_bytes())

    synced = CAR.from_bytes(old.apply(old.diff(update)).to_bytes())

    assert synced.blocks == new.blocks


def test_apply_rejects_diff_of_other_snapshot() -> None:
    old = _repo(_posts('a'))
    new = _repo(_posts('a', 'b'), rev=_NEW_REV)

    with pytest.raises(RepoVerificationError, match='Diff starts from commit'):
        new.apply(old.diff(_since(old, new)))


@pytest.mark.parametrize(('before', 'after'), LAYER_CHANGES + [(after, before) for before, after in LAYER_CHANGES])
def test_diff_across_layer_changes(before: t.List[str], after: t.List[str]) -> None:
    old = _repo({f'com.example.record/{rkey}': _post(rkey) for rkey in before})
    new = _repo({f'com.example.record/{rkey}': _post(rkey) for rkey in after}, rev=_NEW_REV)

    diff = old.diff(_since(old, new))

    assert [(write.action, write.rkey) for write in diff.writes] == sorted(
        [('create', rkey) for rkey in set(after) - set(before)]
        + [('delete', rkey) for rkey in set(before) - set(after)],
        key=lambda write: write[1],
    )
    assert old.apply(diff).blocks == new.blocks


@pytest.mark.parametrize('seed', range(20))
def test_diff_matches_rebuilt_tree(seed: int) -> None:
    rng = random.Random(seed)  # noqa: S311
    rkeys = [f'3k{rng.getrandbits(50):010x}' for _ in range(rng.randint(0, 300))]
    records = {f'app.bsky.feed.{rng.choice(["like", "post"])}/{rkey}': _post(rkey) for rkey in rkeys}
    changed = dict(records)
    for key in rng.sample(sorted(records), k=len(records) // 10):
        del changed[key]
    for key in rng.sample(sorted(changed), k=len(changed) // 10):
        changed[key] = _post(f'{key} edited')
    for _ in range(rng.randint(0, 40)):
        changed[f'app.bsky.feed.post/3m{rng.getrandbits(50):010x}'] = _post(str(rng.random()))
    old, new = _repo(records), _repo(changed, rev=_NEW_REV)

    diff = old.diff(_since(old, new))

    assert {f'{write.collection}/{write.rkey}': write.action for write in diff.writes} == {
        **dict.fromkeys(changed.keys() - records.keys(), 'create'),
        **{key: 'update' for key in changed.keys() & records.keys() if changed[key] != records[key]},
        **dict.fromkeys(records.keys() - changed.keys(), 'delete'),
    }
    assert old.apply(diff).blocks == new.blocks


@pytest.mark.parametrize('grows', [False, True])
def test_diff_steps_over_shared_subtrees(grows: bool) -> None:
    records = {f'app.bsky.feed.like/3k{i:011d}': _post(str(i)) for i in range(500)}
    height = max(key_layer(key.encode()) for key in records)
    keys = (f'app.bsky.feed.post/3m{i:011d}' for i in itertools.count())
    added = next(key for key in keys if (key_layer(key.encode()) > height) == grows)
    old = _repo(records)
    new = _repo({**records, added: _post('new')}, rev=_NEW_REV)
    reads: t.List[CID] = []

    class _Recording(t.Dict[CID, t.Any]):
        @te.override
        def __getitem__(self, cid: CID) -> t.Any:
            reads.append(cid)
            return super().__getitem__(cid)

    diff = CAR(root=old.root, blocks=_Recording(old.blocks)).diff(_since(old, new))

    assert [write.action for write in diff.writes] == ['create']
    assert len(reads) < 10


def test_diff_rejects_missing_record() -> None:
    old = _repo(_posts('a'))
    update = _since(old, _repo(_posts('a', 'b'), rev=_NEW_REV))
    del update.blocks[_cid(_post('b'))]

    with pytest.raises(InvalidCARFile, match='Missing block'):
        old.diff(update)


def test_diff_rejects_missing_mst_node() -> None:
    old = _repo(_posts('a'))
    new = _repo(_posts('a', 'b'), rev=_NEW_REV)
    update = _since(old, new)
    del update.blocks[new.blocks[new.root]['data']]

    with pytest.raises(InvalidCARFile, match='Missing block'):
        old.diff(update)


def test_diff_rejects_block_not_matching_cid() -> None:
    old = _repo(_posts('a'))
    update = _since(old, _repo(_posts('a', 'b'), rev=_NEW_REV))
    update.blocks[_cid(_post('b'))] = _post('tampered')

    with pytest.raises(InvalidCARFile, match='does not match its CID'):
        old.diff(update)


@pytest.mark.parametrize('key', [b'app.bsky.feed.post', b'app/bsky/post', b'app.bsky.feed.post/a b', b'a/\xc3\xa9'])
def test_diff_rejects_invalid_mst_key(key: bytes) -> None:
    old = _repo({})
    node = {'l': None, 'e': [{'p': 0, 'k': key, 'v': _cid(_post('a')), 't': None}]}
    commit = {'did': _DID, 'version': 3, 'data': _cid(node), 'rev': _NEW_REV, 'prev': None, 'sig': b''}
    update = CAR(root=_cid(commit), blocks={_cid(node): node, _cid(commit): commit, _cid(_post('a')): _post('a')})

    with pytest.raises(InvalidCARFile, match='Not a valid MST key'):
        old.diff(update)


def test_diff_rejects_non_commit_root() -> None:
    record = _post('b')

    with pytest.raises(InvalidCARFile, match='not a repo commit'):
        _repo(_posts('a')).diff(CAR(root=_cid(record), blocks={_cid(record): record}))


def test_diff_rejects_other_did() -> None:
    old = _repo(_posts('a'))

    with pytest.raises(RepoVerificationError, match='Commit is for did:web:example'):
        old.diff(_repo(_posts('a'), rev=_NEW_REV, did='did:web:example.com'))


@pytest.mark.parametrize('rev', [_OLD_REV, '3jaaaaaaaaa22'], ids=['same', 'older'])
def test_diff_rejects_rev_that_is_not_newer(rev: str) -> None:
    old = _repo(_posts('a'))

    with pytest.raises(RepoVerificationError, match=f'Commit rev {rev} is not newer than {_OLD_REV}'):
        old.diff(_since(old, _repo(_posts('b'), rev=rev)))


@pytest.mark.parametrize('version', [2, 4, 3.0, '3', None])
def test_diff_rejects_commit_of_other_version(version: object) -> None:
    old = _repo(_posts('a'))
    new = _repo(_posts('b'), rev=_NEW_REV)
    commit = {**new.blocks[new.root], 'version': version}
    update = CAR(root=_cid(commit), blocks={**_since(old, new).blocks, _cid(commit): commit})

    with pytest.raises(InvalidCARFile, match='is not of version 3'):
        old.diff(update)


def test_diff_rejects_commit_of_version_2_without_rev() -> None:
    old = _repo(_posts('a'))
    new = _repo(_posts('b'), rev=_NEW_REV)
    commit = {key: value for key, value in new.blocks[new.root].items() if key != 'rev'}
    commit['version'] = 2
    update = CAR(root=_cid(commit), blocks={**_since(old, new).blocks, _cid(commit): commit})

    with pytest.raises(InvalidCARFile, match='is not of version 3'):
        old.diff(update)


def test_diff_verifies_signature() -> None:
    private_key = ec.generate_private_key(ec.SECP256R1())
    signing_key = private_key_to_did_key(private_key)
    old = _repo(_posts('a'), private_key=private_key)
    new = _repo(_posts('b'), rev=_NEW_REV, private_key=private_key)
    forged = _repo(_posts('b'), rev=_NEW_REV)

    assert old.diff(_since(old, new), signing_key=signing_key).commit == new.root
    with pytest.raises(RepoVerificationError, match='Invalid commit signature'):
        old.diff(_since(old, forged), signing_key=signing_key)


def test_diff_rejects_unsigned_commit() -> None:
    old = _repo(_posts('a'))
    new = _repo(_posts('b'), rev=_NEW_REV)
    commit = {key: value for key, value in new.blocks[new.root].items() if key != 'sig'}
    update = CAR(root=_cid(commit), blocks={**_since(old, new).blocks, _cid(commit): commit})

    with pytest.raises(RepoVerificationError, match='Commit is not signed'):
        old.diff(update, signing_key=private_key_to_did_key(ec.generate_private_key(ec.SECP256R1())))


@pytest.mark.parametrize('signing_key', ['did:key:z', 'did:web:example.com'])
def test_diff_rejects_signing_key_that_cannot_verify(signing_key: str) -> None:
    old = _repo(_posts('a'))

    with pytest.raises(RepoVerificationError, match='Could not verify the commit signature'):
        old.diff(_since(old, _repo(_posts('b'), rev=_NEW_REV)), signing_key=signing_key)


def test_get_record_and_records() -> None:
    records = {**_posts('a', 'b'), 'app.bsky.actor.profile/self': {'displayName': 'test'}}
    car = _repo(records)

    assert car.get_record('app.bsky.actor.profile', 'self') == {'displayName': 'test'}
    assert car.get_record('app.bsky.feed.post', 'b') == _post('b')
    assert car.get_record('app.bsky.feed.post', 'c') is None
    assert [(record.collection, record.rkey, record.cid) for record in car.records()] == [
        ('app.bsky.actor.profile', 'self', _cid({'displayName': 'test'})),
        ('app.bsky.feed.post', 'a', _cid(_post('a'))),
        ('app.bsky.feed.post', 'b', _cid(_post('b'))),
    ]


def test_records_of_large_repo_match_get_record() -> None:
    records = {f'app.bsky.feed.like/3k{i:011d}': _post(str(i)) for i in range(1000)}
    car = _repo(records)

    assert {f'{record.collection}/{record.rkey}': record.value for record in car.records()} == records
    assert car.get_record('app.bsky.feed.like', '3k00000000500') == _post('500')


def _entry(key: str, p: int = 0, subtree: t.Optional[CID] = None) -> t.Dict[str, t.Any]:
    return {'p': p, 'k': key[p:].encode(), 'v': _cid(_post(key[p:])), 't': subtree}


def _tree_car(root: t.Dict[str, t.Any], *nodes: t.Dict[str, t.Any], rev: str = _OLD_REV) -> CAR:
    blocks: t.Dict[CID, t.Any] = {_cid(node): node for node in (root, *nodes)}
    for node in (root, *nodes):
        blocks.update({_cid(_post(entry['k'].decode())): _post(entry['k'].decode()) for entry in node['e']})
    commit = {'did': _DID, 'version': 3, 'data': _cid(root), 'rev': rev, 'prev': None, 'sig': b''}
    blocks[_cid(commit)] = commit

    return CAR(root=_cid(commit), blocks=blocks)


def _node(*entries: t.Dict[str, t.Any], left: t.Optional[CID] = None) -> t.Dict[str, t.Any]:
    return {'l': left, 'e': list(entries)}


# the digit is the layer of the key
_A0, _A1, _A2, _B0, _C1, _D0 = 'A0/374913', 'A1/076595', 'A2/827942', 'B0/601692', 'C1/438573', 'D0/952776'
_CHILD = _node(_entry(_B0))
_MALFORMED_TREES = {
    'keys out of order': ('keys out of order', [_node(_entry(_B0), _entry(_A0))]),
    'duplicate key': ('keys out of order', [_node(_entry(_A0), _entry(_A0))]),
    'prefix too long': ('prefix length out of range', [_node(_entry(_A0, p=1))]),
    'negative prefix': ('prefix length out of range', [_node(_entry(_A0), {**_entry(_B0), 'p': -1})]),
    'keys on different layers': ('keys on different layers', [_node(_entry(_A0), _entry(_A1, p=1))]),
    'subtree on the wrong layer': ('is on layer 0, expected 1', [_node(_entry(_A2, subtree=_cid(_CHILD))), _CHILD]),
    'subtree below layer 0': ('subtree below layer 0', [_node(_entry(_A0, subtree=_cid(_CHILD))), _CHILD]),
    'root only points to a subtree': ('only points to a subtree', [_node(left=_cid(_CHILD)), _CHILD]),
    'subtree keys out of order': (f'keys out of order at {_A1}', [_node(_entry(_A1), left=_cid(_CHILD)), _CHILD]),
}


@pytest.mark.parametrize(('error', 'nodes'), _MALFORMED_TREES.values(), ids=_MALFORMED_TREES.keys())
def test_records_rejects_malformed_tree(error: str, nodes: t.List[t.Dict[str, t.Any]]) -> None:
    with pytest.raises(InvalidCARFile, match=error):
        list(_tree_car(*nodes).records())


def test_records_accepts_well_formed_tree() -> None:
    car = _tree_car(_node(_entry(_C1), left=_cid(_CHILD)), _CHILD)

    assert [record.rkey for record in car.records()] == ['601692', '438573']


_SHARED = _node(_entry(_A0), _entry(_B0))
_LAST_SHARED = _node(_entry(_B0), _entry(_D0))
_SHARED_SUBTREES = {
    'key after it': (
        _node(_entry(_C1), left=_cid(_SHARED)),
        _node(_entry(_A1), _entry(_C1), left=_cid(_SHARED)),
    ),
    'key before it': (
        _node(_entry(_C1), left=_cid(_SHARED)),
        _node(_entry(_A1, subtree=_cid(_SHARED)), _entry(_C1)),
    ),
    'key after the end': (
        _node(_entry(_A1, subtree=_cid(_LAST_SHARED))),
        _node(_entry(_A1, subtree=_cid(_LAST_SHARED)), _entry(_C1)),
    ),
}


@pytest.mark.parametrize(('old_root', 'new_root'), _SHARED_SUBTREES.values(), ids=_SHARED_SUBTREES.keys())
def test_diff_rejects_new_key_inside_shared_subtree(old_root: t.Dict[str, t.Any], new_root: t.Dict[str, t.Any]) -> None:
    shared = _SHARED if old_root['l'] else _LAST_SHARED
    old = _tree_car(old_root, shared)
    new = _tree_car(new_root, shared, rev=_NEW_REV)

    with pytest.raises(InvalidCARFile, match='out of order'):
        old.diff(_since(old, new))


def test_records_reads_prefix_shorter_than_shared() -> None:
    car = _tree_car(_node(_entry('app.bsky.feed.post/b'), _entry('app.bsky.feed.post/d', p=3)))

    assert [record.rkey for record in car.records()] == ['b', 'd']


def test_records_reads_commit_of_older_version() -> None:
    car = _repo(_posts('a'))
    commit = {'did': _DID, 'version': 2, 'data': car.blocks[car.root]['data'], 'prev': None, 'sig': b''}

    older = CAR(root=_cid(commit), blocks={**car.blocks, _cid(commit): commit})

    assert [record.rkey for record in older.records()] == ['a']
    assert older.get_record('app.bsky.feed.post', 'a') == _post('a')


@pytest.mark.parametrize('rev', ['kaaaaaaaaaa22', '3kaaaaaaaaa2', '3kaaaaaaaaa222', '3kbcq3p7ad400', 'z' * 16])
def test_diff_rejects_rev_that_is_not_a_tid(rev: str) -> None:
    old = _repo(_posts('a'))

    with pytest.raises(InvalidCARFile, match='does not have a TID as its rev'):
        old.diff(_since(old, _repo(_posts('b'), rev=rev)))


@pytest.mark.parametrize('rev', [None, 3])
def test_diff_rejects_commit_without_rev(rev: object) -> None:
    old = _repo(_posts('a'))
    new = _repo(_posts('b'), rev=_NEW_REV)
    commit = {**new.blocks[new.root], 'rev': rev}
    update = CAR(root=_cid(commit), blocks={**_since(old, new).blocks, _cid(commit): commit})

    with pytest.raises(InvalidCARFile, match='does not have a TID as its rev'):
        old.diff(update)
