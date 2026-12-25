"""Bottle application with an XRPC method and an ordinary route.

pip install atproto bottle
"""

import os
import typing as t

from atproto import models
from atproto_server import Context, XrpcServer
from atproto_server.auth import BearerAuth
from atproto_server.exceptions import InvalidRequestError
from atproto_server.ext.bottle import mount_xrpc, require_auth
from bottle import Bottle

HANDLES = {'alice.example.com': 'did:plc:abc'}
TOKENS = {'secret-token': 'alice'}  # keep hashes of real tokens in a database

server = XrpcServer()


@server.query(models.ComAtprotoIdentityResolveHandle)
def resolve_handle(
    params: models.ComAtprotoIdentityResolveHandle.ServerParams, ctx: Context
) -> models.ComAtprotoIdentityResolveHandle.Response:
    did = HANDLES.get(params.handle)
    if did is None:
        raise InvalidRequestError('Unknown handle', error='HandleNotFound')

    return models.ComAtprotoIdentityResolveHandle.Response(did=did)


def find_user(token: str) -> t.Optional[str]:
    return TOKENS.get(token)


auth = BearerAuth(find_user)


@require_auth(auth)
def me(user: str) -> str:
    return user


app = Bottle()
mount_xrpc(app, server)
app.route('/me', callback=me)


if __name__ == '__main__':
    app.run(port=int(os.environ.get('PORT', '8000')))
