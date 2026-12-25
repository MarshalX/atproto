"""Lexicon definitions compiled into functions. They expect values that passed `check_data`."""

import typing as t

import libipld
import typing_extensions as te

from atproto_lexicon import models
from atproto_lexicon._data_model import (
    TYPE_KEY,
    get_bytes_length,
    is_array,
    is_blob,
    is_legacy_blob,
    is_link,
    is_object,
)
from atproto_lexicon._messages import join_reasons, shorten
from atproto_lexicon.exceptions import LexiconCompilationError, LexiconValidationError
from atproto_lexicon.refs import _split_ref
from atproto_lexicon.string_formats import STRING_FORMATS

_MAIN_DEF_NAME: t.Final = 'main'
_ANY_MIME_TYPE: t.Final = '*/*'
_MAX_NESTED_DEFINITIONS: t.Final = 64

Check: te.TypeAlias = t.Callable[[object], None]


class DefinitionCompiler:
    """Compiles the definitions of many lexicons, which may refer to each other in any order."""

    def __init__(self, *, allow_legacy_blobs: bool = False) -> None:
        self._allow_legacy_blobs = allow_legacy_blobs
        self._checks: t.Dict[str, Check] = {}
        self._referrers: t.Dict[str, str] = {}
        self._nesting = 0

    def add_definition(self, doc_id: str, name: str, definition: models.LexDefinition) -> None:
        """Compile a definition for references to it. A definition that does not describe data is left out."""
        full_name = _get_full_name(doc_id, f'#{name}')

        if isinstance(definition, models.LexRecord):
            self._checks[full_name] = self._compile_object(doc_id, definition.record, full_name)
        elif isinstance(definition, models.LexObject):
            self._checks[full_name] = self._compile_object(doc_id, definition, full_name)
        elif isinstance(definition, models.LexToken):
            self._checks[full_name] = _compile_token(full_name)
        elif not isinstance(definition, models.LexMainDefinition):
            self._checks[full_name] = self.compile(doc_id, definition)

    def get_check(self, full_name: str) -> Check:
        return self._checks[full_name]

    def check_refs(self) -> None:
        """Check that every compiled reference has a definition.

        Raises:
            :class:`LexiconCompilationError`: A reference has none, or its definition does not describe data.
        """
        unresolved = sorted(self._referrers.keys() - self._checks.keys())
        if unresolved:
            details = join_reasons([f'{ref} (used by {self._referrers[ref]})' for ref in unresolved], ', ')
            raise LexiconCompilationError(f'References without a data definition: {details}')

    def compile(self, doc_id: str, definition: models.LexBase) -> Check:
        """Compile a definition that has no name of its own.

        Raises:
            :class:`LexiconCompilationError`: The definition nests others too deep.
        """
        if self._nesting >= _MAX_NESTED_DEFINITIONS:
            raise LexiconCompilationError(f'{doc_id} nests definitions deeper than {_MAX_NESTED_DEFINITIONS} levels')

        self._nesting += 1
        try:
            return self._compile_any(doc_id, definition)
        finally:
            self._nesting -= 1

    def _compile_any(self, doc_id: str, definition: models.LexBase) -> Check:
        if isinstance(definition, models.LexObject):
            return self._compile_object(doc_id, definition)
        if isinstance(definition, models.LexArray):
            return self._compile_array(doc_id, definition)
        if isinstance(definition, models.LexRef):
            return self._compile_ref(doc_id, definition)
        if isinstance(definition, models.LexRefUnion):
            return self._compile_union(doc_id, definition)
        if isinstance(definition, models.LexBlob):
            return _compile_blob(definition, self._allow_legacy_blobs)

        return _compile_leaf(definition)

    def compile_params(self, doc_id: str, parameters: models.LexXrpcParameters) -> Check:
        return self._compile_properties(doc_id, parameters.properties, required=parameters.required or [])

    def _compile_object(self, doc_id: str, definition: models.LexObject, type_name: t.Optional[str] = None) -> Check:
        return self._compile_properties(
            doc_id,
            definition.properties,
            required=definition.required or [],
            nullable=definition.nullable or [],
            type_name=type_name,
        )

    def _compile_properties(
        self,
        doc_id: str,
        definitions: t.Mapping[str, models.LexBase],
        *,
        required: t.Collection[str],
        nullable: t.Collection[str] = (),
        type_name: t.Optional[str] = None,
    ) -> Check:
        nullable_names = frozenset(nullable)
        checks: t.Dict[str, Check] = {}
        for name, definition in definitions.items():
            check_property = self.compile(doc_id, definition)
            checks[name] = _allow_null(check_property) if name in nullable_names else check_property

        required_names = [name for name in dict.fromkeys(required) if not _has_default(definitions[name])]

        def check(value: object) -> None:
            if not is_object(value):
                raise LexiconValidationError('expected an object')
            if type_name is not None and value.get(TYPE_KEY, type_name) != type_name:
                raise LexiconValidationError(f'expected {shorten(type_name)}', TYPE_KEY)

            for name in required_names:
                if name not in value:
                    raise LexiconValidationError('required property is missing', name)

            # a lexicon of a stranger may have far more properties than the value
            for name, item in value.items():
                check_property = checks.get(name)
                if check_property is None:
                    continue

                try:
                    check_property(item)
                except LexiconValidationError as e:
                    e.add_parent(name)
                    raise

        return check

    def _compile_array(self, doc_id: str, definition: models.LexArray) -> Check:
        check_item = self.compile(doc_id, definition.items)
        minimum, maximum = definition.min_length, definition.max_length

        def check(value: object) -> None:
            if not is_array(value):
                raise LexiconValidationError('expected an array')

            _check_length(len(value), minimum, maximum, 'items')

            for index, item in enumerate(value):
                try:
                    check_item(item)
                except LexiconValidationError as e:
                    e.add_parent(index)
                    raise

        return check

    def _compile_ref(self, doc_id: str, definition: models.LexRef) -> Check:
        name = self._add_ref(doc_id, definition.ref)
        checks = self._checks

        def check(value: object) -> None:
            checks[name](value)

        return check

    def _compile_union(self, doc_id: str, definition: models.LexRefUnion) -> Check:
        names = frozenset(self._add_ref(doc_id, ref) for ref in definition.refs)
        is_closed = bool(definition.closed)
        checks = self._checks

        def check(value: object) -> None:
            if not is_object(value):
                raise LexiconValidationError('expected an object')

            type_name = value.get(TYPE_KEY)
            if type_name is None:
                raise LexiconValidationError('required property is missing', TYPE_KEY)

            if type_name in names:
                checks[type_name](value)
            elif is_closed:
                raise LexiconValidationError('not one of the allowed types', TYPE_KEY)

        return check

    def _add_ref(self, doc_id: str, ref: str) -> str:
        full_name = _get_full_name(doc_id, ref)
        self._referrers.setdefault(full_name, doc_id)
        return full_name


def _get_full_name(doc_id: str, ref: str) -> str:
    """Get the name that data carries in its ``$type``."""
    nsid, name = _split_ref(doc_id, ref)
    return nsid if name == _MAIN_DEF_NAME else f'{nsid}#{name}'


def _compile_leaf(definition: models.LexBase) -> Check:
    if isinstance(definition, models.LexString):
        return _compile_string(definition)
    if isinstance(definition, models.LexInteger):
        return _compile_integer(definition)
    if isinstance(definition, models.LexBoolean):
        return _compile_boolean(definition)
    if isinstance(definition, models.LexBytes):
        return _compile_bytes(definition)
    if isinstance(definition, models.LexCidLink):
        return _check_link
    if isinstance(definition, models.LexUnknown):
        return _check_unknown

    raise LexiconCompilationError(f'{type(definition).__name__} does not describe data')


def _has_default(definition: models.LexBase) -> bool:
    has_default_type = isinstance(definition, (models.LexString, models.LexInteger, models.LexBoolean))
    return has_default_type and definition.default is not None


def _allow_null(check_value: Check) -> Check:
    def check(value: object) -> None:
        if value is not None:
            check_value(value)

    return check


def _compile_token(full_name: str) -> Check:
    def check(value: object) -> None:
        if value != full_name:
            raise LexiconValidationError(f'expected the token {shorten(full_name)}')

    return check


def _compile_string(definition: models.LexString) -> Check:
    constraints = _compile_string_constraints(definition)

    def check(value: object) -> None:
        if not isinstance(value, str):
            raise LexiconValidationError('expected a string')

        for check_constraint in constraints:
            check_constraint(value)

    return check


def _compile_string_constraints(definition: models.LexString) -> t.List[t.Callable[[str], None]]:
    constraints: t.List[t.Callable[[str], None]] = []

    if definition.const is not None:
        constraints.append(_compile_allowed_values([definition.const]))
    if definition.enum is not None:
        constraints.append(_compile_allowed_values(definition.enum))
    if definition.min_length is not None or definition.max_length is not None:
        constraints.append(_compile_text_length(definition.min_length, definition.max_length))
    if definition.min_graphemes is not None or definition.max_graphemes is not None:
        constraints.append(_compile_graphemes(definition.min_graphemes, definition.max_graphemes))
    if definition.format in STRING_FORMATS:
        constraints.append(_compile_format(definition.format))

    return constraints


def _compile_text_length(minimum: t.Optional[int], maximum: t.Optional[int]) -> t.Callable[[str], None]:
    def check(value: str) -> None:
        length = len(value) if value.isascii() else len(value.encode())
        _check_length(length, minimum, maximum, 'bytes')

    return check


def _compile_graphemes(minimum: t.Optional[int], maximum: t.Optional[int]) -> t.Callable[[str], None]:
    def check(value: str) -> None:
        # a grapheme has at least one character, so a short text needs no counting
        if minimum is None and maximum is not None and len(value) <= maximum:
            return

        _check_length(libipld.count_graphemes(value), minimum, maximum, 'graphemes')

    return check


def _compile_format(name: str) -> t.Callable[[str], None]:
    validate = STRING_FORMATS[name]

    def check(value: str) -> None:
        try:
            validate(value)
        except ValueError as e:
            raise LexiconValidationError(f'not a valid {name}') from e

    return check


def _compile_integer(definition: models.LexInteger) -> Check:
    minimum, maximum = definition.minimum, definition.maximum
    allowed = [definition.const] if definition.const is not None else definition.enum
    check_allowed = None if allowed is None else _compile_allowed_values(allowed)

    def check(value: object) -> None:
        if not isinstance(value, int) or isinstance(value, bool):
            raise LexiconValidationError('expected an integer')
        if minimum is not None and value < minimum:
            raise LexiconValidationError(f'less than {minimum}')
        if maximum is not None and value > maximum:
            raise LexiconValidationError(f'greater than {maximum}')
        if check_allowed is not None:
            check_allowed(value)

    return check


def _compile_boolean(definition: models.LexBoolean) -> Check:
    const = definition.const

    def check(value: object) -> None:
        if not isinstance(value, bool):
            raise LexiconValidationError('expected a boolean')
        if const is not None and value is not const:
            raise LexiconValidationError('not one of the allowed values')

    return check


def _compile_allowed_values(values: t.Iterable[t.Union[str, int]]) -> t.Callable[[t.Union[str, int]], None]:
    allowed = frozenset(values)

    def check(value: t.Union[str, int]) -> None:
        if value not in allowed:
            raise LexiconValidationError('not one of the allowed values')

    return check


def _compile_bytes(definition: models.LexBytes) -> Check:
    minimum, maximum = definition.min_length, definition.max_length

    def check(value: object) -> None:
        length = get_bytes_length(value)
        if length is None:
            raise LexiconValidationError('expected bytes')

        _check_length(length, minimum, maximum, 'bytes')

    return check


def _compile_blob(definition: models.LexBlob, allow_legacy: bool) -> Check:
    is_accepted = None if definition.accept is None else _compile_mime_types(definition.accept)
    max_size = definition.max_size

    def check(value: object) -> None:
        is_legacy = allow_legacy and is_legacy_blob(value)
        if not is_legacy and not is_blob(value):
            raise LexiconValidationError('expected a blob')
        if is_accepted is not None and not is_accepted(value['mimeType']):
            raise LexiconValidationError('not one of the accepted MIME types', 'mimeType')
        if max_size is not None and not is_legacy and value['size'] > max_size:
            raise LexiconValidationError(f'larger than {max_size} bytes', 'size')

    return check


def _compile_mime_types(accept: t.List[str]) -> t.Callable[[str], bool]:
    patterns = frozenset(accept)

    def is_accepted(mime_type: str) -> bool:
        main_type = mime_type.partition('/')[0]
        return not patterns.isdisjoint((_ANY_MIME_TYPE, mime_type, f'{main_type}/*'))

    return is_accepted


def _check_link(value: object) -> None:
    if not is_link(value):
        raise LexiconValidationError('expected a CID link')


def _check_unknown(value: object) -> None:
    if not is_object(value):
        raise LexiconValidationError('expected an object')


def _check_length(length: int, minimum: t.Optional[int], maximum: t.Optional[int], unit: str) -> None:
    if minimum is not None and length < minimum:
        raise LexiconValidationError(f'shorter than {minimum} {unit}')
    if maximum is not None and length > maximum:
        raise LexiconValidationError(f'longer than {maximum} {unit}')
