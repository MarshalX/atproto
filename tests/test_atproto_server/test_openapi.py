import json
import typing as t
from pathlib import Path

import jsonschema_specifications
import pytest
from atproto import models
from atproto_lexicon.method import Procedure, Query, Subscription
from atproto_lexicon.parser import lexicon_parse
from atproto_server import AsyncXrpcServer, XrpcRequest, XrpcServer
from atproto_server._schemas import SchemaBuilder
from atproto_server.auth import NO_AUTH, AdminAuth, Auth, ServiceAuth, any_of
from jsonschema import Draft202012Validator
from referencing import Resource

from tests.test_atproto_server import lexicons
from tests.test_atproto_server.helpers import returning

_SCHEMA_PATH = Path(__file__).parent / 'fixtures' / 'openapi-3.1-schema.json'
_DID = 'did:web:example.com'
_JSON = 'application/json'

_SCHEMA: t.Final[t.Dict[str, t.Any]] = json.loads(_SCHEMA_PATH.read_text())
# without this the validator reads the whole schema again for every reference
_REGISTRY: t.Final = (Resource[t.Any].from_contents(_SCHEMA) @ jsonschema_specifications.REGISTRY).crawl()
_DOCUMENT_VALIDATOR: t.Final = Draft202012Validator({'$ref': _SCHEMA['$id']}, registry=_REGISTRY)
_SCHEMA_VALIDATOR: t.Final = Draft202012Validator(Draft202012Validator.META_SCHEMA, registry=_REGISTRY)


class SessionAuth(Auth[str]):
    def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> str:
        return ''


def _check(document: t.Dict[str, t.Any]) -> None:
    """Check the document, every schema in it and every reference."""
    text = json.dumps(document)
    document = json.loads(text)
    _DOCUMENT_VALIDATOR.validate(document)
    for schema in document['components']['schemas'].values():
        _SCHEMA_VALIDATOR.validate(schema)

    names = {part.split('"')[0] for part in text.split('"#/components/schemas/')[1:]}
    assert names <= document['components']['schemas'].keys()


def _is_valid(document: t.Dict[str, t.Any], name: str, value: object) -> bool:
    schema = {'$ref': f'#/components/schemas/{name}', 'components': document['components']}
    is_valid: bool = Draft202012Validator(schema).is_valid(value)
    return is_valid


def _is_method(module: object) -> bool:
    return isinstance(getattr(module, 'Main', None), (Query, Procedure, Subscription))


def _describe(*modules: object, auth: Auth[t.Any] = NO_AUTH, **kwargs: t.Any) -> t.Dict[str, t.Any]:
    server = XrpcServer()
    for module in modules:
        server.add(module, returning(None), auth=auth)

    document: t.Dict[str, t.Any] = server.openapi(title='Test', version='1', **kwargs)
    _check(document)
    return document


def test_every_generated_method() -> None:
    server = XrpcServer()
    names = [name for name in vars(type(models.ids)) if not name.startswith('_')]
    for module in (getattr(models, name, None) for name in names):
        if _is_method(module):
            server.add(t.cast('t.Any', module), returning(None))

    document = server.openapi(title='Everything', version='1')

    _check(document)
    assert len(document['paths']) == len(server.routes) > 300
    # `{}` is what a type that the converter does not know becomes
    assert '"items": {}' not in json.dumps(document)
    for schema in document['components']['schemas'].values():
        assert all(schema['properties'].values())


def test_servers_describe_methods_alike() -> None:
    documents: t.List[t.Dict[str, t.Any]] = []
    for server in (XrpcServer(), AsyncXrpcServer()):
        server.add(models.AppBskyFeedGetFeedSkeleton, returning(None))
        documents.append(server.openapi(title='Test', version='1'))

    assert documents[0] == documents[1]


def test_parameters() -> None:
    operation = _describe(models.AppBskyFeedGetFeedSkeleton)['paths']['/xrpc/app.bsky.feed.getFeedSkeleton']['get']

    assert operation['parameters'] == [
        {'name': 'feed', 'in': 'query', 'required': True, 'schema': {'type': 'string', 'format': 'at-uri'}},
        {'name': 'cursor', 'in': 'query', 'required': False, 'schema': {'type': 'string'}},
        {
            'name': 'limit',
            'in': 'query',
            'required': False,
            'schema': {'type': 'integer', 'minimum': 1, 'maximum': 100, 'default': 50},
        },
    ]


def test_kinds_of_parameters() -> None:
    operation = _describe(lexicons.ECHO)['paths']['/xrpc/com.example.echo']['get']
    schemas = {parameter['name']: parameter['schema'] for parameter in operation['parameters']}

    assert schemas['pageLimit'] == {'type': 'integer', 'minimum': 1, 'maximum': 100, 'default': 50}
    assert schemas['flag'] == {'type': 'boolean'}
    assert schemas['tags'] == {'type': 'array', 'items': {'type': 'string'}, 'maxItems': 3}
    assert schemas['order'] == {'anyOf': [{'type': 'string', 'enum': ['asc', 'desc']}, {'type': 'string'}]}


def test_bodies() -> None:
    document = _describe(
        models.ComAtprotoRepoCreateRecord, models.ComAtprotoRepoUploadBlob, models.ComAtprotoSyncGetBlob
    )
    create = document['paths']['/xrpc/com.atproto.repo.createRecord']['post']
    upload = document['paths']['/xrpc/com.atproto.repo.uploadBlob']['post']
    download = document['paths']['/xrpc/com.atproto.sync.getBlob']['get']

    assert create['requestBody'] == {
        'required': True,
        'content': {_JSON: {'schema': {'$ref': '#/components/schemas/com.atproto.repo.createRecord.input'}}},
    }
    assert upload['requestBody'] == {'required': True, 'content': {'*/*': {}}}
    assert download['responses']['200']['content'] == {'*/*': {}}


def test_schemas_match_what_the_server_sends() -> None:
    document = _describe(models.AppBskyFeedGetFeedSkeleton, models.ComAtprotoRepoUploadBlob)
    skeleton = 'app.bsky.feed.getFeedSkeleton.output'
    upload = 'com.atproto.repo.uploadBlob.output'
    pin = {'$type': 'app.bsky.feed.defs#skeletonReasonPin'}
    blob = {'$type': 'blob', 'ref': {'$link': 'bafy'}, 'mimeType': 'image/png', 'size': 1}

    assert _is_valid(document, skeleton, {'feed': [{'post': 'at://did:plc:a/b.c.d/e', 'reason': pin}], 'cursor': 'a'})
    assert not _is_valid(document, skeleton, {'feed': [{}]})
    assert not _is_valid(document, skeleton, {'feed': [], 'cursor': None})
    assert _is_valid(document, upload, {'blob': blob})
    assert not _is_valid(document, upload, {'blob': {**blob, 'ref': 'bafy'}})


def test_members_of_unions_tell_their_type() -> None:
    document = _describe(models.ComAtprotoRepoApplyWrites, models.AppBskyFeedGetFeedSkeleton)
    write = {'$type': 'com.atproto.repo.applyWrites#delete', 'collection': 'a.b.c', 'rkey': 'a'}
    post = {'post': 'at://did:plc:a/b.c.d/e'}

    def is_accepted(write: t.Dict[str, str]) -> bool:
        return _is_valid(document, 'com.atproto.repo.applyWrites.input', {'repo': 'a.test', 'writes': [write]})

    def is_sent(reason: t.Dict[str, str]) -> bool:
        return _is_valid(document, 'app.bsky.feed.getFeedSkeleton.output', {'feed': [{**post, 'reason': reason}]})

    assert is_accepted(write)
    assert not is_accepted({name: value for name, value in write.items() if name != '$type'})
    assert not is_accepted({**write, '$type': 'com.example.other'})
    assert is_sent({'$type': 'com.example.other'})
    assert not is_sent({})


def test_errors() -> None:
    responses = _describe(models.AppBskyFeedGetFeedSkeleton)['paths']['/xrpc/app.bsky.feed.getFeedSkeleton']['get'][
        'responses'
    ]

    assert list(responses) == ['200', '400', 'default']
    assert responses['400']['description'] == 'Invalid request, or UnknownFeed'
    assert 'UnknownFeed' in json.dumps(responses['400']['content'])


@pytest.mark.parametrize(
    ('auth', 'security'),
    [
        (NO_AUTH, []),
        (ServiceAuth(_DID), [{'serviceAuth': []}]),
        (ServiceAuth(_DID).require(bool), [{'serviceAuth': []}]),
        (ServiceAuth(_DID).optional(), [{}, {'serviceAuth': []}]),
        (any_of(ServiceAuth(_DID), AdminAuth('secret')), [{'serviceAuth': []}, {'adminAuth': []}]),
        (any_of(ServiceAuth(_DID), NO_AUTH), [{'serviceAuth': []}, {}]),
        (SessionAuth(), [{'SessionAuth': []}]),
    ],
)
def test_auth(auth: Auth[t.Any], security: t.List[t.Dict[str, t.Any]]) -> None:
    document = _describe(lexicons.PING, auth=auth)
    operation = document['paths']['/xrpc/com.example.ping']['get']

    assert operation['security'] == security
    assert ('401' in operation['responses']) == bool(security)
    assert document['components'].get('securitySchemes', {}).keys() == {name for item in security for name in item}
    assert 'secret' not in json.dumps(document)


def test_custom_security_scheme() -> None:
    cookie = {'type': 'apiKey', 'in': 'cookie', 'name': 'session'}
    document = _describe(lexicons.PING, auth=SessionAuth(), security_schemes={SessionAuth: cookie})

    assert document['components']['securitySchemes'] == {'SessionAuth': cookie}


def test_subscription() -> None:
    document = _describe(models.ComAtprotoSyncSubscribeRepos)
    operation = document['paths']['/xrpc/com.atproto.sync.subscribeRepos']['get']
    described = operation['x-atproto-subscription']

    assert '101' in operation['responses']
    assert described['subprotocol'] == 'xrpc.v0.cbor'
    assert described['messages']['#commit'] == {'$ref': '#/components/schemas/com.atproto.sync.subscribeRepos.commit'}
    assert described['errors'] == ['FutureCursor', 'ConsumerTooSlow']

    operation_schema = document['components']['schemas']['com.atproto.sync.subscribeRepos.repoOp']
    assert operation_schema['required'] == ['action', 'path', 'cid']
    assert {'type': 'null'} in operation_schema['properties']['cid']['anyOf']


def test_only_chosen_methods() -> None:
    document = _describe(
        models.AppBskyFeedGetFeedSkeleton, models.ComAtprotoAdminDeleteAccount, methods=['app.bsky.*'], prefix=''
    )

    assert list(document['paths']) == ['/app.bsky.feed.getFeedSkeleton']
    assert 'deleteAccount' not in json.dumps(document)


def test_nothing_is_served_by_default() -> None:
    server = XrpcServer()
    server.openapi(title='Test', version='1')

    assert not server.http_routes


def test_info() -> None:
    document = _describe(description='About', server_url='https://example.com')

    assert document['info'] == {'title': 'Test', 'version': '1', 'description': 'About'}
    assert document['servers'] == [{'url': 'https://example.com'}]
    assert document['paths'] == {}


def test_models_with_one_name() -> None:
    builder = SchemaBuilder()
    first = builder.refer(models.AppBskyFeedGetFeedSkeleton.Response, 'name')
    second = builder.refer(models.AppBskyFeedGetTimeline.Response, 'name')

    assert (first, second) == ({'$ref': '#/components/schemas/name'}, {'$ref': '#/components/schemas/name_2'})


_NOTES = lexicon_parse(
    {
        'lexicon': 1,
        'id': 'com.example.defs',
        'defs': {
            'note': {
                'type': 'object',
                'required': ['text', 'parent'],
                'nullable': ['parent'],
                'properties': {
                    'text': {'type': 'string', 'minLength': 2, 'maxLength': 10},
                    'parent': {'type': 'ref', 'ref': '#note'},
                    'image': {'type': 'blob', 'maxSize': 100},
                    'link': {'type': 'cid-link'},
                    'data': {'type': 'bytes'},
                    'extra': {'type': 'unknown'},
                },
            },
            'other': {'type': 'object', 'properties': {}},
            'main': {'type': 'object', 'properties': {}},
        },
    }
)


def _describe_lexicon(kind: str, **definition: t.Any) -> t.Tuple[t.Dict[str, t.Any], t.Dict[str, t.Any]]:
    server = XrpcServer()
    definitions: t.Dict[str, t.Any] = {
        'main': {'type': kind, **definition},
        'event': {'type': 'object', 'properties': {}},
    }
    server.add_lexicon(
        lexicon_parse({'lexicon': 1, 'id': 'com.example.call', 'defs': definitions}),
        returning(None),
        dependencies=[_NOTES],
    )
    document: t.Dict[str, t.Any] = server.openapi(title='Test', version='1')
    _check(document)
    operation: t.Dict[str, t.Any] = next(iter(document['paths']['/xrpc/com.example.call'].values()))
    return document, operation


def test_lexicon_without_models() -> None:
    union = {'type': 'union', 'refs': ['com.example.defs#note', 'com.example.defs#other'], 'closed': True}
    document, operation = _describe_lexicon(
        'query',
        parameters={
            'type': 'params',
            'required': ['q'],
            'properties': {
                'q': {'type': 'string', 'format': 'datetime', 'description': 'Moment'},
                'limit': {'type': 'integer', 'minimum': 1, 'maximum': 100, 'default': 50},
                'tags': {'type': 'array', 'items': {'type': 'string'}, 'maxLength': 3},
            },
        },
        output={'encoding': 'application/json', 'schema': {'type': 'object', 'properties': {'item': union}}},
        errors=[{'name': 'NoSuchNote'}],
    )

    assert operation['parameters'] == [
        {
            'name': 'q',
            'in': 'query',
            'required': True,
            'schema': {'description': 'Moment', 'type': 'string', 'format': 'date-time'},
        },
        {
            'name': 'limit',
            'in': 'query',
            'required': False,
            'schema': {'type': 'integer', 'minimum': 1, 'maximum': 100, 'default': 50},
        },
        {
            'name': 'tags',
            'in': 'query',
            'required': False,
            'schema': {'type': 'array', 'items': {'type': 'string'}, 'maxItems': 3},
        },
    ]
    assert 'NoSuchNote' in operation['responses']['400']['description']

    note = 'com.example.defs.note'
    blob = {'$type': 'blob', 'ref': {'$link': 'bafy'}, 'mimeType': 'image/png', 'size': 100}
    assert _is_valid(document, note, {'text': 'é', 'parent': None, 'image': blob})
    assert _is_valid(document, note, {'text': 'ab', 'parent': {'text': 'cd', 'parent': None}})
    assert not _is_valid(document, note, {'text': 'ab'})
    assert not _is_valid(document, note, {'text': 'a' * 11, 'parent': None})
    assert not _is_valid(document, note, {'text': 'ab', 'parent': None, 'image': {**blob, 'size': 101}})
    assert not _is_valid(document, note, {'text': 'ab', 'parent': None, 'link': 'bafy'})

    schema = operation['responses']['200']['content']['application/json']['schema']
    validator = Draft202012Validator({**schema, 'components': document['components']})
    assert validator.is_valid({'item': {'$type': 'com.example.defs#other'}})
    assert not validator.is_valid({'item': {}})
    assert not validator.is_valid({'item': {'$type': 'com.example.defs#unknown'}})


@pytest.mark.parametrize('is_closed', [False, True])
def test_union_without_models(is_closed: bool) -> None:
    union = {'type': 'union', 'refs': ['com.example.defs#other'], 'closed': is_closed}
    schema = {'type': 'object', 'properties': {'item': union}}
    document, operation = _describe_lexicon('query', output={'encoding': _JSON, 'schema': schema})
    described = operation['responses']['200']['content'][_JSON]['schema']
    validator = Draft202012Validator({**described, 'components': document['components']})

    assert validator.is_valid({'item': {'$type': 'com.example.defs#other'}})
    assert validator.is_valid({'item': {'$type': 'com.example.unknown'}}) != is_closed


def test_union_that_refers_to_a_main_definition() -> None:
    union = {'type': 'union', 'refs': ['com.example.defs#main'], 'closed': True}
    schema = {'type': 'object', 'properties': {'item': union}}
    document, operation = _describe_lexicon('query', output={'encoding': _JSON, 'schema': schema})
    described = operation['responses']['200']['content'][_JSON]['schema']
    validator = Draft202012Validator({**described, 'components': document['components']})

    assert validator.is_valid({'item': {'$type': 'com.example.defs'}})
    assert not validator.is_valid({'item': {'$type': 'com.example.defs#main'}})


def test_methods_share_equal_definitions() -> None:
    def parse(name: str, **definitions: t.Any) -> t.Any:
        return lexicon_parse({'lexicon': 1, 'id': f'com.example.{name}', 'defs': definitions})

    def create_dependency(max_length: int) -> t.Any:
        text = {'type': 'string', 'maxLength': max_length}
        inner = {'type': 'object', 'properties': {'text': text, 'outer': {'type': 'ref', 'ref': '#outer'}}}
        outer = {
            'type': 'object',
            'properties': {'items': {'type': 'array', 'items': {'type': 'ref', 'ref': '#inner'}}},
        }
        same: t.Dict[str, t.Any] = {'type': 'object', 'properties': {}}
        return parse('shared', inner=inner, outer=outer, same=same)

    server = XrpcServer()
    for name, max_length in [('first', 5), ('second', 5), ('third', 6)]:
        refs = {ref: {'type': 'ref', 'ref': f'com.example.shared#{ref}'} for ref in ('outer', 'same')}
        output = {'encoding': _JSON, 'schema': {'type': 'object', 'properties': refs}}
        method = parse(name, main={'type': 'query', 'output': output})
        server.add_lexicon(method, returning(None), dependencies=[create_dependency(max_length)])

    document: t.Dict[str, t.Any] = server.openapi(title='Test', version='1')
    _check(document)
    prefix = 'com.example.shared'
    names = {name for name in document['components']['schemas'] if name.startswith(prefix)}
    assert names == {f'{prefix}.{name}' for name in ('inner', 'inner_2', 'outer', 'outer_2', 'same')}

    def is_valid(method: str, text: str) -> bool:
        operation = document['paths'][f'/xrpc/com.example.{method}']['get']
        schema = operation['responses']['200']['content'][_JSON]['schema']
        value = {'outer': {'items': [{'text': text}]}}
        return Draft202012Validator({**schema, 'components': document['components']}).is_valid(value)

    assert [is_valid(method, 'a' * 6) for method in ('first', 'second', 'third')] == [False, False, True]


def test_descriptions_without_models() -> None:
    text = {'type': 'string', 'minGraphemes': 1, 'maxGraphemes': 3, 'description': 'Text'}
    note = {'type': 'ref', 'ref': 'com.example.defs#other', 'description': 'Note'}
    image = {'type': 'blob', 'accept': ['image/png', 'image/jpeg']}
    schema = {
        'type': 'object',
        'properties': {'text': text, 'note': note, 'image': image, 'short': {'type': 'string', 'maxGraphemes': 2}},
    }
    _, operation = _describe_lexicon(
        'procedure',
        description='Call',
        input={'encoding': _JSON, 'description': 'Input', 'schema': schema},
        output={'encoding': _JSON, 'description': 'Output', 'schema': schema},
    )
    properties = operation['requestBody']['content'][_JSON]['schema']['properties']

    assert operation['description'] == 'Call'
    assert operation['requestBody']['description'] == 'Input'
    assert operation['responses']['200']['description'] == 'Output'
    assert properties['text']['description'] == 'Text\n\nLength: at least 1 and at most 3 graphemes'
    assert properties['image']['description'] == 'Types: image/png, image/jpeg'
    assert properties['short']['description'] == 'Length: at most 2 graphemes'
    assert properties['note'] == {'description': 'Note', '$ref': '#/components/schemas/com.example.defs.other'}


def test_procedure_and_subscription_without_models() -> None:
    _, procedure = _describe_lexicon('procedure', input={'encoding': 'image/*'})
    _, subscription = _describe_lexicon(
        'subscription', message={'schema': {'type': 'union', 'refs': ['#event']}}, errors=[{'name': 'FutureCursor'}]
    )

    assert procedure['requestBody'] == {'required': True, 'content': {'image/*': {}}}
    assert subscription['x-atproto-subscription']['messages'] == {
        '#event': {'$ref': '#/components/schemas/com.example.call.event'}
    }
    assert subscription['x-atproto-subscription']['errors'] == ['FutureCursor']
