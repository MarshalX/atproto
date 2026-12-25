#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from atproto_lexicon import method
from pydantic import Field

from atproto_client.models import base, string_formats
from atproto_client.models.network.bsky.jetstream.subscribe_events import Account, Commit, Identity, Info, Sync

__all__ = ['ErrorName', 'Main', 'Message', 'ServerParams']


class ServerParams(base.ParamsModelBase):
    """Parameters model for :obj:`network.bsky.jetstream.subscribeEvents`."""

    collections: te.Annotated[t.Optional[t.List[str]], Field(max_length=100)] = (
        None  #: Collection NSIDs or '<prefix>.*' patterns; constrains which commit events are delivered. Non-commit kinds are unaffected — combine with kinds=commit for a commits-only collection stream. Rejected pre-upgrade with HTTP 400 (InvalidRequest) when kinds is set and excludes commit, since the filter could never apply. Omitted or empty: all collections.
    )
    cursor: t.Optional[int] = (
        None  #: Resume position, inclusive: the server replays events with seq >= cursor and the client dedups the overlap. Values >= 1e15 are interpreted as a unix-microseconds timestamp instead of a seq and translated to the first seq witnessed at or after that instant; a timestamp below the retention floor or the oldest archived event clamps up to it and an #info OutdatedCursor frame is sent. A seq beyond the next seq to be assigned starts at the live tip after an #info FutureCursor frame. Omitted: start at the live tip.
    )
    dids: te.Annotated[t.Optional[t.List[string_formats.Did]], Field(max_length=10000)] = (
        None  #: Repo DIDs to receive events for; applies to every event kind. Omitted or empty: all repos.
    )
    kinds: te.Annotated[t.Optional[t.List[t.Literal['commit', 'identity', 'account', 'sync']]], Field(max_length=4)] = (
        None  #: Event kinds to receive; values are the message $type fragment names. Omitted or empty: all kinds. A value outside the enum is rejected pre-upgrade with HTTP 400 (InvalidRequest) rather than silently never matching.
    )
    max_message_size_bytes: int = Field(
        default=0, ge=0, le=4294967295
    )  #: Skip events whose uncompressed frame (envelope included) exceeds this many bytes. 0 (default) means no limit.
    zstd_dictionary: te.Annotated[t.Optional[int], Field(ge=1)] = (
        None  #: Jetstream extension: opt into dict-zstd frame compression with the given zstd dictionary ID (obtained via network.bsky.jetstream.getZstdDictionary). Frames then arrive as binary websocket messages, each one zstd frame whose decompressed bytes are exactly the xrpc.v1.json text frame. An unknown or retired ID is rejected pre-upgrade with HTTP 400 carrying the current ID.
    )


ErrorName: te.TypeAlias = t.Literal['ConsumerTooSlow', 'CursorTooOld', 'UnknownZstdDictionary']


Message: te.TypeAlias = t.Union[Commit, Identity, Account, Sync, Info]


Main: te.Final['method.Subscription[ServerParams, Message]'] = method.Subscription(
    nsid='network.bsky.jetstream.subscribeEvents',
    params=ServerParams,
    message_refs={'#commit': Commit, '#identity': Identity, '#account': Account, '#sync': Sync, '#info': Info},
    errors=('ConsumerTooSlow', 'CursorTooOld', 'UnknownZstdDictionary'),
    subprotocol='xrpc.v1.json',
)
