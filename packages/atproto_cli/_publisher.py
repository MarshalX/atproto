"""Publication of lexicons from a directory to the repository of an account."""

import difflib
import json
import typing as t
from dataclasses import dataclass
from pathlib import Path

import dns.resolver
from atproto_client import Client, models
from atproto_core._effects import run_flow
from atproto_core._safe_http import HttpClient
from atproto_core.exceptions import AtProtocolError
from atproto_core.nsid import NSID
from atproto_core.uri.space import is_did
from atproto_identity.cache.in_memory_cache import DidInMemoryCache
from atproto_identity.did.atproto_data import AtprotoData
from atproto_identity.resolver import IdResolver
from atproto_lexicon._manifest import matches_any
from atproto_lexicon._resolution import LEXICON_COLLECTION, LexiconResolver
from atproto_lexicon._sources import FoundLexicon, read_lexicon
from atproto_lexicon.exceptions import LexiconNotPublishedError
from atproto_lexicon.models import LexiconDoc
from atproto_lexicon.parser import lexicon_parse
from atproto_lexicon.refs import _collect_with_references, get_referenced_nsids
from atproto_lexicon.validator import LexiconValidator
from atproto_repo._blocks import block_cid

Lexicons = t.Dict[str, FoundLexicon]


class LexiconPublishingError(AtProtocolError): ...


@dataclass(frozen=True)
class LexiconChange:
    """A record to write.

    Attributes:
        nsid: NSID of the lexicon.
        record: The new record.
        previous: The published record, if there is one.
        previous_cid: CID of the published record.
    """

    nsid: str
    record: t.Dict[str, t.Any]
    previous: t.Optional[t.Mapping[str, t.Any]] = None
    previous_cid: t.Optional[str] = None

    def describe(self) -> str:
        if self.previous is None:
            return f'create {self.nsid}'

        diff = difflib.unified_diff(_to_lines(self.previous), _to_lines(self.record), 'published', 'new', lineterm='')
        return '\n'.join([f'change {self.nsid}', *diff])


def read_lexicons(directory: Path) -> Lexicons:
    """Read all lexicons of a directory.

    Raises:
        :class:`LexiconManifestError`: A file is not the lexicon that its path names.
    """
    lexicons: Lexicons = {}
    for path in sorted(directory.rglob('*.json')):
        nsid = '.'.join(path.relative_to(directory).with_suffix('').parts)
        lexicon = read_lexicon(path, nsid, path.as_uri() if path.is_absolute() else str(path))
        if lexicon is not None:
            lexicons[nsid] = lexicon

    return lexicons


def select_lexicons(lexicons: Lexicons, patterns: t.Sequence[str]) -> Lexicons:
    """Get the lexicons that match at least one pattern.

    Raises:
        :class:`LexiconPublishingError`: A pattern matches nothing.
    """
    for pattern in patterns:
        if not any(matches_any([pattern], nsid) for nsid in lexicons):
            raise LexiconPublishingError(f'No lexicon matches {pattern}')

    return {nsid: lexicon for nsid, lexicon in lexicons.items() if matches_any(patterns, nsid)}


class LexiconPublisher:
    """Publishes lexicons of one account. Only :meth:`publish` needs its password.

    Args:
        account: Handle or DID.

    Raises:
        :class:`LexiconPublishingError`: The account has no PDS that a password can be sent to.
    """

    def __init__(self, account: str) -> None:
        self._http = HttpClient()
        self._id_resolver = IdResolver(cache=DidInMemoryCache())
        self._resolver = LexiconResolver(self._id_resolver, self._http, dns.resolver)

        self.did = account if is_did(account) else self._id_resolver.handle.ensure_resolve(account)
        pds = AtprotoData.from_did_doc(self._id_resolver.did.ensure_resolve(self.did)).pds
        if pds is None or not pds.startswith('https://'):
            raise LexiconPublishingError(f'{self.did} has no PDS with an HTTPS address')

        self.pds = pds

    def close(self) -> None:
        self._http.close()

    def find_foreign_authorities(self, nsids: t.Iterable[str]) -> t.List[str]:
        """Find the authorities whose lexicons are not published by the account, according to DNS.

        Raises:
            :class:`LexiconResolutionError`: DNS does not answer, or its answer is ambiguous.
        """
        authorities = sorted({NSID.from_str(nsid).authority for nsid in nsids})
        return [authority for authority in authorities if not self._is_authority(authority)]

    def find_changes(self, selected: Lexicons, available: Lexicons) -> t.List[LexiconChange]:
        """Compare lexicons with the published ones, and check those that differ.

        Args:
            selected: Lexicons to publish.
            available: Lexicons that the selected ones may refer to. Others are looked up in the network.

        Raises:
            :class:`LexiconCompilationError`: A lexicon is not valid.
            :class:`LexiconResolutionError`: The network does not answer, or a reference points to nothing.
        """
        changes = [change for lexicon in selected.values() for change in self._compare(lexicon)]
        if changes:
            self._check_references({change.nsid for change in changes}, available)

        return changes

    def publish(self, password: str, changes: t.Iterable[LexiconChange]) -> t.Iterator[LexiconChange]:
        """Write the records one by one, unless somebody else wrote them since they were compared.

        Yields:
            :obj:`LexiconChange`: Each change after it is written.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: The login or a write fails.
        """
        client = Client(self.pds)
        client.login(self.did, password, fetch_bsky_profile=False)

        for change in changes:
            self._write(client, change)
            yield change

    def _is_authority(self, authority: str) -> bool:
        try:
            return run_flow(self._resolver.find_authority_flow(authority)) == self.did
        except LexiconNotPublishedError:
            return False

    def _compare(self, lexicon: FoundLexicon) -> t.Iterator[LexiconChange]:
        nsid = lexicon.parsed.id
        record = {**lexicon.document, '$type': LEXICON_COLLECTION}
        published = run_flow(self._resolver.fetch_proof_flow(self.did, nsid))

        if published.cid is None:
            yield LexiconChange(nsid, record)
        elif block_cid(record) != published.cid:
            yield LexiconChange(nsid, record, published.value, str(published.cid))

    def _check_references(self, nsids: t.Set[str], available: Lexicons) -> None:
        documents = _collect_with_references(
            nsids, lambda missing: [self._get_document(nsid, available) for nsid in missing], get_referenced_nsids
        )
        LexiconValidator(documents.values())

    def _get_document(self, nsid: str, available: Lexicons) -> LexiconDoc:
        if nsid in available:
            return available[nsid].parsed

        return lexicon_parse(run_flow(self._resolver.resolve_flow(nsid)).document)

    def _write(self, client: Client, change: LexiconChange) -> None:
        # putRecord overwrites unless it gets the previous CID, and createRecord never overwrites
        if change.previous_cid is None:
            client.com.atproto.repo.create_record(
                models.ComAtprotoRepoCreateRecord.Data(
                    repo=self.did, collection=LEXICON_COLLECTION, rkey=change.nsid, record=change.record
                )
            )
            return

        client.com.atproto.repo.put_record(
            models.ComAtprotoRepoPutRecord.Data(
                repo=self.did,
                collection=LEXICON_COLLECTION,
                rkey=change.nsid,
                record=change.record,
                swap_record=change.previous_cid,
            )
        )


def _to_lines(document: t.Mapping[str, t.Any]) -> t.List[str]:
    return json.dumps(document, indent=2, sort_keys=True, default=str).splitlines()
