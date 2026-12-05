import json
import typing as t

import pytest
from atproto_core.car._mst import Node, Walker, _is_valid_key, key_layer
from atproto_core.cid import CID

from tests.interop_test_files import MST_TEST_FILES_DIR

from .car_builder import build_mst, common_prefix_len


def _load_json(filename: str) -> t.List[t.Dict[str, t.Any]]:
    cases: t.List[t.Dict[str, t.Any]] = json.loads(MST_TEST_FILES_DIR.joinpath(filename).read_text())
    return cases


def _example_keys() -> t.List[str]:
    lines = MST_TEST_FILES_DIR.joinpath('example_keys.txt').read_text().splitlines()
    return [line for line in lines if len(line) >= 3 and not line.startswith('#')]


@pytest.mark.parametrize('case', _load_json('key_heights.json'), ids=lambda case: case['key'] or '<empty>')
def test_key_heights(case: t.Dict[str, t.Any]) -> None:
    assert key_layer(case['key'].encode()) == case['height']


@pytest.mark.parametrize('key', _example_keys())
def test_example_keys(key: str) -> None:
    assert _is_valid_key(key)
    assert key_layer(key.encode()) == int(key[1])


@pytest.mark.parametrize('case', _load_json('common_prefix.json'))
def test_common_prefix(case: t.Dict[str, t.Any]) -> None:
    assert common_prefix_len(case['left'].encode(), case['right'].encode()) == case['len']


# Ref: https://github.com/bluesky-social/indigo/blob/42946cbf2164/atproto/repo/mst/mst_interop_test.go
_VALUE = CID('bafyreie5cvv4h45feadgeuwhbcutmh6t2ceseocckahdoe6uat64zmz454')
_SPLIT_TWO_LAYERS_DOWN = [
    '3jqfcqzm3fo2j',
    '3jqfcqzm3fp2j',
    '3jqfcqzm3fr2j',
    '3jqfcqzm3fs2j',
    '3jqfcqzm3ft2j',
    '3jqfcqzm3fz2j',
    '3jqfcqzm4fc2j',
    '3jqfcqzm4fd2j',
    '3jqfcqzm4ff2j',
    '3jqfcqzm4fg2j',
    '3jqfcqzm4fh2j',
]
_KNOWN_TREES: t.Dict[str, t.Tuple[t.List[str], str]] = {
    'empty': ([], 'bafyreie5737gdxlw5i64vzichcalba3z2v5n6icifvx5xytvske7mr3hpm'),
    'trivial': (['3jqfcqzm3fo2j'], 'bafyreibj4lsc3aqnrvphp5xmrnfoorvru4wynt6lwidqbm2623a6tatzdu'),
    'singlelayer2': (['3jqfcqzm3fx2j'], 'bafyreih7wfei65pxzhauoibu3ls7jgmkju4bspy4t2ha2qdjnzqvoy33ai'),
    'simple': (
        ['3jqfcqzm3fp2j', '3jqfcqzm3fr2j', '3jqfcqzm3fs2j', '3jqfcqzm3ft2j', '3jqfcqzm4fc2j'],
        'bafyreicmahysq4n6wfuxo522m6dpiy7z7qzym3dzs756t5n7nfdgccwq7m',
    ),
    'trim top, before': (
        ['3jqfcqzm3fn2j', '3jqfcqzm3fo2j', '3jqfcqzm3fp2j', '3jqfcqzm3fs2j', '3jqfcqzm3ft2j', '3jqfcqzm3fu2j'],
        'bafyreifnqrwbk6ffmyaz5qtujqrzf5qmxf7cbxvgzktl4e3gabuxbtatv4',
    ),
    'trim top, after': (
        ['3jqfcqzm3fn2j', '3jqfcqzm3fo2j', '3jqfcqzm3fp2j', '3jqfcqzm3ft2j', '3jqfcqzm3fu2j'],
        'bafyreie4kjuxbwkhzg2i5dljaswcroeih4dgiqq6pazcmunwt2byd725vi',
    ),
    'split two layers down, before': (
        _SPLIT_TWO_LAYERS_DOWN,
        'bafyreiettyludka6fpgp33stwxfuwhkzlur6chs4d2v4nkmq2j3ogpdjem',
    ),
    'split two layers down, after': (
        [*_SPLIT_TWO_LAYERS_DOWN, '3jqfcqzm3fx2j'],
        'bafyreid2x5eqs4w4qxvc5jiwda4cien3gw2q6cshofxwnvv7iucrmfohpm',
    ),
    'two layers higher, before': (
        ['3jqfcqzm3ft2j', '3jqfcqzm3fz2j'],
        'bafyreidfcktqnfmykz2ps3dbul35pepleq7kvv526g47xahuz3rqtptmky',
    ),
    'two layers higher, after': (
        ['3jqfcqzm3ft2j', '3jqfcqzm3fx2j', '3jqfcqzm3fz2j'],
        'bafyreiavxaxdz7o7rbvr3zg2liox2yww46t7g6hkehx4i4h3lwudly7dhy',
    ),
    'two layers higher, with a layer 1 key': (
        ['3jqfcqzm3ft2j', '3jqfcqzm3fx2j', '3jqfcqzm3fz2j', '3jqfcqzm4fd2j'],
        'bafyreig4jv3vuajbsybhyvb7gggvpwh2zszwfyttjrj6qwvcsp24h6popu',
    ),
}


# trees before and after a change of their top layer
LAYER_CHANGES = [
    (_KNOWN_TREES[f'{case}, before'][0], _KNOWN_TREES[f'{case}, after'][0])
    for case in ('trim top', 'split two layers down', 'two layers higher')
] + [(_KNOWN_TREES['empty'][0], _KNOWN_TREES['singlelayer2'][0])]


@pytest.mark.parametrize(('rkeys', 'root'), _KNOWN_TREES.values(), ids=_KNOWN_TREES.keys())
def test_known_trees(rkeys: t.List[str], root: str) -> None:
    entries = {f'com.example.record/{rkey}': _VALUE for rkey in rkeys}
    blocks: t.Dict[CID, t.Any] = {}

    assert str(build_mst(entries, blocks)) == root

    tree = Node(CID(root), blocks.__getitem__)
    assert [entry.key for entry in Walker(tree).drain() if not isinstance(entry, Node)] == sorted(entries)
    assert all(tree.find(key) == _VALUE for key in entries)
    assert tree.find('com.example.record/3jqfcqzm3fa2j') is None
