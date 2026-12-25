import typing as t

from atproto_server import (
    BodyStream,
    CallNext,
    Context,
    File,
    Limits,
    Redirect,
    Reply,
    XrpcRequest,
    XrpcResponse,
    XrpcRouter,
    XrpcServer,
)
from atproto_server.auth import NO_AUTH, Auth, any_of

from tests.typing.server.lexicons import (
    procedure_both,
    procedure_data,
    procedure_empty,
    procedure_params,
    procedure_raw,
    procedure_raw_params,
    query_params,
    query_plain,
    query_raw,
    subscription_params,
    subscription_plain,
)


class User:
    did: str = ''


class Admin:
    name: str = ''


class UserAuth(Auth[User]):
    def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> User:
        return User()


class AdminAuth(Auth[Admin]):
    def authenticate(self, request: XrpcRequest, nsid: str, params: object = None) -> Admin:
        return Admin()


server = XrpcServer()
auth = UserAuth()


@server.query(query_plain)
def handler_1(ctx: Context[None]) -> query_plain.Response:
    return query_plain.Response(uri='')


@server.query(query_plain, auth=auth)
def handler_2(ctx: Context[User]) -> query_plain.Response:
    return query_plain.Response(uri='')


@server.query(query_params)
def handler_3(params: query_params.ServerParams, ctx: Context[None]) -> query_params.Response:
    return query_params.Response(uri=str(params.limit))


@server.query(query_params, auth=auth)
def handler_4(params: query_params.ServerParams, ctx: Context[User]) -> query_params.Response:
    return query_params.Response(uri=str(params.limit))


@server.query(query_params)
def handler_5(params: query_params.ServerParams, ctx: Context[None]) -> Reply[query_params.Response]:
    return Reply(query_params.Response(uri=''), headers={'x-a': 'b'})


@server.query(query_params, auth=auth)
def handler_6(params: query_params.ServerParams, ctx: Context[User]) -> Reply[query_params.Response]:
    return Reply(query_params.Response(uri=''), headers={'x-a': 'b'})


@server.query(query_raw)
def handler_7(params: query_raw.ServerParams, ctx: Context[None]) -> bytes:
    return b''


@server.query(query_raw, auth=auth)
def handler_8(params: query_raw.ServerParams, ctx: Context[User]) -> bytes:
    return b''


@server.query(query_raw)
def handler_9(params: query_raw.ServerParams, ctx: Context[None]) -> t.Iterator[bytes]:
    yield b''


@server.query(query_raw, auth=auth)
def handler_10(params: query_raw.ServerParams, ctx: Context[User]) -> t.Iterator[bytes]:
    yield b''


@server.query(query_raw)
def handler_11(params: query_raw.ServerParams, ctx: Context[None]) -> File:
    return File('blob')


@server.query(query_raw, auth=auth)
def handler_12(params: query_raw.ServerParams, ctx: Context[User]) -> File:
    return File('blob')


@server.query(query_raw)
def handler_13(params: query_raw.ServerParams, ctx: Context[None]) -> Redirect:
    return Redirect('https://example.com')


@server.query(query_raw, auth=auth)
def handler_14(params: query_raw.ServerParams, ctx: Context[User]) -> Redirect:
    return Redirect('https://example.com')


@server.query(query_raw)
def handler_15(params: query_raw.ServerParams, ctx: Context[None]) -> Reply[bytes]:
    return Reply(b'', encoding='image/png')


@server.query(query_raw, auth=auth)
def handler_16(params: query_raw.ServerParams, ctx: Context[User]) -> Reply[bytes]:
    return Reply(b'', encoding='image/png')


@server.procedure(procedure_empty)
def handler_17(ctx: Context[None]) -> None:
    return None


@server.procedure(procedure_empty, auth=auth)
def handler_18(ctx: Context[User]) -> None:
    return None


@server.procedure(procedure_params)
def handler_19(params: procedure_params.ServerParams, ctx: Context[None]) -> procedure_params.Response:
    return procedure_params.Response(uri='')


@server.procedure(procedure_params, auth=auth)
def handler_20(params: procedure_params.ServerParams, ctx: Context[User]) -> procedure_params.Response:
    return procedure_params.Response(uri='')


@server.procedure(procedure_data)
def handler_21(data: procedure_data.Data, ctx: Context[None]) -> procedure_data.Response:
    return procedure_data.Response(uri=data.text)


@server.procedure(procedure_data, auth=auth)
def handler_22(data: procedure_data.Data, ctx: Context[User]) -> procedure_data.Response:
    return procedure_data.Response(uri=data.text)


@server.procedure(procedure_both)
def handler_23(
    params: procedure_both.ServerParams, data: procedure_both.Data, ctx: Context[None]
) -> procedure_both.Response:
    return procedure_both.Response(uri=data.text)


@server.procedure(procedure_both, auth=auth)
def handler_24(
    params: procedure_both.ServerParams, data: procedure_both.Data, ctx: Context[User]
) -> procedure_both.Response:
    return procedure_both.Response(uri=data.text)


@server.procedure(procedure_raw)
def handler_25(data: bytes, ctx: Context[None]) -> procedure_raw.Response:
    return procedure_raw.Response(uri='')


@server.procedure(procedure_raw, auth=auth)
def handler_26(data: bytes, ctx: Context[User]) -> procedure_raw.Response:
    return procedure_raw.Response(uri='')


@server.procedure(procedure_raw, stream=True)
def handler_27(data: BodyStream, ctx: Context[None]) -> procedure_raw.Response:
    return procedure_raw.Response(uri=str(data.read()))


@server.procedure(procedure_raw, auth=auth, stream=True)
def handler_28(data: BodyStream, ctx: Context[User]) -> procedure_raw.Response:
    return procedure_raw.Response(uri=str(data.read()))


@server.procedure(procedure_raw_params)
def handler_29(
    params: procedure_raw_params.ServerParams, data: bytes, ctx: Context[None]
) -> procedure_raw_params.Response:
    return procedure_raw_params.Response(uri='')


@server.procedure(procedure_raw_params, auth=auth)
def handler_30(
    params: procedure_raw_params.ServerParams, data: bytes, ctx: Context[User]
) -> procedure_raw_params.Response:
    return procedure_raw_params.Response(uri='')


@server.procedure(procedure_raw_params, stream=True)
def handler_31(
    params: procedure_raw_params.ServerParams, data: BodyStream, ctx: Context[None]
) -> procedure_raw_params.Response:
    return procedure_raw_params.Response(uri=str(data.read()))


@server.procedure(procedure_raw_params, auth=auth, stream=True)
def handler_32(
    params: procedure_raw_params.ServerParams, data: BodyStream, ctx: Context[User]
) -> procedure_raw_params.Response:
    return procedure_raw_params.Response(uri=str(data.read()))


@server.subscription(subscription_plain)
def handler_33(ctx: Context[None]) -> t.Iterator[subscription_plain.Event]:
    yield subscription_plain.Event(seq=1)


@server.subscription(subscription_plain, auth=auth)
def handler_34(ctx: Context[User]) -> t.Iterator[subscription_plain.Event]:
    yield subscription_plain.Event(seq=1)


@server.subscription(subscription_params)
def handler_35(params: subscription_params.ServerParams, ctx: Context[None]) -> t.Iterator[subscription_params.Event]:
    yield subscription_params.Event(seq=params.limit)


@server.subscription(subscription_params, auth=auth)
def handler_36(params: subscription_params.ServerParams, ctx: Context[User]) -> t.Iterator[subscription_params.Event]:
    yield subscription_params.Event(seq=params.limit)


@server.query(query_plain, auth=auth.optional())
def handler_37(ctx: Context[t.Optional[User]]) -> query_plain.Response:
    return query_plain.Response(uri=ctx.auth.did if ctx.auth else '')


@server.query(query_plain, auth=any_of(auth, AdminAuth()))
def handler_38(ctx: Context[t.Union[User, Admin]]) -> query_plain.Response:
    return query_plain.Response(uri=ctx.auth.did if isinstance(ctx.auth, User) else ctx.auth.name)


router = XrpcRouter(prefix_auth=auth.require(lambda user: user.did.startswith('did:')))


@router.query(query_plain, limits=Limits(query_length=100))
def handler_of_router(ctx: Context[User]) -> query_plain.Response:
    return query_plain.Response(uri=ctx.auth.did)


@router.query(query_params, auth=NO_AUTH)
def public_handler(params: query_params.ServerParams, ctx: Context[None]) -> query_params.Response:
    return query_params.Response(uri='')


@router.middleware
def middleware(ctx: Context[object], call_next: CallNext) -> XrpcResponse:
    response = call_next(ctx)
    response.headers['x-method'] = ctx.method.nsid
    return response


@server.lifespan
def lifespan() -> t.Iterator[None]:
    yield


server.include(router)
