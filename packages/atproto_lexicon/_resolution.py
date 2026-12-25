"""Resolution of one lexicon: DNS, DID document, record with its proof."""

import json
import time
import types
import typing as t

import dns.exception
import dns.resolver
from atproto_core._effects import Flow, Sleep, call, call_blocking
from atproto_core._guarded_transport import get_time_left
from atproto_core._safe_http import AsyncHttpClient, HttpClient, HttpRequestError, HttpResponse, get_origin
from atproto_core.exceptions import AtProtocolError
from atproto_core.nsid import NSID
from atproto_core.uri.space import is_did
from atproto_identity.did.atproto_data import AtprotoData
from atproto_identity.exceptions import DidPlcResolverError, DidWebResolverError
from atproto_repo.exceptions import CommitSignatureError
from atproto_repo.proof import RecordProof, verify_record_proof
from dns.rdtypes.txtbase import TXTBase
from pydantic import ValidationError

from atproto_lexicon import models
from atproto_lexicon._data_model import TYPE_KEY, check_data
from atproto_lexicon._messages import shorten
from atproto_lexicon.exceptions import LexiconNotPublishedError, LexiconParsingError, LexiconResolutionError
from atproto_lexicon.parser import _describe_error, lexicon_parse
from atproto_lexicon.stores import ResolvedLexicon

if t.TYPE_CHECKING:
    from atproto_identity.resolver import AsyncIdResolver, IdResolver
    from dns.resolver import Answer

LEXICON_COLLECTION: t.Final = 'com.atproto.lexicon.schema'

_AUTHORITY_SUBDOMAIN: t.Final = '_lexicon'
_DID_PREFIX: t.Final = 'did='
_DNS_LIFETIME: t.Final = 5.0
_GET_RECORD_PATH: t.Final = '/xrpc/com.atproto.sync.getRecord'
_RETRY_DELAY: t.Final = 0.5


class _ServerUnavailableError(AtProtocolError): ...


_TEMPORARY_ERRORS: t.Final = (
    dns.exception.Timeout,
    dns.resolver.NoNameservers,
    DidPlcResolverError,
    DidWebResolverError,
    HttpRequestError,
    _ServerUnavailableError,
)


T = t.TypeVar('T')


def retry_flow(get_flow: t.Callable[[], Flow[T]]) -> Flow[T]:
    """Run a flow, and run it again if it fails for a reason that may pass."""
    try:
        return (yield from get_flow())
    except _TEMPORARY_ERRORS:
        yield Sleep(get_time_left(_RETRY_DELAY))
        return (yield from get_flow())


class LexiconResolver:
    """Resolves one NSID at a time, without following its references and without a cache."""

    def __init__(
        self,
        id_resolver: t.Union['IdResolver', 'AsyncIdResolver'],
        http: t.Union[HttpClient, AsyncHttpClient],
        dns_resolver: types.ModuleType,
    ) -> None:
        self._id_resolver = id_resolver
        self._http = http
        self._dns_resolver = dns_resolver

    def resolve_flow(self, nsid: str) -> Flow[ResolvedLexicon]:
        """Resolve a lexicon.

        Raises:
            :class:`LexiconNotPublishedError`: There is no such lexicon.
            :class:`LexiconResolutionError`: The lexicon can not be obtained, or it is not valid.
        """
        try:
            return (yield from retry_flow(lambda: self._resolve_once_flow(nsid)))
        except (AtProtocolError, dns.exception.DNSException, ValueError) as e:
            raise _describe_failure(f'Can not resolve lexicon {nsid}', e) from e

    def fetch_flow(self, did: str, nsid: str) -> Flow[t.Optional[ResolvedLexicon]]:
        """Get a lexicon from the repository of a given account, or :obj:`None` if it has no such lexicon.

        Raises:
            :class:`LexiconResolutionError`: The repository can not be read, or the lexicon is not valid.
        """
        try:
            return (yield from retry_flow(lambda: self._fetch_once_flow(did, nsid)))
        except (AtProtocolError, ValueError) as e:
            raise LexiconResolutionError(shorten(f'Can not get lexicon {nsid} from {did}: {e}')) from e

    def find_authority_flow(self, authority: str) -> Flow[str]:
        """Find the account that publishes the lexicons of an authority, such as ``example.com``.

        Raises:
            :class:`LexiconNotPublishedError`: The authority names no account.
            :class:`LexiconResolutionError`: DNS does not answer, or its answer is ambiguous.
        """
        try:
            return (yield from retry_flow(lambda: self._find_authority_once_flow(authority)))
        except (AtProtocolError, dns.exception.DNSException) as e:
            raise _describe_failure(f'Can not find the account of {authority}', e) from e

    def fetch_proof_flow(self, did: str, nsid: str) -> Flow[RecordProof]:
        """Get the record of a lexicon as it is, even if it is not a valid lexicon.

        Raises:
            :class:`LexiconResolutionError`: The repository can not be read.
        """
        try:
            return (yield from retry_flow(lambda: self._fetch_proof_once_flow(did, nsid)))
        except (AtProtocolError, ValueError) as e:
            raise LexiconResolutionError(shorten(f'Can not read {did}: {e}')) from e

    def _resolve_once_flow(self, nsid: str) -> Flow[ResolvedLexicon]:
        did = yield from self._find_authority_once_flow(NSID.from_str(nsid).authority)

        lexicon = yield from self._fetch_once_flow(did, nsid)
        if lexicon is None:
            raise LexiconNotPublishedError(f'{did} has no such lexicon')

        return lexicon

    def _fetch_once_flow(self, did: str, nsid: str) -> Flow[t.Optional[ResolvedLexicon]]:
        proof = yield from self._fetch_proof_once_flow(did, nsid)
        if proof.cid is None or proof.value is None:
            return None

        yield call_blocking(parse_document, nsid, proof.value)
        uri = f'at://{did}/{LEXICON_COLLECTION}/{nsid}'
        return ResolvedLexicon(nsid, uri, str(proof.cid), proof.value, time.time())

    def _fetch_proof_once_flow(self, did: str, nsid: str) -> Flow[RecordProof]:
        try:
            return (yield from self._fetch_record_flow(did, nsid, force_refresh=False))
        except CommitSignatureError:
            return (yield from self._fetch_record_flow(did, nsid, force_refresh=True))

    def _find_authority_once_flow(self, authority: str) -> Flow[str]:
        name = f'{_AUTHORITY_SUBDOMAIN}.{authority}'
        try:
            answers: Answer = yield call(self._dns_resolver.resolve, name, 'TXT', lifetime=get_time_left(_DNS_LIFETIME))
        except (dns.resolver.NXDOMAIN, dns.resolver.NoAnswer) as e:
            raise LexiconNotPublishedError(f'{name} has no TXT record') from e

        texts = [b''.join(answer.strings).decode(errors='replace') for answer in answers if isinstance(answer, TXTBase)]
        dids = [text[len(_DID_PREFIX) :] for text in texts if text.startswith(_DID_PREFIX)]
        if not dids:
            raise LexiconNotPublishedError(f'{name} has no TXT record with a DID')
        if len(dids) != 1 or not is_did(dids[0]):
            raise LexiconResolutionError(f'{name} must have exactly one TXT record with a DID')

        return dids[0]

    def _fetch_record_flow(self, did: str, nsid: str, *, force_refresh: bool) -> Flow[RecordProof]:
        did_doc = yield call(self._id_resolver.did.ensure_resolve, did, force_refresh)
        identity = AtprotoData.from_did_doc(did_doc)
        if identity.pds is None or identity.signing_key is None:
            raise LexiconResolutionError(f'DID document of {did} has no PDS or no signing key')

        url = f'{get_origin(identity.pds)}{_GET_RECORD_PATH}'
        params = {'did': did, 'collection': LEXICON_COLLECTION, 'rkey': nsid}
        response: HttpResponse = yield call(self._http.request, 'GET', url, params=params)
        ensure_success(response, url)

        proof: RecordProof = yield call_blocking(
            verify_record_proof, response.content, did, identity.signing_key, LEXICON_COLLECTION, nsid
        )
        return proof


def _describe_failure(message: str, error: Exception) -> LexiconResolutionError:
    is_absent = isinstance(error, LexiconNotPublishedError)
    error_type = LexiconNotPublishedError if is_absent else LexiconResolutionError
    return error_type(shorten(f'{message}: {error}'))


def ensure_success(response: HttpResponse, url: str) -> None:
    if response.is_success:
        return

    reason = f'Status code {response.status_code} from {url}'
    if response.status_code == 429 or response.status_code >= 500:
        raise _ServerUnavailableError(reason)

    raise LexiconResolutionError(reason)


def parse_document(nsid: str, document: t.Dict[str, t.Any]) -> models.LexiconDoc:
    """Parse a record that must be the lexicon with the given NSID.

    Raises:
        :class:`LexiconParsingError`: It is not.
    """
    if document.get(TYPE_KEY) != LEXICON_COLLECTION:
        raise LexiconParsingError(f'{TYPE_KEY} is not {LEXICON_COLLECTION}')

    return parse_json(nsid, document)


def parse_json(nsid: str, document: object) -> models.LexiconDoc:
    """Parse JSON data that must be the lexicon with the given NSID.

    Raises:
        :class:`LexiconParsingError`: It is not.
    """
    if not isinstance(document, dict):
        raise LexiconParsingError('Not a lexicon: expected an object')

    try:
        check_data(document)
        json.dumps(document)
        parsed = lexicon_parse(document)
    except (AtProtocolError, ValidationError, TypeError) as e:
        raise LexiconParsingError(f'Not a lexicon: {_describe_error(e)}') from e

    if parsed.id != nsid:
        raise LexiconParsingError(f'The document is for {parsed.id}')

    return parsed
