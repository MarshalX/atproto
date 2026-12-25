"""DNS, PLC directory and PDSs that publish lexicons."""

import time
import typing as t

import dns.asyncresolver
import dns.exception
import dns.resolver
import httpx
import pytest
from atproto_crypto.did import private_key_to_did_key
from atproto_repo import CreateRecord, DeleteRecord, RepoWriter, UpdateRecord
from cryptography.hazmat.primitives.asymmetric import ec
from dns.rdataclass import IN
from dns.rdatatype import TXT as TXT_TYPE
from dns.rdtypes.ANY.TXT import TXT

COLLECTION = 'com.atproto.lexicon.schema'
DID = 'did:plc:kvwvcn5iqfooopmyzvb4qzba'
PDS = 'https://pds.example.com'

Json = t.Dict[str, t.Any]

_Client = httpx.Client
_AsyncClient = httpx.AsyncClient


def new_key(seed: int) -> ec.EllipticCurvePrivateKey:
    return ec.derive_private_key(seed, ec.SECP256K1())


def record_lexicon(nsid: str, properties: t.Optional[Json] = None, **extra: t.Any) -> Json:
    record = {'type': 'object', 'properties': properties or {}, **extra}
    return _lexicon(nsid, {'main': {'type': 'record', 'key': 'any', 'record': record}})


def object_lexicon(nsid: str, properties: t.Optional[Json] = None) -> Json:
    return _lexicon(nsid, {'main': {'type': 'object', 'properties': properties or {}}})


def _lexicon(nsid: str, defs: Json) -> Json:
    return {'$type': COLLECTION, 'lexicon': 1, 'id': nsid, 'defs': defs}


class FakeNetwork:
    """One account publishes every lexicon. All of its parts can be changed by a test."""

    def __init__(self) -> None:
        self.key = new_key(1)
        self.repo = RepoWriter(DID, self.key)
        self.repo.apply([])

        self.pds = PDS
        self.txt: t.Dict[str, t.List[t.List[bytes]]] = {}
        self.records: t.Set[str] = set()
        self.failure: t.Union[Exception, httpx.Response, None] = None
        self.failures_left = 0
        self.car: t.Optional[bytes] = None
        self.pages: t.Dict[str, httpx.Response] = {}

        self.dns_names: t.List[str] = []
        self.dns_lifetimes: t.List[t.Optional[float]] = []
        self.before_fetch: t.Callable[[str], None] = lambda _: None
        self.fetched: t.List[str] = []
        self.urls: t.List[str] = []
        self.clock_offset = 0.0
        self.elapsed = 0.0

    def publish(self, *documents: Json) -> None:
        for document in documents:
            nsid = document['id']
            authority = '.'.join(reversed(nsid.split('.')[:-1]))
            self.txt[f'_lexicon.{authority}'] = [[f'did={DID}'.encode()]]
            self.put(nsid, document)

    def put(self, rkey: str, document: Json) -> None:
        write = UpdateRecord if rkey in self.records else CreateRecord
        self.repo.apply([write(COLLECTION, rkey, document)])
        self.records.add(rkey)

    def remove(self, nsid: str) -> None:
        self.repo.apply([DeleteRecord(COLLECTION, nsid)])
        self.records.discard(nsid)

    def fail(self, failure: t.Union[Exception, httpx.Response], times: int = 1_000) -> None:
        self.failure = failure
        self.failures_left = times

    def resolve_txt(self, name: str, rdtype: str, lifetime: t.Optional[float] = None) -> t.List[TXT]:
        assert rdtype == 'TXT'
        assert lifetime is not None or not name.startswith('_lexicon.')
        if lifetime == 0:
            raise dns.exception.Timeout

        self.dns_names.append(name)
        self.dns_lifetimes.append(lifetime)
        if name not in self.txt:
            raise dns.resolver.NXDOMAIN

        return [TXT(IN, TXT_TYPE, strings) for strings in self.txt[name]]

    async def resolve_txt_async(self, name: str, rdtype: str, lifetime: t.Optional[float] = None) -> t.List[TXT]:
        return self.resolve_txt(name, rdtype, lifetime)

    def handle(self, request: httpx.Request) -> httpx.Response:
        self.urls.append(str(request.url))
        if request.url.host == 'plc.directory':
            return httpx.Response(200, json=self._get_did_doc())
        if str(request.url) in self.pages:
            return self.pages[str(request.url)]

        assert str(request.url).startswith(f'{self.pds}/xrpc/com.atproto.sync.getRecord?')
        params = request.url.params
        assert (params['did'], params['collection']) == (DID, COLLECTION)

        self.fetched.append(params['rkey'])
        self.before_fetch(params['rkey'])
        if self.failure is not None and self.failures_left > 0:
            self.failures_left -= 1
            if isinstance(self.failure, Exception):
                raise self.failure
            return httpx.Response(self.failure.status_code, headers=self.failure.headers)

        car = self.repo.prove_record(COLLECTION, params['rkey']) if self.car is None else self.car
        return httpx.Response(200, content=car)

    def _get_did_doc(self) -> Json:
        multikey = private_key_to_did_key(self.key)[len('did:key:') :]
        method = {'id': f'{DID}#atproto', 'type': 'Multikey', 'controller': DID, 'publicKeyMultibase': multikey}
        service = {'id': '#atproto_pds', 'type': 'AtprotoPersonalDataServer', 'serviceEndpoint': self.pds}
        return {'id': DID, 'verificationMethod': [method], 'service': [service]}


def install(network: FakeNetwork, monkeypatch: pytest.MonkeyPatch) -> None:
    transport = httpx.MockTransport(network.handle)

    def make_client(**kwargs: t.Any) -> httpx.Client:
        kwargs['transport'] = transport
        return _Client(**kwargs)

    def make_async_client(**kwargs: t.Any) -> httpx.AsyncClient:
        kwargs['transport'] = transport
        return _AsyncClient(**kwargs)

    real_time, real_monotonic = time.time, time.monotonic
    monkeypatch.setattr(httpx, 'Client', make_client)
    monkeypatch.setattr(httpx, 'AsyncClient', make_async_client)
    monkeypatch.setattr(dns.resolver, 'resolve', network.resolve_txt)
    monkeypatch.setattr(dns.asyncresolver, 'resolve', network.resolve_txt_async)
    monkeypatch.setattr('atproto_lexicon.catalog.time.time', lambda: real_time() + network.clock_offset)
    monkeypatch.setattr('atproto_lexicon.catalog.time.monotonic', lambda: real_monotonic() + network.elapsed)
    monkeypatch.setattr('atproto_lexicon._resolution._RETRY_DELAY', 0)
