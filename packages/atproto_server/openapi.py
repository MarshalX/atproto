"""OpenAPI description of a server."""

import typing as t

import typing_extensions as te
from atproto_lexicon import models
from atproto_lexicon.method import Procedure, Subscription
from pydantic import BaseModel

from atproto_server._lexicon import RuntimeMethod
from atproto_server._lexicon_schemas import LexiconSchemas
from atproto_server._nsids import NsidPatterns
from atproto_server._schemas import JsonSchema, SchemaBuilder
from atproto_server.auth.admin import AdminAuth, AsyncAdminAuth
from atproto_server.auth.base import (
    AnyAuth,
    _AnyOfAuth,
    _AsyncAnyOfAuth,
    _AsyncOptionalAuth,
    _AsyncRequireAuth,
    _NoAuth,
    _OptionalAuth,
    _RequireAuth,
)
from atproto_server.auth.bearer import AsyncBearerAuth, BearerAuth
from atproto_server.auth.service import AsyncServiceAuth, ServiceAuth
from atproto_server.http import CONTENT_TYPE_JSON
from atproto_server.routing import Method, Route, get_subprotocol

OPENAPI_VERSION: t.Final = '3.1.0'

_ERROR_COMPONENT: t.Final = 'XrpcError'
_ERROR_SCHEMA: t.Final[JsonSchema] = {
    'type': 'object',
    'properties': {'error': {'type': 'string'}, 'message': {'type': 'string'}},
    'required': ['error'],
}

_SERVICE_AUTH: t.Final = 'serviceAuth'
_BEARER_AUTH: t.Final = 'bearerAuth'
_ADMIN_AUTH: t.Final = 'adminAuth'
_SCHEMES: t.Final[t.Dict[str, JsonSchema]] = {
    _SERVICE_AUTH: {
        'type': 'http',
        'scheme': 'bearer',
        'bearerFormat': 'JWT',
        'description': 'Short-lived token that an account or a service signs for one method',
    },
    _BEARER_AUTH: {'type': 'http', 'scheme': 'bearer'},
    _ADMIN_AUTH: {'type': 'http', 'scheme': 'basic'},
}
_SCHEME_BY_AUTH: t.Final[t.Tuple[t.Tuple[t.Tuple[type, ...], str], ...]] = (
    ((ServiceAuth, AsyncServiceAuth), _SERVICE_AUTH),
    ((BearerAuth, AsyncBearerAuth), _BEARER_AUTH),
    ((AdminAuth, AsyncAdminAuth), _ADMIN_AUTH),
)

_JSON_ERROR: t.Final[JsonSchema] = {CONTENT_TYPE_JSON: {'schema': {'$ref': f'#/components/schemas/{_ERROR_COMPONENT}'}}}
_SUBSCRIPTION_EXTENSION: t.Final = 'x-atproto-subscription'

SecuritySchemes = t.Mapping[t.Type[t.Any], JsonSchema]


def build_openapi(
    routes: t.Iterable[Route],
    *,
    title: str,
    version: str,
    description: t.Optional[str],
    server_url: t.Optional[str],
    methods: t.Optional[t.Collection[str]],
    prefix: str,
    security_schemes: t.Optional[SecuritySchemes],
) -> JsonSchema:
    """Describe methods as an OpenAPI document."""
    patterns = None if methods is None else NsidPatterns(methods)
    chosen = [route for route in routes if patterns is None or route.method.nsid in patterns]
    writer = _Writer(security_schemes or {})
    paths = {
        f'{prefix}/{route.method.nsid}': writer.describe_path(route)
        for route in sorted(chosen, key=lambda route: route.method.nsid)
    }

    info = {'title': title, 'version': version}
    if description is not None:
        info['description'] = description

    document: JsonSchema = {'openapi': OPENAPI_VERSION, 'info': info}
    if server_url is not None:
        document['servers'] = [{'url': server_url}]

    components: JsonSchema = {'schemas': writer.schemas.components}
    if writer.schemes:
        components['securitySchemes'] = writer.schemes

    return {**document, 'paths': paths, 'components': components}


class _Writer:
    def __init__(self, custom_schemes: SecuritySchemes) -> None:
        self.schemas = SchemaBuilder()
        self.schemas.components[_ERROR_COMPONENT] = dict(_ERROR_SCHEMA)
        self.schemes: t.Dict[str, JsonSchema] = {}
        self._custom_schemes = custom_schemes
        self._lexicons: t.Dict[RuntimeMethod, LexiconSchemas] = {}

    def describe_path(self, route: Route) -> JsonSchema:
        method = route.method
        security = self._describe_auth(route.auth)
        operation: JsonSchema = {
            'operationId': method.nsid,
            'tags': [method.nsid.rpartition('.')[0]],
            'security': security,
            'responses': {**self._describe_success(route), **_describe_errors(method, bool(security))},
        }

        description = None if route.runtime is None else _get_definition(route.runtime).description
        if description:
            operation['description'] = description

        parameters = self._describe_params(route)
        if parameters:
            operation['parameters'] = parameters
        if isinstance(method, Procedure) and method.input_encoding is not None:
            content = self._describe_body(route, method.input_encoding, method.input, 'input')
            operation['requestBody'] = {**_describe_text(route, 'input'), 'required': True, 'content': content}
        if isinstance(method, Subscription):
            operation[_SUBSCRIPTION_EXTENSION] = self._describe_messages(route, method)

        return {'post' if isinstance(method, Procedure) else 'get': operation}

    def _describe_params(self, route: Route) -> t.List[JsonSchema]:
        if route.runtime is None:
            return [] if route.method.params is None else self.schemas.describe_params(route.method.params)

        params = _get_definition(route.runtime).parameters
        return [] if params is None else self._get_lexicons(route.runtime).describe_params(params)

    def _describe_success(self, route: Route) -> JsonSchema:
        method = route.method
        if isinstance(method, Subscription):
            description = f'WebSocket connection that carries messages. Described in {_SUBSCRIPTION_EXTENSION}'
            return {'101': {'description': description}}

        response: JsonSchema = {'description': 'Success', **_describe_text(route, 'output')}
        if method.output_encoding is not None:
            response['content'] = self._describe_body(route, method.output_encoding, method.output, 'output')

        return {'200': response}

    def _describe_body(
        self, route: Route, encoding: str, body: t.Optional[t.Type[t.Any]], kind: te.Literal['input', 'output']
    ) -> JsonSchema:
        nsid = route.method.nsid
        if route.runtime is not None:
            declared: t.Optional[models.LexXrpcBody] = getattr(_get_definition(route.runtime), kind)
            if declared is None or declared.schema_ is None:
                return {encoding: {}}

            return {encoding: {'schema': self._get_lexicons(route.runtime).describe(declared.schema_, nsid)}}

        is_model = isinstance(body, type) and issubclass(body, BaseModel)
        return {encoding: {'schema': self.schemas.refer(body, f'{nsid}.{kind}')} if is_model else {}}

    def _describe_messages(self, route: Route, method: Subscription[t.Any, t.Any]) -> JsonSchema:
        return {
            'subprotocol': get_subprotocol(method),
            'messages': self._describe_message_types(route, method),
            'errors': list(method.errors),
            'infos': list(method.infos),
        }

    def _describe_message_types(self, route: Route, method: Subscription[t.Any, t.Any]) -> JsonSchema:
        if route.runtime is None:
            return {name: self.schemas.refer(model) for name, model in method.messages.items()}

        definition = _get_definition(route.runtime)
        assert isinstance(definition, models.LexSubscription)
        lexicons = self._get_lexicons(route.runtime)
        return {ref: lexicons.refer(ref, method.nsid) for ref in definition.message.schema_.refs}

    def _get_lexicons(self, runtime: RuntimeMethod) -> LexiconSchemas:
        return self._lexicons.setdefault(runtime, LexiconSchemas(runtime.documents, self.schemas))

    def _describe_auth(self, auth: AnyAuth[t.Any]) -> t.List[JsonSchema]:
        """List the alternatives. An empty one means that the caller may be anonymous."""
        if isinstance(auth, _NoAuth):
            return []
        if isinstance(auth, (_OptionalAuth, _AsyncOptionalAuth)):
            return [{}, *self._describe_auth(auth._auth)]
        if isinstance(auth, (_RequireAuth, _AsyncRequireAuth)):
            return self._describe_auth(auth._auth)
        if isinstance(auth, (_AnyOfAuth, _AsyncAnyOfAuth)):
            alternatives = [item for inner in auth._auths for item in self._describe_auth(inner) or [{}]]
            return [item for index, item in enumerate(alternatives) if item not in alternatives[:index]]

        return [{self._add_scheme(auth): []}]

    def _add_scheme(self, auth: AnyAuth[t.Any]) -> str:
        for custom_type, scheme in self._custom_schemes.items():
            if isinstance(auth, custom_type):
                self.schemes[custom_type.__name__] = scheme
                return custom_type.__name__

        for types, name in _SCHEME_BY_AUTH:
            if isinstance(auth, types):
                self.schemes[name] = _SCHEMES[name]
                return name

        name = type(auth).__name__
        self.schemes[name] = {'type': 'apiKey', 'in': 'header', 'name': 'Authorization'}
        return name


_MethodDefinition: te.TypeAlias = t.Union[models.LexXrpcQuery, models.LexXrpcProcedure, models.LexSubscription]


def _get_definition(runtime: RuntimeMethod) -> _MethodDefinition:
    definition = runtime.documents[runtime.Main.nsid].defs['main']
    assert isinstance(definition, (models.LexXrpcQuery, models.LexXrpcProcedure, models.LexSubscription))
    return definition


def _describe_text(route: Route, kind: te.Literal['input', 'output']) -> JsonSchema:
    """Get the description of a body, which generated modules do not have."""
    body = None if route.runtime is None else getattr(_get_definition(route.runtime), kind)
    return {'description': body.description} if body is not None and body.description else {}


def _describe_errors(method: Method, has_auth: bool) -> JsonSchema:
    responses: JsonSchema = {'400': _describe_error('Invalid request', method.errors)}
    if has_auth:
        responses['401'] = _describe_error('Missing or unacceptable credentials')
    responses['default'] = _describe_error('Any other error')
    return responses


def _describe_error(description: str, names: t.Sequence[str] = ()) -> JsonSchema:
    if not names:
        return {'description': description, 'content': _JSON_ERROR}

    known = {'properties': {'error': {'anyOf': [{'enum': list(names)}, {'type': 'string'}]}}}
    reference = _JSON_ERROR[CONTENT_TYPE_JSON]['schema']
    return {
        'description': f'{description}, or {", ".join(names)}',
        'content': {CONTENT_TYPE_JSON: {'schema': {'allOf': [reference, known]}}},
    }
