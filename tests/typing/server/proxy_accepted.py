import typing as t

import typing_extensions as te
from atproto_server import AsyncXrpcServer, XrpcRequest, XrpcServer
from atproto_server.auth import AsyncAuth, Auth
from atproto_server.proxy import AsyncServiceProxy, ProxyRule, ProxySigner, ServiceProxy


class Account:
    def __init__(self, signer: ProxySigner) -> None:
        self.signer = signer


class AccountAuth(Auth[Account]):
    @te.override
    def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> Account:
        raise NotImplementedError


class AsyncAccountAuth(AsyncAuth[Account]):
    @te.override
    async def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> Account:
        raise NotImplementedError


def choose(account: Account) -> ProxySigner:
    return account.signer


async def choose_async(account: Account) -> t.Optional[ProxySigner]:
    return account.signer


rules = [ProxyRule('did:web:api.example.com#view', ['app.example.*'])]

proxy = ServiceProxy(allow=rules, auth=AccountAuth(), signer=choose)
te.assert_type(proxy, ServiceProxy[Account])
XrpcServer(proxy=proxy)
ServiceProxy(allow=rules, auth=AccountAuth(), signer=lambda account: account.signer)

async_proxy = AsyncServiceProxy(allow=rules, auth=AsyncAccountAuth(), signer=choose_async)
te.assert_type(async_proxy, AsyncServiceProxy[Account])
AsyncXrpcServer(proxy=async_proxy)
AsyncServiceProxy(allow=rules, auth=AsyncAccountAuth(), signer=choose)
