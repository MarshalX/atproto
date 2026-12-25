import json
import types
import typing as t

import pytest
from atproto_client import models
from atproto_client.models import base
from atproto_client.models.bytes_type import BytesType
from atproto_core.cid import CID, CIDType
from atproto_lexicon.method import Query
from atproto_server import AsyncXrpcServer, XrpcServer
from atproto_server.routing import SUBPROTOCOL_CBOR, SUBPROTOCOL_JSON
from atproto_server.subscriptions import encode_message
from atproto_subscription.frames import Frame, MessageFrame

from tests.test_atproto_server.helpers import AnyServer, call, read_json, returning

_CID: t.Final = 'bafyreidfayvfuwqa7qlnopdjiqrxzs6blmoeu4rujcjtnci5beludirz2a'
_DID: t.Final = 'did:web:a.example'
_REV: t.Final = '3jzfcijpj2z2a'
_NSID: t.Final = 'com.example.links'


class _Links(base.ResponseModelBase):
    link: CIDType
    raw: BytesType
    created_at: t.Optional[str] = None


_LINKS: t.Any = types.SimpleNamespace(
    Main=Query(_NSID, params=None, output_ref=_Links, output_encoding='application/json')
)


@pytest.fixture(params=[XrpcServer, AsyncXrpcServer])
def server(request: pytest.FixtureRequest) -> AnyServer:
    server: AnyServer = request.param(validate_output='raise')
    return server


@pytest.mark.parametrize('output', [_Links(link=CID(_CID), raw=b'ab'), {'link': CID(_CID), 'raw': b'ab'}])
def test_links_and_bytes_of_an_output(server: AnyServer, output: object) -> None:
    server.add(_LINKS, returning(output))

    assert read_json(call(server, _NSID)) == {'link': {'$link': _CID}, 'raw': {'$bytes': 'YWI'}}


def test_python_name_in_an_output_is_an_error(server: AnyServer) -> None:
    server.add(_LINKS, returning({'link': CID(_CID), 'raw': b'ab', 'created_at': 'a'}))

    assert call(server, _NSID).status == 500


def test_deleted_record_keeps_its_null(server: AnyServer) -> None:
    space = models.ComAtprotoSpaceListRepoOps
    entry = space.OpEntry(collection='a.b.c', rkey='x', rev=_REV, cid=None, prev=_CID)
    commit = models.ComAtprotoSpaceDefs.Commit(
        data=b'a',
        repo=_DID,
        rev=_REV,
        space=f'at:space/{_DID}/com.example.forum/a',
        ver=1,
    )
    server.add(space, returning(space.Response(commit=commit, ops=[entry])))

    response = call(server, 'com.atproto.space.listRepoOps', f'repo={_DID}&space={commit.space}')
    assert read_json(response)['ops'] == [{'cid': None, 'collection': 'a.b.c', 'prev': _CID, 'rev': _REV, 'rkey': 'x'}]


def test_null_in_a_body_that_is_a_reference(server: AnyServer) -> None:
    server.add(models.ToolsOzoneSetUpsertSet, returning({'name': 'a'}))
    body = json.dumps({'name': 'abc', 'description': None}).encode()

    response = call(
        server, 'tools.ozone.set.upsertSet', method='POST', body=body, headers={'content-type': 'application/json'}
    )
    assert response.status == 400
    assert read_json(response)['message'] == 'Invalid body/description: Input should not be null'


def _create_commit() -> models.ComAtprotoSyncSubscribeRepos.Commit:
    repos = models.ComAtprotoSyncSubscribeRepos
    return repos.Commit(
        blobs=[],
        blocks=b'ab',
        commit=CID(_CID),
        ops=[repos.RepoOp(action='delete', path='a.b.c/x', cid=None, prev=CID(_CID))],
        rebase=False,
        repo=_DID,
        rev=_REV,
        seq=1,
        since=None,
        time='2024-01-01T00:00:00Z',
        too_big=False,
    )


def test_commit_in_a_cbor_frame() -> None:
    encoded = encode_message(_create_commit(), 'com.atproto.sync.subscribeRepos', SUBPROTOCOL_CBOR)

    frame = Frame.from_bytes(t.cast('bytes', encoded))
    assert isinstance(frame, MessageFrame)
    assert frame.type == '#commit'
    assert (frame.body['since'], frame.body['commit']) == (None, CID(_CID))
    assert frame.body['ops'] == [{'action': 'delete', 'path': 'a.b.c/x', 'cid': None, 'prev': CID(_CID)}]


def test_commit_in_a_json_frame() -> None:
    payload = json.loads(encode_message(_create_commit(), 'com.atproto.sync.subscribeRepos', SUBPROTOCOL_JSON))[
        'payload'
    ]

    assert payload['$type'] == 'com.atproto.sync.subscribeRepos#commit'
    assert (payload['since'], payload['commit'], payload['blocks']) == (None, {'$link': _CID}, {'$bytes': 'YWI'})
    assert payload['ops'] == [{'action': 'delete', 'path': 'a.b.c/x', 'cid': None, 'prev': {'$link': _CID}}]
