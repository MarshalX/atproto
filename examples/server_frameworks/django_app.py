"""Django application with an XRPC method and an ordinary route.

pip install atproto django
"""

import os
import typing as t

import django
from atproto import models
from atproto_server import Context, XrpcServer
from atproto_server.auth import BearerAuth
from atproto_server.exceptions import InvalidRequestError
from atproto_server.ext.django import mount_xrpc, require_auth
from django.conf import settings
from django.core.management import execute_from_command_line
from django.http import HttpRequest, HttpResponse
from django.urls import path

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

settings.configure(ROOT_URLCONF=__name__, ALLOWED_HOSTS=['127.0.0.1', 'localhost'])
django.setup()


@require_auth(auth)
def me(request: HttpRequest, user: str) -> HttpResponse:
    return HttpResponse(user)


urlpatterns: t.List[t.Any] = [path('me', me)]
mount_xrpc(urlpatterns, server)

if __name__ == '__main__':
    execute_from_command_line(['django', 'runserver', '--noreload', os.environ.get('PORT', '8000')])
