"""Builds keys, records, trees and events for the tests of repositories."""

import typing as t

import libipld
from atproto_client import models
from atproto_core.cid import CID
from atproto_crypto.did import private_key_to_did_key
from atproto_repo import CommitDiff, RepoCommit
from atproto_repo._blocks import block_cid
from cryptography.hazmat.primitives.asymmetric import ec

DID = 'did:plc:kvwvcn5iqfooopmyzvb4qzba'
REV = '3kaaaaaaaaa22'
COLLECTION = 'app.bsky.feed.post'

PRIVATE_KEY = ec.derive_private_key(1234567, ec.SECP256K1())
SIGNING_KEY = private_key_to_did_key(PRIVATE_KEY)
P256_PRIVATE_KEY = ec.derive_private_key(1234567, ec.SECP256R1())
OTHER_SIGNING_KEY = private_key_to_did_key(ec.derive_private_key(7654321, ec.SECP256K1()))

Blocks = t.Dict[CID, t.Any]


def post(text: str) -> t.Dict[str, t.Any]:
    return {'$type': COLLECTION, 'text': text, 'createdAt': '2026-12-05T00:00:00.000Z'}


def value_cid(value: object) -> CID:
    return block_cid({'value': value})


def add_block(blocks: Blocks, block: t.Any) -> CID:
    cid = block_cid(block)
    blocks[cid] = block
    return cid


def entry(key: str, value: CID, right: t.Optional[CID] = None, prefix: int = 0) -> t.Dict[str, t.Any]:
    return {'p': prefix, 'k': key.encode(), 'v': value, 't': right}


def signed_car(data: CID, blocks: t.Mapping[CID, t.Any], did: str = DID, rev: str = REV) -> t.Tuple[CID, bytes]:
    commit = RepoCommit(did=did, data=data, rev=rev).sign(PRIVATE_KEY)
    return commit.cid, libipld.encode_car([commit.cid], {commit.cid: commit.to_block(), **blocks})


def commit_event(diff: CommitDiff, **changes: t.Any) -> 'models.ComAtprotoSyncSubscribeRepos.Commit':
    event = models.ComAtprotoSyncSubscribeRepos.Commit(
        blobs=[],
        blocks=diff.car,
        commit=diff.cid,
        ops=diff.ops,
        prev_data=diff.prev_data,
        rebase=False,
        repo=diff.commit.did,
        rev=diff.commit.rev,
        seq=1,
        since=diff.since,
        time='2026-12-05T00:00:00.000Z',
        too_big=False,
    )
    return event.model_copy(update=changes)


def sync_event(diff: CommitDiff, **changes: t.Any) -> 'models.ComAtprotoSyncSubscribeRepos.Sync':
    event = models.ComAtprotoSyncSubscribeRepos.Sync(
        blocks=libipld.encode_car([diff.cid], {diff.cid: diff.commit.to_block()}),
        did=diff.commit.did,
        rev=diff.commit.rev,
        seq=1,
        time='2026-12-05T00:00:00.000Z',
    )
    return event.model_copy(update=changes)
