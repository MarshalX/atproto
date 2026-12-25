"""Address of the client behind reverse proxies."""

import ipaddress
import re
import typing as t

import typing_extensions as te

from atproto_server.http import Headers

Address = t.Union[ipaddress.IPv4Address, ipaddress.IPv6Address]
ForwardedHeader: te.TypeAlias = te.Literal['x-forwarded-for', 'forwarded']

_UNIX_SOCKET: t.Final = 'unix'
_IPV6_GROUP_PREFIX: t.Final = 64

_WITH_PORT_REGEX: t.Final = re.compile(r'\[([^\]]+)\](?::\d+)?|([\d.]+):\d+')
_PAIR: t.Final = r'([\w!#$%&\'*+.^`|~-]+)=([\w!#$%&\'*+.^`|~:\[\]-]+|"(?:[^"\\]|\\.)*")'
_FORWARDED_PAIR_REGEX: t.Final = re.compile(_PAIR, re.ASCII)
_FORWARDED_ELEMENT_REGEX: t.Final = re.compile(rf'\s*({_PAIR}(?:\s*;\s*{_PAIR})*)\s*(?:,|$)', re.ASCII)


class TrustedProxies:
    """Reverse proxies whose header names the client.

    The header is read from the right: the client is the first address that is not one of the proxies. Everything to
    the left of it was sent by the client itself.

    Args:
        networks: Addresses and networks of the proxies, such as ``10.0.0.0/8``. ``unix`` stands for connections over
            a Unix socket, which have no address.
        header: Header that the proxies write. Name the right one: proxies pass the other one on as clients send it.

    Raises:
        :class:`ValueError`: A network is malformed.
    """

    def __init__(self, networks: t.Collection[str], *, header: ForwardedHeader = 'x-forwarded-for') -> None:
        if isinstance(networks, str):
            raise TypeError('Networks of proxies must be a collection of strings')
        if header not in ('x-forwarded-for', 'forwarded'):
            raise ValueError(f'Unknown header {header!r}')

        self._header = header
        self._is_unix_trusted = _UNIX_SOCKET in networks
        self._networks = [ipaddress.ip_network(network) for network in networks if network != _UNIX_SOCKET]

    def find_client(self, peer: t.Optional[str], headers: Headers) -> t.Optional[str]:
        """Get the address of the client.

        Args:
            peer: Address at the other end of the connection.
            headers: Headers of the request.
        """
        if not self._is_trusted_peer(peer):
            return peer

        client = peer
        for hop in reversed(self._get_hops(headers)):
            address = _parse_address(hop)
            if address is None:
                break

            client = str(address)
            if not self._is_trusted(address):
                break

        return client

    def _is_trusted_peer(self, peer: t.Optional[str]) -> bool:
        if not peer:
            return self._is_unix_trusted

        address = _parse_address(peer)
        return address is not None and self._is_trusted(address)

    def _is_trusted(self, address: Address) -> bool:
        return any(address in network for network in self._networks)

    def _get_hops(self, headers: Headers) -> t.List[str]:
        value = headers.get(self._header, '')
        return _split_forwarded(value) if self._header == 'forwarded' else value.split(',')


def get_address_group(client: t.Optional[str]) -> str:
    """Get what stands for one client in a limit: an IPv4 address or a /64 network, as one host has all of it."""
    address = _parse_address(client or '')
    if isinstance(address, ipaddress.IPv6Address):
        return str(ipaddress.ip_network((int(address), _IPV6_GROUP_PREFIX), strict=False))

    return client or 'unknown' if address is None else str(address)


def _parse_address(text: str) -> t.Optional[Address]:
    text = text.strip()
    with_port = _WITH_PORT_REGEX.fullmatch(text)
    if with_port is not None:
        text = with_port[1] or with_port[2]

    try:
        address = ipaddress.ip_address(text)
    except ValueError:
        return None

    return getattr(address, 'ipv4_mapped', None) or address


def _split_forwarded(value: str) -> t.List[str]:
    """Get the ``for`` of every element. A header that is malformed anywhere has none that can be trusted."""
    hops: t.List[str] = []
    position = 0
    while position < len(value):
        element = _FORWARDED_ELEMENT_REGEX.match(value, position)
        if element is None:
            return []

        pairs = {name.lower(): text for name, text in _FORWARDED_PAIR_REGEX.findall(element[1])}
        hops.append(pairs.get('for', '').strip('"'))
        position = element.end()

    return hops
