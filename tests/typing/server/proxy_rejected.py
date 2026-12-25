"""Proxies that every type checker must refuse."""

from atproto_server import AsyncXrpcServer, XrpcServer
from atproto_server.auth import AsyncServiceAuth, ServiceAuth, ServiceCredentials
from atproto_server.proxy import AsyncServiceProxy, ProxyRule, ProxySigner, ServiceProxy

rules = [ProxyRule('did:web:api.example.com#view', ['app.example.*'])]
auth = ServiceAuth('did:web:example.com')
async_auth = AsyncServiceAuth('did:web:example.com')


def choose(did: str) -> ProxySigner:
    raise NotImplementedError


async def choose_async(caller: ServiceCredentials) -> ProxySigner:
    raise NotImplementedError


def use(signer: ProxySigner, proxy: ServiceProxy[ServiceCredentials], other: AsyncServiceProxy[None]) -> None:
    ServiceProxy(auth=auth, signer=signer)  # pyrefly: ignore[missing-argument]
    ServiceProxy(allow=rules, signer=signer)  # pyrefly: ignore[missing-argument]
    ServiceProxy(allow=rules, auth=async_auth, signer=signer)  # pyrefly: ignore[bad-argument-type]
    ServiceProxy(allow=rules, auth=auth, signer=choose)  # pyrefly: ignore[bad-argument-type]
    ServiceProxy(allow=rules, auth=auth, signer=choose_async)  # pyrefly: ignore[bad-argument-type]
    AsyncXrpcServer(proxy=proxy)  # pyrefly: ignore[bad-argument-type]
    XrpcServer(proxy=other)  # pyrefly: ignore[bad-argument-type]
