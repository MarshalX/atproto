#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################


import typing as t

import typing_extensions as te
from pydantic import Field

from atproto_client.models import strict_lexicon, string_formats

if t.TYPE_CHECKING:
    from atproto_client import models
    from atproto_client.models.blob_ref import BlobRef
from atproto_client.models import base


class Main(base.ModelBase):
    """Definition model for :obj:`app.bsky.embed.video`."""

    video: te.Annotated[
        'BlobRef', strict_lexicon.Blob(accept=('video/mp4',), max_size=300000000)
    ]  #: The mp4 video file. May be up to 300mb, formerly limited to 100mb.
    alt: t.Optional[str] = None  #: Alt text description of the video, for accessibility.
    aspect_ratio: t.Optional['models.AppBskyEmbedDefs.AspectRatio'] = None  #: Aspect ratio.
    captions: te.Annotated[t.Optional[t.List['models.AppBskyEmbedVideo.Caption']], Field(max_length=20)] = (
        None  #: Captions.
    )
    presentation: t.Optional[t.Union[t.Literal['default', 'gif'], str]] = (
        None  #: A hint to the client about how to present the video.
    )

    py_type: t.Literal['app.bsky.embed.video'] = Field(default='app.bsky.embed.video', alias='$type', frozen=True)


class Caption(base.ModelBase):
    """Definition model for :obj:`app.bsky.embed.video`."""

    file: te.Annotated['BlobRef', strict_lexicon.Blob(accept=('text/vtt',), max_size=20000)]  #: File.
    lang: string_formats.Language  #: Lang.

    py_type: t.Literal['app.bsky.embed.video#caption'] = Field(
        default='app.bsky.embed.video#caption', alias='$type', frozen=True
    )


class View(base.ModelBase):
    """Definition model for :obj:`app.bsky.embed.video`."""

    cid: string_formats.Cid  #: Cid.
    playlist: string_formats.Uri  #: Playlist.
    alt: t.Optional[str] = None  #: Alt.
    aspect_ratio: t.Optional['models.AppBskyEmbedDefs.AspectRatio'] = None  #: Aspect ratio.
    presentation: t.Optional[t.Union[t.Literal['default', 'gif'], str]] = (
        None  #: A hint to the client about how to present the video.
    )
    thumbnail: t.Optional[string_formats.Uri] = None  #: Thumbnail.

    py_type: t.Literal['app.bsky.embed.video#view'] = Field(
        default='app.bsky.embed.video#view', alias='$type', frozen=True
    )
