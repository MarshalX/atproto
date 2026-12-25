"""Download of whole repositories from the hosts of their accounts."""

import typing as t
from dataclasses import dataclass

from atproto_core._effects import Flow, Sleep, call, call_blocking
from atproto_core._safe_http import (
    AsyncHttpClient,
    HttpClient,
    HttpRequestError,
    HttpResponse,
    ResponseTooLargeError,
    UnsafeUrlError,
    get_origin,
)
from atproto_core.exceptions import AtProtocolError

from atproto_repo._mst import Leaf, Node, Walker
from atproto_repo.commit import read_commit
from atproto_repo.exceptions import CommitVerificationError, MissingBlockError
from atproto_repo.sync._hosts import BUSY_WAIT
from atproto_repo.verify import MAX_COMMIT_SIZE, check_rev

if t.TYPE_CHECKING:
    from atproto_core.cid import CID
    from atproto_core.did_doc import DidDocument

    from atproto_repo._blocks import CarBlocks
    from atproto_repo.commit import RepoCommit
    from atproto_repo.sync._hosts import Hosts
    from atproto_repo.sync._identity import Identities
    from atproto_repo.sync.state import Reason

_INACTIVE_ERRORS: t.Final = {
    'RepoTakendown': 'takendown',
    'RepoSuspended': 'suspended',
    'RepoDeactivated': 'deactivated',
}
_NOT_FOUND_ERROR: t.Final = 'RepoNotFound'
_TOO_MANY_REQUESTS: t.Final = 429
_BUSY_PAUSE: t.Final = 0.5
_MAX_KEYS_EXPANSION: t.Final = 2  # keys share their prefixes, so few bytes can stand for long ones
_MAX_RECORDS_EXPANSION: t.Final = 10  # equal records share a block


class FetchError(AtProtocolError):
    """A repository could not be fetched.

    Attributes:
        inactive: Why the account is inactive, if that is what the host answered.
        wait: Seconds until the host may be asked, if it was not.
        reason: What the repository waits for.
        is_unknown: Whether the host does not have the repository.
    """

    def __init__(
        self,
        message: str,
        *,
        inactive: t.Optional[str] = None,
        wait: t.Optional[float] = None,
        reason: 'Reason' = 'host',
        is_unknown: bool = False,
    ) -> None:
        super().__init__(message)
        self.reason: Reason = reason
        self.inactive = inactive
        self.wait = wait
        self.is_unknown = is_unknown


@dataclass(frozen=True)
class Snapshot:
    """A verified repository."""

    commit: 'RepoCommit'
    records: t.Dict[str, 'CID']
    blocks: 'CarBlocks'
    invalid: t.FrozenSet['CID']  #: Records that are not maps.


def _read_snapshot(car: bytes, did: str, signing_key: str) -> Snapshot:
    _, commit, blocks = read_commit(car, len(car), did)
    check_rev(commit, commit.rev, None)
    commit.verify(signing_key)

    records = _read_records(commit.data, blocks, len(car))
    invalid = frozenset(cid for cid in set(records.values()) if not isinstance(blocks[cid], dict))
    return Snapshot(commit, records, blocks, invalid)


def _read_records(root: 'CID', blocks: 'CarBlocks', car_size: int) -> t.Dict[str, 'CID']:
    def read(cid: 'CID') -> t.Any:
        if cid not in blocks:
            raise MissingBlockError(cid)

        return blocks[cid]

    max_records_size = max(car_size * _MAX_RECORDS_EXPANSION, MAX_COMMIT_SIZE)
    keys_size = records_size = 0
    records: t.Dict[str, CID] = {}
    for entry in Walker(Node(root, read)).drain():
        if not isinstance(entry, Leaf):
            continue
        if entry.cid not in blocks:
            raise MissingBlockError(entry.cid)

        keys_size += len(entry.key)
        records_size += blocks.get_size(entry.cid)
        if keys_size > car_size * _MAX_KEYS_EXPANSION or records_size > max_records_size:
            raise CommitVerificationError('Repository is far larger than its file')

        records[entry.key] = entry.cid

    return records


def _read_document(document: 'DidDocument') -> t.Tuple[str, str, str]:
    """Get the signing key, the origin of the host and its endpoint."""
    signing_key, endpoint = document.get_did_key(), document.get_pds_endpoint()
    if signing_key is None or endpoint is None:
        raise FetchError('DID document has no signing key or no host', reason='key')

    try:
        return signing_key, get_origin(endpoint), endpoint
    except ValueError as e:
        raise FetchError(f'Invalid host {endpoint!r}', reason='key') from e


def _get_retry_after(response: HttpResponse) -> t.Optional[float]:
    value: str = response.headers.get('retry-after', '')
    return float(value) if value.isascii() and value.isdigit() else None


def _check_response(response: HttpResponse) -> None:
    if response.is_success:
        return

    body = response.json()
    error = body.get('error') if isinstance(body, dict) else None
    inactive = _INACTIVE_ERRORS.get(error) if isinstance(error, str) else None
    raise FetchError(
        f'Host answered with status {response.status_code}, error {error!r}',
        inactive=inactive,
        is_unknown=error == _NOT_FOUND_ERROR,
    )


class Fetcher:
    """Fetches repositories within the limits of their hosts."""

    def __init__(self, http: t.Union[HttpClient, AsyncHttpClient], identities: 'Identities', hosts: 'Hosts') -> None:
        self._http = http
        self._identities = identities
        self._hosts = hosts

    def fetch_flow(self, did: str) -> Flow[Snapshot]:
        """Fetch and verify a repository.

        Raises:
            :class:`atproto_core.exceptions.AtProtocolError`: If the identity, the host or the repository is unusable.
        """
        _, host, _ = _read_document((yield from self._look_up_flow(did, self._identities.find_flow(did))))
        wait = self._hosts.enter(host)
        if wait:
            if wait <= BUSY_WAIT:
                # else all accounts of the host are looked up long before their turn
                yield Sleep(_BUSY_PAUSE)

            raise FetchError(f'Host {host} is busy or failing', wait=wait)

        try:
            document = yield from self._look_up_flow(did, self._identities.refresh_flow(did))
            signing_key, current_host, endpoint = _read_document(document)
            if current_host != host:
                raise FetchError(f'{did} moved from {host} to {current_host}', wait=BUSY_WAIT)

            response = yield from self._request_flow(did, host, endpoint)
        finally:
            self._hosts.leave(host)

        _check_response(response)
        snapshot: Snapshot = yield call_blocking(_read_snapshot, response.content, did, signing_key)
        return snapshot

    @staticmethod
    def _look_up_flow(did: str, lookup: Flow['DidDocument']) -> Flow['DidDocument']:
        try:
            return (yield from lookup)
        except AtProtocolError as e:
            raise FetchError(f'Could not look up {did}: {e}', reason='key') from e

    def _request_flow(self, did: str, host: str, endpoint: str) -> Flow[HttpResponse]:
        try:
            url = f'{endpoint.rstrip("/")}/xrpc/com.atproto.sync.getRepo'
            response: HttpResponse = yield call(self._http.request, 'GET', url, params={'did': did})
        except (UnsafeUrlError, ResponseTooLargeError):
            raise
        except HttpRequestError:
            self._hosts.failed(host, None)
            raise

        if response.status_code == _TOO_MANY_REQUESTS or response.status_code >= 500:
            self._hosts.failed(host, _get_retry_after(response))
        else:
            self._hosts.succeeded(host)

        return response
