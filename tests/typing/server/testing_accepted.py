import typing as t

import typing_extensions as te
from atproto_client import AsyncClient, Client
from atproto_server import AsyncXrpcServer, XrpcServer
from atproto_server.auth import ServiceAuth
from atproto_testing import Identities, run_lifespans, subscribe, test_client

from tests.typing.server.lexicons import subscription_params, subscription_plain

server = XrpcServer()
async_server = AsyncXrpcServer()
alice = Identities().create('alice.test')
auth = ServiceAuth('did:web:a.test', resolver=alice.identities.resolver)

te.assert_type(test_client(server, as_=alice), Client)
te.assert_type(test_client(async_server), AsyncClient)
te.assert_type(auth.with_resolver(alice.identities.resolver), ServiceAuth)

with run_lifespans(server):
    for event in subscribe(server, subscription_params, {'limit': 1}, as_=alice):
        te.assert_type(event, subscription_params.Event)


async def consume() -> None:
    async with run_lifespans(async_server):
        params = subscription_params.ServerParams(limit=1)
        async for event in subscribe(async_server, subscription_params, params):
            te.assert_type(event, subscription_params.Event)

        te.assert_type(subscribe(async_server, subscription_plain), t.AsyncGenerator[subscription_plain.Event, None])
