"""Registrations that every type checker must refuse."""

import typing as t

from atproto_server import AsyncBodyStream, AsyncXrpcServer, Context, Reply, XrpcRequest
from atproto_server.auth import AsyncAuth

from tests.typing.server.lexicons import (
    procedure_both,
    procedure_data,
    procedure_raw,
    query_params,
    query_plain,
    query_raw,
    subscription_params,
    subscription_plain,
)


class User:
    did: str = ''


class UserAuth(AsyncAuth[User]):
    async def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> User:
        return User()


server = AsyncXrpcServer()
auth = UserAuth()


@server.query(query_plain)  # pyrefly: ignore[bad-argument-type]
async def handler_1(params: query_params.ServerParams, ctx: Context[None]) -> query_plain.Response:
    return query_plain.Response(uri='')


@server.query(query_params)  # pyrefly: ignore[bad-argument-type]
async def handler_2(params: query_params.ServerParams, ctx: Context[None]) -> query_plain.Response:
    return query_plain.Response(uri='')


@server.query(query_params)  # pyrefly: ignore[bad-argument-type]
async def handler_3(params: query_params.ServerParams, ctx: Context[None]) -> Reply[query_plain.Response]:
    return Reply(query_plain.Response(uri=''))


@server.query(query_params)  # pyrefly: ignore[bad-argument-type]
async def handler_4(params: query_plain.ServerParams, ctx: Context[None]) -> query_params.Response:
    return query_params.Response(uri='')


@server.query(query_params, auth=auth)  # pyrefly: ignore[bad-argument-type]
async def handler_5(ctx: Context[User]) -> query_params.Response:
    return query_params.Response(uri='')


@server.query(query_plain)  # pyrefly: ignore[bad-argument-type]
async def handler_6(ctx: Context[User]) -> query_plain.Response:
    return query_plain.Response(uri='')


@server.query(query_plain, auth=auth.optional())  # pyrefly: ignore[bad-argument-type]
async def handler_7(ctx: Context[User]) -> query_plain.Response:
    return query_plain.Response(uri='')


@server.query(query_raw)  # pyrefly: ignore[bad-argument-type]
async def handler_8(params: query_raw.ServerParams, ctx: Context[None]) -> str:
    return ''


@server.query(procedure_data)  # pyrefly: ignore[no-matching-overload]
async def handler_9(data: procedure_data.Data, ctx: Context[None]) -> procedure_data.Response:
    return procedure_data.Response(uri='')


@server.procedure(procedure_both)  # pyrefly: ignore[bad-argument-type]
async def handler_10(data: procedure_both.Data, ctx: Context[None]) -> procedure_both.Response:
    return procedure_both.Response(uri='')


@server.procedure(procedure_data)  # pyrefly: ignore[bad-argument-type]
async def handler_11(data: procedure_both.Data, ctx: Context[None]) -> procedure_data.Response:
    return procedure_data.Response(uri='')


@server.procedure(procedure_raw)  # pyrefly: ignore[bad-argument-type]
async def handler_12(data: AsyncBodyStream, ctx: Context[None]) -> procedure_raw.Response:
    return procedure_raw.Response(uri='')


@server.procedure(procedure_raw, stream=True)  # pyrefly: ignore[bad-argument-type]
async def handler_13(data: bytes, ctx: Context[None]) -> procedure_raw.Response:
    return procedure_raw.Response(uri='')


@server.procedure(procedure_data, stream=True)  # pyrefly: ignore[no-matching-overload]
async def handler_14(data: AsyncBodyStream, ctx: Context[None]) -> procedure_data.Response:
    return procedure_data.Response(uri='')


@server.subscription(subscription_params)  # pyrefly: ignore[bad-argument-type]
async def handler_15(
    params: subscription_params.ServerParams, ctx: Context[None]
) -> t.AsyncIterator[subscription_plain.Event]:
    yield subscription_plain.Event(seq=1)
