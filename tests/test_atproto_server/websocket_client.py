import functools
import typing as t

from atproto_subscription.websocket import _SyncClientConnection
from websockets.sync.client import connect as _connect

#: The connection of the SDK, because the one of websockets may close its socket twice without the GIL.
connect: t.Final = functools.partial(_connect, create_connection=_SyncClientConnection)
