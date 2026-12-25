"""Validation against lexicons that are known only at runtime."""

import typing as t
from dataclasses import dataclass

import typing_extensions as te

from atproto_lexicon import models
from atproto_lexicon._checks import Check, DefinitionCompiler
from atproto_lexicon._data_model import TYPE_KEY, check_data
from atproto_lexicon.exceptions import LexiconCompilationError, LexiconNotFoundError, LexiconValidationError
from atproto_lexicon.params import PARAMS_PATH, ParamType, ParamValue, get_param_types, parse_query

_LITERAL_KEY_PREFIX: t.Final = 'literal:'
_KEY_FORMATS: t.Final[t.Dict[str, str]] = {'any': 'record-key', 'nsid': 'nsid', 'tid': 'tid'}

_MethodDefinition: te.TypeAlias = t.Union[models.LexXrpcQuery, models.LexXrpcProcedure, models.LexSubscription]


def _expect_nothing(value: object) -> None:
    if value is not None:
        raise LexiconValidationError('not declared by the lexicon')


def _accept_anything(_: object) -> None:
    pass


@dataclass(frozen=True)
class _Record:
    check: Check
    check_key: Check


@dataclass(frozen=True)
class _Method:
    param_types: t.Dict[str, ParamType]
    param_defaults: t.Dict[str, ParamValue]
    check_params: Check
    check_input: Check
    check_output: Check
    check_message: Check


class LexiconValidator:
    """Checks data against lexicon documents.

    The documents are compiled once. An instance never changes afterwards, so threads can share it.

    Data is accepted both as JSON gives it, with ``$link`` and ``$bytes`` objects, and as decoded from DAG-CBOR,
    with :obj:`atproto_core.cid.CID` and :obj:`bytes`. Properties that a lexicon does not declare are allowed.
    A required property may be absent if it has a default, which is not filled in.

    Example:
        >>> validator = LexiconValidator([document, *dependencies])
        >>> validator.validate_record({'$type': 'com.example.note', 'text': 'hi'})

    Args:
        documents: Lexicons to compile, together with every lexicon that they refer to.
        allow_legacy_blobs: Also accept blobs of old records, which have only ``cid`` and ``mimeType``.
            Their size is unknown and is not checked.

    Raises:
        :class:`LexiconCompilationError`: A reference has no definition, or two documents have the same NSID.
    """

    def __init__(self, documents: t.Iterable[models.LexiconDoc], *, allow_legacy_blobs: bool = False) -> None:
        self._compiler = DefinitionCompiler(allow_legacy_blobs=allow_legacy_blobs)
        self._records: t.Dict[str, _Record] = {}
        self._methods: t.Dict[str, _Method] = {}

        nsids: t.Set[str] = set()
        for document in documents:
            if document.id in nsids:
                raise LexiconCompilationError(f'More than one document for {document.id}')

            nsids.add(document.id)
            self._add_document(document)

        self._compiler.check_refs()

    def validate_record(self, record: object, *, rkey: t.Optional[str] = None) -> None:
        """Check a record against the lexicon named by its ``$type``.

        Args:
            record: Record to check.
            rkey: Record key to check against the key type of the lexicon.

        Raises:
            :class:`LexiconNotFoundError`: No record lexicon has the NSID in ``$type``.
            :class:`LexiconValidationError`: The record or its key is not valid.
        """
        nsid = record.get(TYPE_KEY) if isinstance(record, dict) else None
        if not isinstance(nsid, str):
            raise LexiconValidationError('expected an object with a string $type', 'record')

        compiled = self._records.get(nsid)
        if compiled is None:
            raise LexiconNotFoundError('No record lexicon for the $type of the record')

        _validate('record', compiled.check, record)
        if rkey is not None:
            _validate('rkey', compiled.check_key, rkey)

    def parse_params(self, nsid: str, query: str) -> t.Dict[str, ParamValue]:
        """Convert a query string to typed parameters, apply the defaults and check the result.

        Args:
            nsid: NSID of the method.
            query: Query string without the leading question mark.

        Returns:
            :obj:`dict`: Declared parameters by name. An absent one without a default is left out.

        Raises:
            :class:`LexiconNotFoundError`: No method lexicon has this NSID.
            :class:`LexiconValidationError`: The parameters are not valid.
        """
        method = self._get_method(nsid)
        params = {**method.param_defaults, **parse_query(query, method.param_types)}
        _validate(PARAMS_PATH, method.check_params, params)

        return params

    def validate_params(self, nsid: str, params: t.Mapping[str, object]) -> None:
        """Check typed parameters of a method.

        Raises:
            :class:`LexiconNotFoundError`: No method lexicon has this NSID.
            :class:`LexiconValidationError`: The parameters are not valid.
        """
        _validate(PARAMS_PATH, self._get_method(nsid).check_params, dict(params))

    def validate_input(self, nsid: str, data: object) -> None:
        """Check the input of a procedure. An input that has no schema is not looked at.

        Args:
            nsid: NSID of the method.
            data: Decoded body, :obj:`None` if there is none.

        Raises:
            :class:`LexiconNotFoundError`: No method lexicon has this NSID.
            :class:`LexiconValidationError`: The input is not valid, or the method takes none.
        """
        _validate('input', self._get_method(nsid).check_input, data)

    def validate_output(self, nsid: str, data: object) -> None:
        """Check the output of a method. An output that has no schema is not looked at.

        Args:
            nsid: NSID of the method.
            data: Decoded body, :obj:`None` if there is none.

        Raises:
            :class:`LexiconNotFoundError`: No method lexicon has this NSID.
            :class:`LexiconValidationError`: The output is not valid, or the method returns none.
        """
        _validate('output', self._get_method(nsid).check_output, data)

    def validate_message(self, nsid: str, message: object) -> None:
        """Check a message of a subscription.

        Args:
            nsid: NSID of the subscription.
            message: Message with its full ``$type``, such as ``com.example.subscribe#event``.

        Raises:
            :class:`LexiconNotFoundError`: No method lexicon has this NSID.
            :class:`LexiconValidationError`: The message is not valid, or the method is not a subscription.
        """
        _validate('message', self._get_method(nsid).check_message, message)

    def _get_method(self, nsid: str) -> _Method:
        method = self._methods.get(nsid)
        if method is None:
            raise LexiconNotFoundError(f'No method lexicon for {nsid}')

        return method

    def _add_document(self, document: models.LexiconDoc) -> None:
        for name, definition in document.defs.items():
            self._compiler.add_definition(document.id, name, definition)

            if isinstance(definition, models.LexRecord):
                self._records[document.id] = self._compile_record(document.id, definition)
            elif isinstance(definition, (models.LexXrpcQuery, models.LexXrpcProcedure, models.LexSubscription)):
                self._methods[document.id] = self._compile_method(document.id, definition)

    def _compile_record(self, nsid: str, definition: models.LexRecord) -> _Record:
        key = definition.key
        if key.startswith(_LITERAL_KEY_PREFIX):
            key_definition = models.LexString(const=key[len(_LITERAL_KEY_PREFIX) :])
        else:
            key_definition = models.LexString(format=_KEY_FORMATS[key])

        return _Record(
            check=_check_data_first(self._compiler.get_check(nsid)),
            check_key=self._compiler.compile(nsid, key_definition),
        )

    def _compile_method(self, nsid: str, definition: _MethodDefinition) -> _Method:
        parameters = definition.parameters or models.LexXrpcParameters(type='params', properties={})
        check_input = check_output = check_message = _expect_nothing

        if isinstance(definition, models.LexSubscription):
            check_message = _check_data_first(self._compiler.compile(nsid, definition.message.schema_))
        else:
            check_output = self._compile_body(nsid, definition.output)
        if isinstance(definition, models.LexXrpcProcedure):
            check_input = self._compile_body(nsid, definition.input)

        return _Method(
            param_types=get_param_types(parameters),
            param_defaults=_get_param_defaults(parameters),
            check_params=_check_data_first(self._compiler.compile_params(nsid, parameters)),
            check_input=check_input,
            check_output=check_output,
            check_message=check_message,
        )

    def _compile_body(self, nsid: str, body: t.Optional[models.LexXrpcBody]) -> Check:
        if body is None:
            return _expect_nothing
        if body.schema_ is None:
            return _accept_anything

        return _check_data_first(self._compiler.compile(nsid, body.schema_))


def _get_param_defaults(parameters: models.LexXrpcParameters) -> t.Dict[str, ParamValue]:
    return {
        name: definition.default
        for name, definition in parameters.properties.items()
        if not isinstance(definition, models.LexArray) and definition.default is not None
    }


def _check_data_first(check_schema: Check) -> Check:
    def check(value: object) -> None:
        check_data(value)
        check_schema(value)

    return check


def _validate(root: str, check: Check, value: object) -> None:
    try:
        check(value)
    except LexiconValidationError as e:
        e.add_parent(root)
        raise
