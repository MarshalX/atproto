"""State of the in-memory PDS, apart from the way it is served."""

import threading
import time
import typing as t
from datetime import datetime, timezone

from atproto_client import models
from atproto_core._syntax import is_handle
from atproto_repo import CommitDiff, Write
from atproto_server.events import EventLog, MemoryEventStore

from atproto_testing._records import RecordValidator
from atproto_testing._repository import Repository
from atproto_testing.identities import Identities, derive_did
from atproto_testing.sessions import Account, AccountStatus, Sessions

DEFAULT_URL: t.Final = 'https://pds.test'

_Repos = models.ComAtprotoSyncSubscribeRepos


class PdsState:
    """Accounts with their repositories and sessions. The lock guards all of it.

    Args:
        did: DID of the PDS.
        identities: Collection for the new accounts.
        sessions: Tokens of the accounts.
        validator: Validator of new records.
    """

    def __init__(self, did: str, identities: Identities, sessions: Sessions, validator: RecordValidator) -> None:
        self.did = did
        self.identities = identities
        self.sessions = sessions
        self.validator = validator
        self.events: EventLog[_Repos.Message] = EventLog(_Repos, MemoryEventStore())
        self.lock = threading.RLock()
        self.url = DEFAULT_URL
        self.accounts: t.Dict[str, Account] = {}
        self.repositories: t.Dict[str, Repository] = {}
        self.created_at: t.Dict[str, int] = {}

    def create_account(self, handle: str, password: str, email: t.Optional[str]) -> Account:
        """Create an account and announce it.

        Raises:
            :class:`ValueError`: The handle is malformed or taken.
        """
        with self.lock:
            handle = self._check_handle(handle)
            identity = self.identities.create(handle, did=self._choose_did(handle), pds=self.url)
            self.created_at[identity.did] = max(time.time_ns() // 1_000_000, *self.created_at.values(), 0) + 1
            account = self.accounts[identity.did] = Account(identity, password, email)
            repository = self.repositories[identity.did] = Repository(identity.did, identity.signing_key)
            self._announce_account(account, repository)
            return account

    def find_account(self, identifier: str) -> t.Optional[Account]:
        """Find an account by its DID, handle or email address."""
        with self.lock:
            account = self.accounts.get(identifier)
            if account is not None:
                return account

            identifier = identifier.lower()
            for account in self.accounts.values():
                if identifier in (account.handle, account.email and account.email.lower()):
                    return account

            return None

    def is_handle_taken(self, handle: str, owner: t.Optional[Account] = None) -> bool:
        """Check whether anybody but the owner has a handle, here or on another PDS with the same identities."""
        if self.find_account(handle) not in (None, owner):
            return True

        return self.identities.is_handle_taken(handle, owner=None if owner is None else owner.did)

    def update_handle(self, account: Account, handle: str) -> None:
        """Change a handle and announce it, even if it is the same.

        Raises:
            :class:`ValueError`: The handle is malformed or taken.
        """
        with self.lock:
            self.identities.set_handle(account.identity, self._check_handle(handle, account))
            self._announce_identity(account)

    def set_status(self, account: Account, status: t.Optional[AccountStatus]) -> None:
        """Change the status of an account and announce it. The end of a deactivation also announces its state."""
        with self.lock:
            was_taken_down = account.status == 'takendown'
            account.status = status
            if status == 'takendown':
                self.sessions.revoke_all(account.did)

            self._announce_status(account.did, status)
            if status is None and not was_taken_down:
                self._announce_identity(account)
                self._announce_head(account.did)

    def delete_account(self, account: Account) -> None:
        """Remove an account with its repository and announce it."""
        with self.lock:
            del self.accounts[account.did], self.repositories[account.did]
            self.identities.release_handle(account.did)
            self._announce_status(account.did, 'deleted')

    def write(self, did: str, writes: t.Sequence[Write]) -> CommitDiff:
        """Make a commit in a repository and announce it."""
        diff = self.repositories[did].write(writes)
        self._announce_commit(did, diff)
        return diff

    def move(self, url: str) -> None:
        """Change the URL of the PDS in all DID documents."""
        with self.lock:
            self.url = url
            for did in self.accounts:
                self.identities.set_pds(did, url)

    def _check_handle(self, handle: str, owner: t.Optional[Account] = None) -> str:
        handle = handle.lower()
        if not is_handle(handle):
            raise ValueError(f'{handle!r} is not a handle')
        if self.is_handle_taken(handle, owner):
            raise ValueError(f'Handle already taken: {handle}')

        return handle

    def _choose_did(self, handle: str) -> str:
        did = derive_did(handle)
        attempt = 0
        while self.identities.has(did):
            attempt += 1
            did = derive_did(f'{handle}#{attempt}')

        return did

    def _announce_account(self, account: Account, repository: Repository) -> None:
        self._announce_identity(account)
        self._announce_status(account.did, None)
        self._announce_commit(account.did, repository.first_diff)
        self._announce_head(account.did)

    def _announce_identity(self, account: Account) -> None:
        self.events.append(_Repos.Identity(did=account.did, handle=account.handle, seq=0, time=_now()))

    def _announce_status(self, did: str, status: t.Optional[str]) -> None:
        self.events.append(_Repos.Account(did=did, active=status is None, status=status, seq=0, time=_now()))

    def _announce_head(self, did: str) -> None:
        repository = self.repositories[did]
        self.events.append(
            _Repos.Sync(did=did, blocks=repository.export_commit(), rev=repository.commit.rev, seq=0, time=_now())
        )

    def _announce_commit(self, did: str, diff: CommitDiff) -> None:
        self.events.append(
            _Repos.Commit(
                repo=did,
                commit=diff.cid,
                rev=diff.commit.rev,
                since=diff.since,
                prev_data=diff.prev_data,
                ops=diff.ops,
                blocks=diff.car,
                blobs=[],
                rebase=False,
                too_big=False,
                seq=0,
                time=_now(),
            )
        )


def _now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec='milliseconds').replace('+00:00', 'Z')
