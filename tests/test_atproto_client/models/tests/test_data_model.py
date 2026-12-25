import json
import typing as t

import libipld
import pytest
from atproto_client import models
from atproto_client.models.data_model import to_data_model, to_data_model_json
from atproto_client.models.dot_dict import DotDict
from atproto_client.models.utils import get_model_as_dict
from atproto_core.cid import CID

_CID = 'bafyreidfayvfuwqa7qlnopdjiqrxzs6blmoeu4rujcjtnci5beludirz2a'
_LINK = {'$link': _CID}
_BLOB = {'$type': 'blob', 'mimeType': 'image/png', 'size': 1}

_Commit = models.ComAtprotoSyncSubscribeRepos.Commit
_RepoOp = models.ComAtprotoSyncSubscribeRepos.RepoOp


def _make_commit(cid: t.Any) -> _Commit:
    ops = [_RepoOp(action='delete', path='a.b.c/x', cid=None), _RepoOp(action='create', path='a.b.c/y', cid=cid)]
    return _Commit(
        blobs=[],
        blocks=b'ab',
        commit=cid,
        ops=ops,
        rebase=False,
        repo='did:web:a.example',
        rev='3jzfcijpj2z2a',
        seq=1,
        since=None,
        time='2024-01-01T00:00:00Z',
        too_big=False,
    )


@pytest.mark.parametrize('cid', [_CID, CID(_CID)])
def test_links_and_bytes(cid: t.Any) -> None:
    commit = _make_commit(cid)

    data = libipld.decode_dag_cbor(libipld.encode_dag_cbor(to_data_model(commit)))
    assert (data['commit'], data['ops'][1]['cid'], data['blocks']) == (CID(_CID), CID(_CID), b'ab')

    data = json.loads(to_data_model_json(commit))
    assert (data['commit'], data['ops'][1]['cid'], data['blocks']) == (_LINK, _LINK, {'$bytes': 'YWI'})


def test_only_nullable_fields_stay_null() -> None:
    commit = to_data_model(_make_commit(_CID))

    assert commit['since'] is None
    assert commit['ops'][0]['cid'] is None
    # optional and not nullable
    assert 'prevData' not in commit
    assert 'prev' not in commit['ops'][0]


def test_string_in_the_cid_format_stays_a_string() -> None:
    ref = models.ComAtprotoRepoStrongRef.Main(cid=_CID, uri='at://a.example/a.b.c/d')

    assert to_data_model(ref)['cid'] == _CID
    assert json.loads(to_data_model_json(ref))['cid'] == _CID


@pytest.mark.parametrize('ref', [_LINK, CID(_CID), _CID])
def test_blob_and_record_in_an_unknown_field(ref: t.Any) -> None:
    image = {'alt': 'é', 'image': {**_BLOB, 'ref': ref}}
    record = models.AppBskyFeedPost.Record.model_validate(
        {
            'text': 'a',
            'createdAt': '2024-01-01T00:00:00Z',
            'embed': {'$type': 'app.bsky.embed.images', 'images': [image]},
        }
    )
    data = models.ComAtprotoRepoCreateRecord.Data(repo='a.example', collection='a.b.c', record=record)

    images = to_data_model(data)['record']['embed']['images']
    assert images[0]['image'] == {**_BLOB, 'ref': CID(_CID)}
    images = json.loads(to_data_model_json(data))['record']['embed']['images']
    assert images[0]['image'] == {**_BLOB, 'ref': _LINK}


def test_dot_dict_keeps_its_nulls_and_converts_both_forms() -> None:
    value = DotDict({'link': _LINK, 'raw': {'$bytes': 'YWI'}, 'items': [CID(_CID), None]})

    assert to_data_model(value) == {'link': CID(_CID), 'raw': b'ab', 'items': [CID(_CID), None]}
    assert json.loads(to_data_model_json(value)) == {'link': _LINK, 'raw': {'$bytes': 'YWI'}, 'items': [_LINK, None]}


def test_extra_fields_are_kept() -> None:
    ref = models.ComAtprotoRepoStrongRef.Main.model_validate({'cid': _CID, 'uri': 'at://a', 'more': _LINK})

    assert to_data_model(ref)['more'] == CID(_CID)


def test_malformed_link_is_an_error() -> None:
    with pytest.raises(ValueError, match='CID'):
        to_data_model(DotDict({'link': {'$link': 'nope'}}))


def test_output_for_clients_is_unchanged() -> None:
    commit = get_model_as_dict(_make_commit(_CID))

    assert 'since' not in commit
    assert commit['commit'] == _CID


def test_only_objects_with_a_choice_of_types_name_theirs() -> None:
    assert '$type' not in to_data_model(_make_commit(_CID))['ops'][0]

    facet = models.AppBskyRichtextFacet.Main(
        features=[models.AppBskyRichtextFacet.Tag(tag='a')],
        index=models.AppBskyRichtextFacet.ByteSlice(byte_start=0, byte_end=1),
    )
    embed = models.AppBskyEmbedExternal.Main(
        external=models.AppBskyEmbedExternal.External(title='', description='', uri='https://a.example')
    )
    labels = models.ComAtprotoLabelDefs.SelfLabels(values=[models.ComAtprotoLabelDefs.SelfLabel(val='a')])
    record = models.AppBskyFeedPost.Record(
        text='a', created_at='2024-01-01T00:00:00Z', facets=[facet], embed=embed, labels=labels
    )
    post = to_data_model(models.ComAtprotoRepoCreateRecord.Data(repo='a.example', collection='a.b.c', record=record))

    assert post['record']['$type'] == 'app.bsky.feed.post'
    assert post['record']['embed']['$type'] == 'app.bsky.embed.external'
    assert '$type' not in post['record']['embed']['external']
    assert post['record']['labels'] == {'$type': 'com.atproto.label.defs#selfLabels', 'values': [{'val': 'a'}]}
    assert post['record']['facets'] == [
        {'features': [{'$type': 'app.bsky.richtext.facet#tag', 'tag': 'a'}], 'index': {'byteStart': 0, 'byteEnd': 1}}
    ]


def test_received_type_is_kept() -> None:
    op_type = 'com.atproto.sync.subscribeRepos#repoOp'
    op = _RepoOp.model_validate({'$type': op_type, 'action': 'delete', 'path': 'a.b.c/x', 'cid': None})
    commit = _make_commit(_CID).model_copy(update={'ops': [op]})

    assert to_data_model(commit)['ops'][0]['$type'] == op_type


def test_dictionary_with_models_inside() -> None:
    data = {'cid': CID(_CID), 'raw': b'ab', 'ref': models.AppBskyRichtextFacet.ByteSlice(byte_start=0, byte_end=1)}

    encoded = json.loads(to_data_model_json(data))
    assert (encoded['cid'], encoded['raw'], encoded['ref']['byteStart']) == (_LINK, {'$bytes': 'YWI'}, 0)


def test_deleted_record_of_a_space_keeps_its_nulls() -> None:
    entry = models.ComAtprotoSpaceListRepoOps.OpEntry(collection='a.b.c', rev='3jzfcijpj2z2a', rkey='x', prev=_CID)

    assert to_data_model(entry)['cid'] is None


@pytest.mark.parametrize('value', [{'$link': _CID, 'a': 1}, {'$bytes': 'YWI', 'a': 1}])
def test_only_a_lone_key_makes_a_link_or_bytes(value: t.Dict[str, t.Any]) -> None:
    assert to_data_model(DotDict({'value': value})) == {'value': value}
