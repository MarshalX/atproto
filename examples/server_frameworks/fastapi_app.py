"""FastAPI application with an XRPC method and an ordinary route.

pip install atproto fastapi uvicorn
"""

import os
import typing as t

import uvicorn
from atproto import models
from atproto_server import AsyncXrpcServer, Context
from atproto_server.auth import AsyncBearerAuth
from atproto_server.exceptions import InvalidRequestError
from atproto_server.ext.fastapi import depends, mount_xrpc
from fastapi import FastAPI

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

app = FastAPI()
mount_xrpc(app, server)


@app.get('/me')
async def me(user: str = depends(auth)) -> str:
    return user


if __name__ == '__main__':
    uvicorn.run(app, port=int(os.environ.get('PORT', '8000')))
