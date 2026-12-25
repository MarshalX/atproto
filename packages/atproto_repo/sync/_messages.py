import typing as t

from atproto_client import models

Commit = models.ComAtprotoSyncSubscribeRepos.Commit
Sync = models.ComAtprotoSyncSubscribeRepos.Sync
Identity = models.ComAtprotoSyncSubscribeRepos.Identity
Account = models.ComAtprotoSyncSubscribeRepos.Account
Info = models.ComAtprotoSyncSubscribeRepos.Info

SubscribeReposEvent = t.Union[Commit, Sync, Identity, Account, Info]


def get_did(event: t.Union[Commit, Sync, Identity, Account]) -> str:
    return event.repo if isinstance(event, Commit) else event.did
