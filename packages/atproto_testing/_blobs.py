"""Blobs of the in-memory PDS."""

import hashlib
import typing as t
from dataclasses import dataclass

from atproto_client.models.blob_ref import BlobRef
from atproto_core.cid import CID

_CID_PREFIX: t.Final = b'\x01\x55\x12\x20'
_SIGNATURES: t.Final = (
    (0, b'\x89PNG\r\n\x1a\n', 'image/png'),
    (0, b'\xff\xd8\xff', 'image/jpeg'),
    (0, b'GIF', 'image/gif'),
    (0, b'%PDF', 'application/pdf'),
    (8, b'WEBP', 'image/webp'),
    (4, b'ftypqt', 'video/quicktime'),
    (4, b'ftyphei', 'image/heic'),
    (4, b'ftypavif', 'image/avif'),
    (4, b'ftypM4A', 'audio/x-m4a'),
    (4, b'ftyp', 'video/mp4'),
)


@dataclass(frozen=True)
class Blob:
    """Uploaded file."""

    data: bytes
    mime_type: str
    cid: CID

    @classmethod
    def from_upload(cls, data: bytes, content_type: str) -> 'Blob':
        """Create a blob. Its type comes from the data if that is known, and from the request otherwise."""
        mime_type = _detect_type(data) or content_type.partition(';')[0].strip()
        return cls(data, mime_type, CID(_CID_PREFIX + hashlib.sha256(data).digest()))

    @property
    def ref(self) -> BlobRef:
        """Reference for records."""
        return BlobRef(mime_type=self.mime_type, size=len(self.data), ref=self.cid).to_json_representation()


def _detect_type(data: bytes) -> t.Optional[str]:
    for offset, signature, mime_type in _SIGNATURES:
        if data.startswith(signature, offset):
            return mime_type

    return None
