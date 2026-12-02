import re
import typing as t
import urllib.parse as urlparse
from urllib.parse import urlencode

import typing_extensions as te

from atproto_core.exceptions import InvalidAtUriError
from atproto_core.uri.space import SPACE_URI_PREFIX, _is_nsid, _parse_space_uri, is_did, is_record_key

# ref: https://github.com/bluesky-social/atproto/blob/675396f349891c9a153a0046d35c86ec7032bc82/packages/syntax/src/aturi.ts
_ATP_URI_REGEX = r'^(at:\/\/)?((?:did:[a-z0-9._:%-]+)|(?:[a-z0-9][a-z0-9.:-]*))(\/[^?#\s]*)?(\?[^#\s]+)?(#[^\s]+)?$'
_ATP_RELATIVE_URI_REGEX = r'^(\/[^?#\s]*)?\?([^#\s]+)?(#[^\s]+)?$'  # modified to not include "?" in a group


class AtUri:
    """ATP URI Scheme.

    Examples:
        Repository: at://alice.host.com

        Repository: at://did:plc:bv6ggog3tya2z3vxsub7hnal

        Collection: at://alice.host.com/io.example.song

        Record: at://alice.host.com/io.example.song/3yI5-c1z-cc2p-1a

        Record Field: at://alice.host.com/io.example.song/3yI5-c1z-cc2p-1a#/title

        Space: at:space/did:web:band.com/io.example.band/tour

        Space Record: at:space/did:web:band.com/io.example.band/tour/did:web:bob.com/io.example.song/3yI5-c1z-cc2p-1a
    """

    def __init__(
        self,
        host: str,
        pathname: str = '',
        hash_: str = '',
        search_params: t.Optional[t.List[t.Tuple[str, t.Any]]] = None,
        is_space: bool = False,
    ) -> None:
        if search_params is None:
            search_params = []

        if hash_ and not pathname:
            raise InvalidAtUriError('`hash_` cannot be set without `pathname`')
        if search_params and not pathname:
            raise InvalidAtUriError('`search_params` cannot be set without `pathname`')

        self.host = host
        self.pathname = pathname
        self.hash = hash_
        self.search_params = search_params
        self._is_space = is_space

        if is_space:
            _parse_space_uri(str(self), allow_fragment=True)

    @property
    def protocol(self) -> str:
        """Get protocol."""
        return SPACE_URI_PREFIX if self._is_space else 'at://'

    @property
    def origin(self) -> str:
        """Get origin."""
        return f'{self.protocol}{self.host}'

    @property
    def hostname(self) -> str:
        """Get hostname."""
        return self.host

    @property
    def is_space(self) -> bool:
        """Tell whether the URI addresses a space or a record in a space."""
        return self._is_space

    @property
    def space_did(self) -> str:
        """Get DID of the space."""
        if self.is_space and is_did(self.host):
            return self.host

        return ''

    @property
    def space_type(self) -> str:
        """Get space type."""
        return self._get_space_part(0, _is_nsid)

    @property
    def skey(self) -> str:
        """Get space key (skey)."""
        return self._get_space_part(1, is_record_key)

    @property
    def author_did(self) -> str:
        """Get DID of the account that the record belongs to."""
        if self.is_space:
            return self._get_space_part(2, is_did)

        if is_did(self.host):
            return self.host

        return ''

    @property
    def collection(self) -> str:
        """Get collection name."""
        if self.is_space:
            return self._get_space_part(3, _is_nsid)

        for part in self.pathname.split('/'):
            if part:
                return part

        return ''

    @property
    def rkey(self) -> str:
        """Get record key (rkey)."""
        if self.is_space:
            return self._get_space_part(4, is_record_key)

        parts = [p for p in self.pathname.split('/') if p]
        if len(parts) > 1:
            return parts[1]

        return ''

    @property
    def href(self) -> str:
        """Get string representation of the URI."""
        return str(self)

    @property
    @te.deprecated('`AtUri.http` is a misnomer of `AtUri.href`. It never returns an HTTP URI. Use `AtUri.href`.')
    def http(self) -> str:
        """Get string representation of the URI.

        .. deprecated::
            Use :obj:`AtUri.href` instead.
        """
        return self.href

    @property
    def search(self) -> str:
        """Get search params."""
        return urlencode(self.search_params)

    @classmethod
    def make(cls, handle_or_did: str, collection: t.Optional[str] = None, rkey: t.Optional[str] = None) -> 'AtUri':
        """Create `AtUri` instance from handle or DID."""
        uri = handle_or_did

        if collection:
            uri = f'{handle_or_did}/{collection}'
        if rkey:
            uri = f'{uri}/{rkey}'

        return cls.from_str(uri)

    @classmethod
    def from_str(cls, uri: str) -> 'AtUri':
        """Create `AtUri` instance from URI."""
        if uri.startswith(SPACE_URI_PREFIX):
            return cls._from_space_str(uri)

        groups = re.findall(_ATP_URI_REGEX, uri, re.IGNORECASE)
        if not groups:
            raise InvalidAtUriError

        group = groups[0]
        # a malformed scheme also matches as a host
        if group[1].lower().startswith('at:'):
            raise InvalidAtUriError

        search_params = urlparse.parse_qsl(group[3] or '')
        return cls(host=group[1] or '', pathname=group[2] or '', hash_=group[4] or '', search_params=search_params)

    @classmethod
    def _from_space_str(cls, uri: str) -> 'AtUri':
        fragment = _parse_space_uri(uri, allow_fragment=True)['fragment']
        host, _, path = uri[len(SPACE_URI_PREFIX) : len(uri) - len(fragment)].partition('/')

        return cls(host=host, pathname=f'/{path}', hash_=fragment, is_space=True)

    @classmethod
    def from_relative_str(cls, base: str, uri: str) -> 'AtUri':
        """Create `AtUri` instance from relative URI."""
        groups = re.findall(_ATP_RELATIVE_URI_REGEX, uri, re.IGNORECASE)
        if not groups:
            raise InvalidAtUriError

        group = groups[0]
        search_params = urlparse.parse_qsl(group[1] or '')
        return cls(host=base, pathname=group[0] or '', hash_=group[2] or '', search_params=search_params)

    @property
    def _path_parts(self) -> t.List[str]:
        return [p for p in self.pathname.split('/') if p]

    def _get_space_part(self, index: int, is_valid: t.Callable[[str], bool]) -> str:
        parts = self._path_parts
        if self._is_space and index < len(parts) and is_valid(parts[index]):
            return parts[index]

        return ''

    def __str__(self) -> str:
        path = self.pathname or '/'
        if not path.startswith('/'):
            path = f'/{path}'

        query = urlencode(self.search_params)
        if query:
            query = f'?{query}'

        hash_ = self.hash
        if hash_ and not hash_.startswith('#'):
            hash_ = f'#{hash_}'

        return f'{self.origin}{path}{query}{hash_}'

    def __hash__(self) -> int:
        return hash(str(self))

    def __eq__(self, other: object) -> bool:
        if isinstance(other, AtUri):
            return hash(self) == hash(other)

        return False
