"""aiohttp application with an XRPC method and an ordinary route.

pip install atproto aiohttp
"""

import os
import typing as t

from aiohttp import web
from atproto import models
from atproto_server import AsyncXrpcServer, Context
from atproto_server.auth import AsyncBearerAuth
from atproto_server.exceptions import InvalidRequestError
from atproto_server.ext.aiohttp import mount_xrpc, require_auth

HANDLES = {'alice.example.com': 'did:plc:abc'}
TOKENS = {'secret-token': 'alice'}  # keep hashes of real tokens in a database

server = AsyncXrpcServer()


@server.query(models.ComAtprotoIdentityResolveHandle)
async def resolve_handle(
    params: models.ComAtprotoIdentityResolveHandle.ServerParams, ctx: Context
) -> models.ComAtprotoIdentityResolveHandle.Response:
    did = HANDLES.get(params.handle)
    if did is None:
        raise InvalidRequestError('Unknown handle', error='HandleNotFound')

    return models.ComAtprotoIdentityResolveHandle.Response(did=did)


async def find_user(token: str) -> t.Optional[str]:
    return TOKENS.get(token)


auth = AsyncBearerAuth(find_user)


@require_auth(auth)
async def me(request: web.Request, user: str) -> web.Response:
    return web.Response(text=user)


app = web.Application()
app.router.add_get('/me', me)
mount_xrpc(app, server)

if __name__ == '__main__':
    web.run_app(app, host='127.0.0.1', port=int(os.environ.get('PORT', '8000')))
