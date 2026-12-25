"""Methods of lexicons that are known only at runtime."""

import typing as t

from atproto_lexicon import models
from atproto_lexicon.exceptions import LexiconValidationError
from atproto_lexicon.method import Procedure, Query, Subscription
from atproto_lexicon.params import ParamValue
from atproto_lexicon.validator import LexiconValidator

from atproto_server._json import parse_json_object
from atproto_server.exceptions import InvalidRequestError

if t.TYPE_CHECKING:
    from atproto_server.routing import Limits, Method

_JsonObject = t.Dict[str, t.Any]


class RuntimeMethod:
    """Takes the place of a generated lexicon module. Its parameters, input and output are dictionaries.

    Args:
        document: Lexicon of the method.
        dependencies: Lexicons that it refers to, and those that they refer to.

    Attributes:
        documents: All of these lexicons by NSID.

    Raises:
        :class:`TypeError`: The lexicon does not describe a method.
        :class:`LexiconCompilationError`: A dependency is missing.
    """

    def __init__(self, document: models.LexiconDoc, dependencies: t.Iterable[models.LexiconDoc] = ()) -> None:
        documents = [document, *dependencies]
        self._validator = LexiconValidator(documents)
        self.documents = {document.id: document for document in documents}
        self.Main: Method = _describe(document)

    def parse(self, query: str, max_length: int) -> t.Optional[t.Dict[str, ParamValue]]:
        """Parse a raw query string.

        Raises:
            :class:`InvalidRequestError`: The parameters do not match the lexicon.
        """
        if len(query) > max_length:
            raise InvalidRequestError('Query string is too long', status=414)
        if self.Main.params is None:
            return None

        try:
            return self._validator.parse_params(self.Main.nsid, query)
        except LexiconValidationError as e:
            raise InvalidRequestError(f'Invalid {e}') from None

    def parse_body(self, data: bytes, limits: 'Limits') -> _JsonObject:
        """Parse a JSON body and validate it.

        Raises:
            :class:`InvalidRequestError`: The body is not valid.
        """
        value = parse_json_object(data or b'{}', limits.json_depth, limits.json_values)
        try:
            self._validator.validate_input(self.Main.nsid, value)
        except LexiconValidationError as e:
            # generated methods call this part of a request `body`
            e.path = e.path.replace('input', 'body', 1)
            raise InvalidRequestError(f'Invalid {e}') from None

        return value

    def find_output_problem(self, output: object) -> t.Optional[str]:
        """Describe what is wrong with an output, or return :obj:`None` if it matches the lexicon."""
        try:
            self._validator.validate_output(self.Main.nsid, output)
        except LexiconValidationError as e:
            return str(e)

        return None


def _describe(document: models.LexiconDoc) -> 'Method':
    definition = document.defs.get('main')
    if not isinstance(definition, (models.LexXrpcQuery, models.LexXrpcProcedure, models.LexSubscription)):
        raise TypeError(f'{document.id} is not a lexicon of a method')

    params = None if definition.parameters is None else dict
    errors = _get_names(definition.errors)
    if isinstance(definition, models.LexSubscription):
        infos = _get_names(definition.infos)
        return Subscription(document.id, params, errors=errors, infos=infos, subprotocol=definition.subprotocol)

    output, output_encoding = _describe_body(definition.output)
    if isinstance(definition, models.LexXrpcQuery):
        return Query(document.id, params, output, output_encoding, errors)

    data, input_encoding = _describe_body(definition.input)
    return Procedure(document.id, params, data, input_encoding, output, output_encoding, errors)


def _describe_body(body: t.Optional[models.LexXrpcBody]) -> t.Tuple[t.Optional[t.Type[t.Any]], t.Optional[str]]:
    if body is None:
        return None, None

    return bytes if body.schema_ is None else dict, body.encoding


def _get_names(errors: t.Optional[t.List[models.LexXrpcError]]) -> t.Tuple[str, ...]:
    return tuple(error.name for error in errors or ())
