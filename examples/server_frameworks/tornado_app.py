"""Tornado application with an XRPC method and an ordinary route.

pip install atproto tornado
"""

import asyncio
import logging
import os
import typing as t

from atproto import models
from atproto_server import AsyncXrpcServer, Context
from atproto_server.auth import AsyncBearerAuth
from atproto_server.exceptions import InvalidRequestError
from atproto_server.ext.tornado import mount_xrpc, require_auth
from tornado.web import Application, RequestHandler

HANDLES = {'alice.example.com': 'did:plc:abc'}
TOKENS = {'secret-token': 'alice'}  # keep hashes of real tokens in a database

logger = logging.getLogger(__name__)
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


class Me(RequestHandler):
    @require_auth(auth)
    async def show(self, user: str) -> None:
        self.write(user)

    get = show


def log_request(handler: RequestHandler) -> None:
    # the default log has query strings, which may carry tokens
    logger.info('%d %s %s', handler.get_status(), handler.request.method, handler.request.path)


app = Application([('/me', Me)], log_function=log_request)
mount_xrpc(app, server)


async def main() -> None:
    logging.basicConfig(level=logging.INFO)
    app.listen(int(os.environ.get('PORT', '8000')), '127.0.0.1')
    await server.startup()
    try:
        await asyncio.Event().wait()
    finally:
        await server.shutdown()


if __name__ == '__main__':
    asyncio.run(main())
