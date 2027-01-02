import contextlib
import threading
import typing as t

import typing_extensions as te
from atproto_client._response_limit import MAX_JSON_RESPONSE_SIZE
from atproto_client.client.base import ClientBase
from atproto_client.request import Request
from atproto_client.utils import paginate
from atproto_core._effects import run_flow
from atproto_core._locks import KeyedLocks
from atproto_core.uri import SpaceRef

from atproto_space._reader import _SpaceReaderBase, check_request, get_written_repos, is_writer

if t.TYPE_CHECKING:
    from atproto_client import models
    from atproto_identity.resolver import IdResolver
    from atproto_lexicon.space_type import SpaceType

    from atproto_space.credential import SpaceCredential
    from atproto_space.models import BlobReference, RepoChanges, RepoHead, RepoSnapshot, SpaceRecord, Writer

DelegationTokenProvider = t.Callable[[SpaceRef], t.Optional[str]]
ClientAttestationProvider = t.Callable[[str], str]
NotifyRegistrationProvider = t.Callable[[SpaceRef], t.Optional['models.ComAtprotoSpaceAuthorizeSpaceSync.Notify']]
CidLookup = t.Callable[[str, str], t.Optional[str]]


class _HostClient(ClientBase):
    """Client of a host that a stranger may have chosen."""

    @te.override
    def _get_max_json_response_size(self) -> int:
        return MAX_JSON_RESPONSE_SIZE


class SpaceReader(_SpaceReaderBase):
    """Reader of a space that acts for no account. For services that sync spaces.

    A request goes to the PDS of the account whose repo it reads, or to the host of the space
    when it reads no repo. It is authorized with a space credential, which the reader requests
    from the host of the space on the first read and renews on its own.

    Warning:
        Spaces are in beta. The methods can change together with the protocol.

    Args:
        space: URI of the space or a reference to it.
        space_type: Type of the space. The space must be of this type,
            and the records of other collections than the ones it declares are flagged as invalid.
        delegation_token_provider: Returns the delegation token of an account that reads the space,
            to exchange for a space credential. Only a space that anyone can read needs none.
        client_attestation_provider: Returns a client attestation for the given audience.
            For spaces that admit certain applications only.
        notify_registration_provider: Returns the endpoint that the host of the space notifies of updates.
            It is registered with every credential.
        id_resolver: Identity resolver. One that caches DID documents in memory by default. Readers can share it.
        request: HTTP client of the reader. Readers can share it. It must carry no session of an account,
            so the one of a client is refused.
    """

    def __init__(
        self,
        space: t.Union[str, SpaceRef],
        space_type: t.Optional['SpaceType'] = None,
        *,
        delegation_token_provider: t.Optional[DelegationTokenProvider] = None,
        client_attestation_provider: t.Optional[ClientAttestationProvider] = None,
        notify_registration_provider: t.Optional[NotifyRegistrationProvider] = None,
        id_resolver: t.Optional['IdResolver'] = None,
        request: t.Optional[Request] = None,
    ) -> None:
        if id_resolver is None:
            from atproto_identity.cache.in_memory_cache import DidInMemoryCache
            from atproto_identity.resolver import IdResolver

            id_resolver = IdResolver(cache=DidInMemoryCache())

        super().__init__(
            space,
            space_type,
            delegation_token_provider,
            client_attestation_provider,
            notify_registration_provider,
            id_resolver,
            request if request is not None else Request(),
        )
        self._locks: KeyedLocks[threading.Lock] = KeyedLocks(threading.Lock)

    @property
    def request(self) -> Request:
        """HTTP client of the reader."""
        request: Request = self._request
        return request

    def authorize(self, renew: bool = False) -> 'SpaceCredential':
        """Get the space credential, requesting it from the host of the space when needed.

        The first read requests the credential on its own. Call this method to learn early
        whether the space grants access.

        Args:
            renew: Request a new credential even when the current one is still good.

        Returns:
            :obj:`SpaceCredential`: Space credential.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        return self._authorize(renew)

    def list_writers(
        self, limit: t.Optional[int] = None, cursor: t.Optional[str] = None
    ) -> 'models.ComAtprotoSpaceListWriters.Response':
        """List the accounts that hold a repo in the space, as the host of the space knows them.

        Args:
            limit: Maximum number of repos to list.
            cursor: Revision of the space to list the repos updated after.

        Returns:
            :obj:`models.ComAtprotoSpaceListWriters.Response`: Latest update of each repo,
            in the order of the revisions of the space.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        return run_flow(self._list_writers_flow(limit, cursor))

    def writers(self, cursor: t.Optional[str] = None) -> t.Iterator['Writer']:
        """Iterate over the accounts that hold a repo in the space, in the order of their latest update.

        A repo that was removed from the space is listed as ``RepoRemoved``. A repo that is updated
        during the iteration can be listed again, and its last entry is the current one.

        Note:
            The highest ``space_rev`` listed so far is the cursor to list the repos updated since.
            The host of a space may forget a removal after 72 hours, so with an older cursor
            list every repo and drop the ones that are not listed.

        Args:
            cursor: Revision of the space to list the repos updated after.

        Yields:
            :obj:`models.ComAtprotoSpaceDefs.RepoWrite` or :obj:`models.ComAtprotoSpaceDefs.RepoRemoved`:
            Latest update of a repo. Entries of an unknown kind are left out.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """

        def fetch(params: t.Dict[str, t.Any]) -> 'models.ComAtprotoSpaceListWriters.Response':
            return self.list_writers(cursor=params['cursor'])

        for writer in paginate(fetch, {'cursor': cursor}).items():
            if is_writer(writer):
                yield writer

    def list_records(
        self,
        repo: t.Optional[str] = None,
        collection: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        cursor: t.Optional[str] = None,
        exclude_values: t.Optional[bool] = None,
    ) -> 'models.ComAtprotoSpaceListRecords.Response':
        """List the records of a repo in the space.

        Note:
            Listed records are not verified against the commit of the repo.

        Args:
            repo: DID of the account that the repo belongs to. A client reads the repo of its account by default.
            collection: NSID of the collection to list. Every collection by default.
            limit: Maximum number of records to list.
            cursor: Cursor of the page.
            exclude_values: List the records without their values.

        Returns:
            :obj:`models.ComAtprotoSpaceListRecords.Response`: Page of records.

        Raises:
            :class:`ValueError`: The repo is not given and the reader acts for no account.
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        return run_flow(self._list_records_flow(repo, collection, limit, cursor, exclude_values))

    def records(self, repo: t.Optional[str] = None, collection: t.Optional[str] = None) -> t.Iterator['SpaceRecord']:
        """Iterate over the records of a repo in the space, each flagged with whether it is valid.

        Note:
            Listed records are not verified against the commit of the repo.

        Args:
            repo: DID of the account that the repo belongs to. A client reads the repo of its account by default.
            collection: NSID of the collection to list. Every collection by default.

        Yields:
            :obj:`SpaceRecord`: Record of the repo.

        Raises:
            :class:`ValueError`: The repo is not given and the reader acts for no account.
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        repo = self._get_repo(repo)

        def fetch(params: t.Dict[str, t.Any]) -> 'models.ComAtprotoSpaceListRecords.Response':
            return self.list_records(repo, collection, cursor=params['cursor'])

        for record in paginate(fetch, {'cursor': None}).items():
            yield self._classify_record(repo, record.collection, record.rkey, record.cid, record.value, collection)

    def get_record(
        self, collection: str, rkey: str, repo: t.Optional[str] = None
    ) -> 'models.ComAtprotoSpaceGetRecord.Response':
        """Get a record of a repo in the space, verified against the MAC of its host.

        Note:
            A client gets no MAC for the repo of its account, and takes the record as its PDS sent it.

        Args:
            collection: NSID of the record collection.
            rkey: Record key.
            repo: DID of the account that the repo belongs to. A client reads the repo of its account by default.

        Returns:
            :obj:`models.ComAtprotoSpaceGetRecord.Response`: Record.

        Raises:
            :class:`ValueError`: The repo is not given and the reader acts for no account.
            :class:`atproto_space.exceptions.SpaceRepoVerificationError`: The record failed verification.
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        return run_flow(self._get_record_flow(collection, rkey, repo))

    def get_latest_commit(self, repo: t.Optional[str] = None) -> 'models.ComAtprotoSpaceDefs.Commit':
        """Get the current commit of a repo in the space, verified against the MAC of its host.

        Note:
            A client gets no MAC for the repo of its account, so only the form of the commit is checked.

        Args:
            repo: DID of the account that the repo belongs to. A client reads the repo of its account by default.

        Returns:
            :obj:`models.ComAtprotoSpaceDefs.Commit`: Commit of the repo.

        Raises:
            :class:`ValueError`: The repo is not given and the reader acts for no account.
            :class:`atproto_space.exceptions.SpaceRepoVerificationError`: The commit failed verification.
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        return run_flow(self._get_latest_commit_flow(repo))

    def get_blob(self, blob: 'BlobReference', repo: t.Optional[str] = None) -> bytes:
        """Get a blob of a repo in the space, verified against its CID.

        Args:
            blob: CID of the blob, or a reference to it as a record holds it, with a model or without one.
            repo: DID of the account that the repo belongs to. A client reads the repo of its account by default.

        Returns:
            :obj:`bytes`: Content of the blob.

        Raises:
            :class:`ValueError`: The repo is not given and the reader acts for no account,
                or the blob is not a CID of a blob or a reference to one.
            :class:`atproto_space.exceptions.SpaceRepoVerificationError`: The blob failed verification.
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        return run_flow(self._get_blob_flow(blob, repo))

    def list_blobs(
        self, repo: t.Optional[str] = None, limit: t.Optional[int] = None, cursor: t.Optional[str] = None
    ) -> 'models.ComAtprotoSpaceListBlobs.Response':
        """List the CIDs of the blobs that the records of a repo in the space refer to.

        Args:
            repo: DID of the account that the repo belongs to. A client reads the repo of its account by default.
            limit: Maximum number of blobs to list.
            cursor: Cursor of the page.

        Returns:
            :obj:`models.ComAtprotoSpaceListBlobs.Response`: Page of CIDs.

        Raises:
            :class:`ValueError`: The repo is not given and the reader acts for no account.
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        return run_flow(self._list_blobs_flow(repo, limit, cursor))

    def get_repo(self, repo: t.Optional[str] = None) -> 'RepoSnapshot':
        """Get a repo of the space in full, verified against the MAC of its host and against its commit.

        Note:
            The whole repo is read into memory. A client gets no MAC for the repo of its account,
            so the records are verified against the commit only.

        Args:
            repo: DID of the account that the repo belongs to. A client reads the repo of its account by default.

        Returns:
            :obj:`RepoSnapshot`: Records of the repo, and the state to sync the repo from later.

        Raises:
            :class:`ValueError`: The repo is not given and the reader acts for no account.
            :class:`atproto.exceptions.InvalidStarError`: The host did not answer with a STAR file.
            :class:`atproto_space.exceptions.SpaceRepoVerificationError`: The repo failed verification.
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        return run_flow(self._get_repo_flow(repo))

    def list_repo_ops(
        self,
        repo: t.Optional[str] = None,
        since: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        cursor: t.Optional[str] = None,
        exclude_values: t.Optional[bool] = None,
    ) -> 'models.ComAtprotoSpaceListRepoOps.Response':
        """List the operation log of a repo in the space, with the current commit of the repo.

        The commit is verified against the MAC of its host.

        Note:
            The operations are not verified. :py:meth:`sync_repo` applies them to a known state of the repo.
            A client gets no MAC for the repo of its account, so only the form of the commit is checked.

        Args:
            repo: DID of the account that the repo belongs to. A client reads the repo of its account by default.
            since: Revision of the repo to list the operations after.
            limit: Maximum number of operations to list.
            cursor: Cursor of the page.
            exclude_values: List the operations without the values of the records.

        Returns:
            :obj:`models.ComAtprotoSpaceListRepoOps.Response`: Page of operations.

        Raises:
            :class:`ValueError`: The repo is not given and the reader acts for no account.
            :class:`atproto_space.exceptions.SpaceRepoVerificationError`: The commit failed verification.
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        return run_flow(self._list_repo_ops_flow(repo, since, limit, cursor, exclude_values))

    def sync_repo(self, head: 'RepoHead', lookup: CidLookup, repo: t.Optional[str] = None) -> 'RepoChanges':
        """Bring a known state of a repo in the space up to date from the operation log of the repo.

        Every operation is checked against the known state, and the resulting state against the commit
        of the repo, which is verified against the MAC of its host.

        Args:
            head: Known state of the repo. The ``head`` that the repo was read or synced with last.
            lookup: Returns the CID of a record in the known state of the repo by its collection and record key,
                or :obj:`None` when there is no such record.
            repo: DID of the account that the repo belongs to. A client reads the repo of its account by default.

        Returns:
            :obj:`RepoChanges`: Changes of the records since the known state.

        Raises:
            :class:`ValueError`: The repo is not given and the reader acts for no account.
            :class:`atproto_space.exceptions.RepoGapError`: The operation log does not continue the known state.
            :class:`atproto_space.exceptions.SpaceRepoVerificationError`: The repo failed verification.
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        return run_flow(self._sync_repo_flow(head, lookup, repo))

    def pull_repo(
        self, head: t.Optional['RepoHead'] = None, lookup: t.Optional[CidLookup] = None, repo: t.Optional[str] = None
    ) -> t.Union['RepoChanges', 'RepoSnapshot', None]:
        """Bring a repo in the space up to date.

        The repo is synced from its known state. It is read in full when there is no known state,
        for example on the first pull, or when the operation log does not continue the known state.

        Args:
            head: Known state of the repo, if any. The ``head`` that the repo was pulled with last.
            lookup: Returns the CID of a record in the known state of the repo by its collection and record key,
                or :obj:`None` when there is no such record. Required with the known state.
            repo: DID of the account that the repo belongs to. A client reads the repo of its account by default.

        Returns:
            :obj:`RepoChanges`: Changes of the records since the known state,
            :obj:`RepoSnapshot` when the repo was read in full and its records replace every known one,
            or :obj:`None` when the host has no such repo, so every known record of it is gone.

        Raises:
            :class:`ValueError`: The repo is not given and the reader acts for no account,
                or the known state is given without the lookup.
            :class:`atproto_space.exceptions.RepoGapError`: The repo in full is older than the known state.
            :class:`atproto.exceptions.InvalidStarError`: The host did not answer with a STAR file.
            :class:`atproto_space.exceptions.SpaceRepoVerificationError`: The repo failed verification.
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        return run_flow(self._pull_repo_flow(head, lookup, repo))

    def all_records(self) -> t.Iterator['SpaceRecord']:
        """Iterate over the records of every repo in the space, each flagged with whether it is valid.

        Each repo is read in full and verified before its records are yielded. The repos that were removed
        from the space are left out, and so are the ones that are not found, taken down, suspended or deactivated.

        Yields:
            :obj:`SpaceRecord`: Record of the space.

        Raises:
            :class:`atproto.exceptions.InvalidStarError`: The host did not answer with a STAR file.
            :class:`atproto_space.exceptions.SpaceRepoVerificationError`: A repo failed verification.
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        for repo in get_written_repos(self.writers()):
            snapshot = run_flow(self._get_readable_repo_flow(repo))
            if snapshot is None:
                continue

            for record in snapshot.records:
                yield self._classify_record(repo, record.collection, record.rkey, record.cid, record.value)

    @te.override
    def _xrpc(self, service: str) -> _HostClient:
        # a client may have been given the request since the reader was built
        check_request(self._request)
        return _HostClient(service, self._request)

    @te.override
    def _authorize(self, renew: bool = False, rejected: t.Optional['SpaceCredential'] = None) -> 'SpaceCredential':
        credential = self._get_usable_credential(renew, rejected)
        if credential is not None:
            return credential

        with self._credential_lock():
            return run_flow(self._authorize_flow(renew, rejected))

    @contextlib.contextmanager
    def _credential_lock(self) -> t.Generator[None, None, None]:
        lock = self._locks.enter(self._uri)
        try:
            with lock:
                yield
        finally:
            self._locks.leave(self._uri)
