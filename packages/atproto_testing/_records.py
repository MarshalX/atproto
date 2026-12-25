"""Checks of records and of what they refer to."""

import typing as t

from atproto_client.models.data_model import to_data_model
from atproto_client.models.record_registry import resolve_record_type
from atproto_core.cid import CID
from atproto_core.exceptions import InvalidAtUriError
from atproto_core.uri import AtUri
from atproto_core.uri.space import is_did
from atproto_lexicon._data_model import TYPE_KEY, is_blob, is_legacy_blob
from atproto_lexicon.exceptions import LexiconNotFoundError, LexiconValidationError
from atproto_lexicon.validator import LexiconValidator
from atproto_server._validation import STRICT_CONTEXT
from atproto_server.exceptions import InvalidRequestError
from pydantic import ValidationError

if t.TYPE_CHECKING:
    from atproto_lexicon.models import LexiconDoc

Record = t.Dict[str, t.Any]
ValidationStatus = t.Literal['valid', 'unknown']

_DID_SUBJECTS: t.Final = frozenset({'app.bsky.graph.follow', 'app.bsky.graph.block'})
_RECORD_SUBJECTS: t.Final = frozenset({'app.bsky.feed.like', 'app.bsky.feed.repost'})


class BlobReference(t.NamedTuple):
    """Blob that a record refers to."""

    cid: str
    mime_type: str
    size: int


class RecordValidator:
    """Checks records against given lexicons, and then against the models of the SDK.

    Args:
        lexicons: Documents for :class:`LexiconValidator`.
    """

    def __init__(self, lexicons: t.Iterable['LexiconDoc']) -> None:
        self._validator = LexiconValidator(lexicons)

    def validate(self, record: Record, rkey: str, is_required: t.Optional[bool]) -> t.Optional[ValidationStatus]:
        """Check a record.

        Args:
            record: Record with its ``$type``.
            rkey: Record key.
            is_required: The ``validate`` flag: never when false, and also for unknown types when true.

        Raises:
            :class:`InvalidRequestError`: The record is not valid.
        """
        if is_required is False:
            return None

        nsid = record[TYPE_KEY]
        try:
            self._validator.validate_record(record, rkey=rkey)
        except LexiconNotFoundError:
            return _validate_with_model(record, nsid, is_required)
        except LexiconValidationError as e:
            raise InvalidRequestError(f'Invalid {nsid} record: {e}') from e

        return 'valid'


def _validate_with_model(record: Record, nsid: str, is_required: t.Optional[bool]) -> ValidationStatus:
    model = resolve_record_type(nsid)
    if model is None:
        if is_required:
            raise InvalidRequestError(f'Unknown lexicon type: {nsid}')

        return 'unknown'

    try:
        model.model_validate(record, context=dict(STRICT_CONTEXT))
    except ValidationError as e:
        problem = e.errors()[0]
        path = '/'.join(['record', *map(str, problem['loc'])])
        raise InvalidRequestError(f'Invalid {nsid} record: {path}: {problem["msg"]}') from e

    return 'valid'


def read_record(value: t.Any, collection: str) -> Record:
    """Convert a record of a request to the form that DAG-CBOR decodes to, with its ``$type``.

    Raises:
        :class:`InvalidRequestError`: The record is malformed or belongs to another collection.
    """
    try:
        record = to_data_model(value)
    except ValueError as e:
        raise InvalidRequestError(f'Invalid record: {e}') from e

    record_type = record.setdefault(TYPE_KEY, collection)
    if record_type != collection:
        raise InvalidRequestError(f'Invalid $type: expected {collection}, got {record_type}')

    return record


def find_blobs(record: Record) -> t.List[BlobReference]:
    """Find the blobs that a record refers to.

    Raises:
        :class:`InvalidRequestError`: There is a blob of the old form.
    """
    found: t.List[BlobReference] = []
    todo: t.List[t.Any] = [record]
    while todo:
        value = todo.pop()
        if isinstance(value, list):
            todo.extend(t.cast('t.List[t.Any]', value))
        elif is_blob(value):
            found.append(BlobReference(str(value['ref']), value['mimeType'], value['size']))
        elif is_legacy_blob(value):
            raise InvalidRequestError(f'Legacy blobs are not allowed ({value["cid"]})')
        elif isinstance(value, dict):
            todo.extend(t.cast('Record', value).values())

    return found


def get_unique_subject(record: Record) -> t.Optional[str]:
    """Get the subject that an account may like, repost, follow or block only once."""
    subject = record.get('subject')
    if record[TYPE_KEY] in _DID_SUBJECTS:
        return subject if isinstance(subject, str) and is_did(subject) else None
    if record[TYPE_KEY] not in _RECORD_SUBJECTS or not isinstance(subject, dict):
        return None

    uri = t.cast('Record', subject).get('uri')
    return uri if isinstance(uri, str) and _is_at_uri(uri) else None


def _is_at_uri(value: str) -> bool:
    try:
        AtUri.from_str(value)
    except InvalidAtUriError:
        return False

    return True


def parse_cid(value: str) -> CID:
    """Parse a CID of a request.

    Raises:
        :class:`InvalidRequestError`: It is malformed.
    """
    try:
        return CID.decode(value)
    except ValueError as e:
        raise InvalidRequestError(f'Invalid CID: {value}') from e
