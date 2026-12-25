"""Pyramid application with an XRPC method and an ordinary route.

pip install atproto pyramid waitress
"""

import os
import typing as t

import waitress
from atproto import models
from atproto_server import Context, XrpcServer
from atproto_server.auth import BearerAuth
from atproto_server.exceptions import InvalidRequestError
from atproto_server.ext.pyramid import mount_xrpc, require_auth
from pyramid.config import Configurator
from pyramid.request import Request
from pyramid.response import Response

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
def me(request: Request, user: str) -> Response:
    return Response(user, content_type='text/plain')


with Configurator() as config:
    mount_xrpc(config, server)
    config.add_route('me', '/me')
    config.add_view(me, route_name='me')
    app = config.make_wsgi_app()

if __name__ == '__main__':
    waitress.serve(app, host='127.0.0.1', port=int(os.environ.get('PORT', '8000')))
