"""Feed generators."""

import typing as t

import typing_extensions as te
from atproto_client import models
from atproto_core._effects import run_flow_async
from atproto_core.exceptions import InvalidAtUriError
from atproto_core.uri import AtUri
from atproto_core.uri.space import is_did, is_record_key

from atproto_server._calls import call_application, is_async_callable
from atproto_server.async_server import AsyncXrpcRouter
from atproto_server.async_server import OneInputHandler as AsyncFeedHandler
from atproto_server.auth.base import NO_AUTH, AnyAuth, Auth
from atproto_server.auth.service import AsyncServiceAuth, ServiceAuth
from atproto_server.context import Context
from atproto_server.exceptions import InvalidRequestError
from atproto_server.routing import check_handler_arguments
from atproto_server.server import HandlerResult, XrpcRouter
from atproto_server.server import OneInputHandler as FeedHandler
from atproto_server.well_known import DidService, _get_did_routes

if t.TYPE_CHECKING:
    from atproto_identity.did.resolvers.base_resolver import AsyncBaseResolver, BaseResolver

AuthT = te.TypeVar('AuthT', default=None)
HandlerT = t.TypeVar('HandlerT', bound=t.Callable[..., t.Any])

_Params: te.TypeAlias = models.AppBskyFeedGetFeedSkeleton.ServerParams
_Skeleton: te.TypeAlias = models.AppBskyFeedGetFeedSkeleton.Response
_Description: te.TypeAlias = models.AppBskyFeedDescribeFeedGenerator.Response

_SERVICE: t.Final = DidService('#bsky_fg', 'BskyFeedGenerator')


class _Feeds(t.Generic[HandlerT]):
    """Handlers of feeds by URI."""

    def __init__(self, service_did: str, privacy_policy: t.Optional[str], terms_of_service: t.Optional[str]) -> None:
        if not is_did(service_did):
            raise ValueError(f'{service_did!r} is not a DID')

        self._service_did = service_did
        self._links: t.Optional[models.AppBskyFeedDescribeFeedGenerator.Links] = None
        if privacy_policy or terms_of_service:
            self._links = models.AppBskyFeedDescribeFeedGenerator.Links(
                privacy_policy=privacy_policy, terms_of_service=terms_of_service
            )
        self._handlers: t.Dict[str, HandlerT] = {}

    def add(self, uri: str, handler: HandlerT) -> None:
        check_handler_arguments(models.AppBskyFeedGetFeedSkeleton.Main, handler)
        if uri in self._handlers:
            raise ValueError(f'Feed {uri} is already registered')

        self._handlers[uri] = handler

    def find(self, uri: str) -> HandlerT:
        handler = self._handlers.get(uri)
        if handler is None:
            raise InvalidRequestError('Unknown feed', error='UnknownFeed')

        return handler

    def describe(self, ctx: Context[None]) -> _Description:
        feeds = [models.AppBskyFeedDescribeFeedGenerator.Feed(uri=uri) for uri in self._handlers]
        return models.AppBskyFeedDescribeFeedGenerator.Response(did=self._service_did, feeds=feeds, links=self._links)


def _check_feed_uri(uri: str) -> None:
    try:
        parsed = AtUri.from_str(uri)
    except InvalidAtUriError as e:
        raise ValueError(f'{uri!r} is not an AT URI') from e

    if not is_did(parsed.host):
        raise ValueError(f'Feed {uri} must be registered with the DID of its owner, as requests carry no handle')
    if not is_record_key(parsed.rkey) or uri != f'at://{parsed.host}/{models.ids.AppBskyFeedGenerator}/{parsed.rkey}':
        raise ValueError(f'Feed {uri} must look like at://<did>/{models.ids.AppBskyFeedGenerator}/<name>')


def _get_audiences(service_did: str) -> t.List[str]:
    return [service_did, f'{service_did}{_SERVICE.id}']


class FeedAuth(ServiceAuth):
    """Accepts the tokens that viewers of a feed send.

    Args:
        service_did: DID of the feed generator.
        resolver: DID resolver, such as :attr:`atproto.IdResolver.did`. By default, documents are cached in memory.
    """

    def __init__(self, service_did: str, *, resolver: t.Optional['BaseResolver'] = None) -> None:
        super().__init__(_get_audiences(service_did), resolver=resolver)


class AsyncFeedAuth(AsyncServiceAuth):
    """Accepts the tokens that viewers of a feed send.

    Args:
        service_did: DID of the feed generator.
        resolver: DID resolver, such as :attr:`atproto.AsyncIdResolver.did`. By default, documents are cached in memory.
    """

    def __init__(self, service_did: str, *, resolver: t.Optional['AsyncBaseResolver'] = None) -> None:
        super().__init__(_get_audiences(service_did), resolver=resolver)


class FeedGenerator(XrpcRouter[AuthT]):
    """Router that serves feeds. Include it in :class:`XrpcServer`.

    It answers ``getFeedSkeleton``, ``describeFeedGenerator`` and, for a ``did:web``, ``/.well-known/did.json``.
    Other methods, such as ``sendInteractions``, are registered as in any router.

    Args:
        service_did: DID of the feed generator, the same as in the records of its feeds.
        auth: Authentication of viewers, such as ``FeedAuth(service_did).optional()``. By default, tokens are ignored.
        privacy_policy: URL of the privacy policy.
        terms_of_service: URL of the terms of service.
        did_document: Whether to serve the DID document. Turn it off to serve a :class:`DidWebDocument` of your own.

    Raises:
        :class:`ValueError`: The DID is malformed.
    """

    def __init__(
        self,
        *,
        service_did: str,
        auth: t.Optional[Auth[AuthT]] = None,
        privacy_policy: t.Optional[str] = None,
        terms_of_service: t.Optional[str] = None,
        did_document: bool = True,
    ) -> None:
        super().__init__(prefix_auth=auth)
        self._feeds: _Feeds[FeedHandler[_Params, AuthT, _Skeleton]] = _Feeds(
            service_did, privacy_policy, terms_of_service
        )
        self.add(models.AppBskyFeedGetFeedSkeleton, self._get_skeleton)
        self.add(models.AppBskyFeedDescribeFeedGenerator, self._feeds.describe, auth=NO_AUTH)
        if did_document:
            self.http_routes.update(_get_did_routes(service_did, _SERVICE))

    def feed(
        self, uri: str
    ) -> t.Callable[[FeedHandler[_Params, AuthT, _Skeleton]], FeedHandler[_Params, AuthT, _Skeleton]]:
        """Register the handler of a feed. It takes the parameters and the context.

        Args:
            uri: URI of the feed record with the DID of its owner.

        Raises:
            :class:`ValueError`: The URI is malformed or already registered.
        """
        _check_feed_uri(uri)

        def decorator(handler: FeedHandler[_Params, AuthT, _Skeleton]) -> FeedHandler[_Params, AuthT, _Skeleton]:
            self._check_not_included()
            if is_async_callable(handler):
                raise TypeError(f'Handler of {uri} is asynchronous, which needs AsyncFeedGenerator')

            self._feeds.add(uri, handler)
            return handler

        return decorator

    def _get_skeleton(self, params: _Params, ctx: Context[AuthT]) -> HandlerResult[_Skeleton]:
        return self._feeds.find(params.feed)(params, ctx)


class AsyncFeedGenerator(AsyncXrpcRouter[AuthT]):
    """Router that serves feeds. Include it in :class:`AsyncXrpcServer`.

    It answers ``getFeedSkeleton``, ``describeFeedGenerator`` and, for a ``did:web``, ``/.well-known/did.json``.
    Other methods, such as ``sendInteractions``, are registered as in any router.

    Args:
        service_did: DID of the feed generator, the same as in the records of its feeds.
        auth: Authentication of viewers, such as ``AsyncFeedAuth(service_did).optional()``.
            By default, tokens are ignored.
        privacy_policy: URL of the privacy policy.
        terms_of_service: URL of the terms of service.
        did_document: Whether to serve the DID document. Turn it off to serve a :class:`DidWebDocument` of your own.

    Raises:
        :class:`ValueError`: The DID is malformed.
    """

    def __init__(
        self,
        *,
        service_did: str,
        auth: t.Optional[AnyAuth[AuthT]] = None,
        privacy_policy: t.Optional[str] = None,
        terms_of_service: t.Optional[str] = None,
        did_document: bool = True,
    ) -> None:
        super().__init__(prefix_auth=auth)
        self._feeds: _Feeds[AsyncFeedHandler[_Params, AuthT, _Skeleton]] = _Feeds(
            service_did, privacy_policy, terms_of_service
        )
        self.add(models.AppBskyFeedGetFeedSkeleton, self._get_skeleton)
        self.add(models.AppBskyFeedDescribeFeedGenerator, self._feeds.describe, auth=NO_AUTH)
        if did_document:
            self.http_routes.update(_get_did_routes(service_did, _SERVICE))

    def feed(
        self, uri: str
    ) -> t.Callable[[AsyncFeedHandler[_Params, AuthT, _Skeleton]], AsyncFeedHandler[_Params, AuthT, _Skeleton]]:
        """Register the handler of a feed. It takes the parameters and the context.

        Args:
            uri: URI of the feed record with the DID of its owner.

        Raises:
            :class:`ValueError`: The URI is malformed or already registered.
        """
        _check_feed_uri(uri)

        def decorator(
            handler: AsyncFeedHandler[_Params, AuthT, _Skeleton],
        ) -> AsyncFeedHandler[_Params, AuthT, _Skeleton]:
            self._check_not_included()
            self._feeds.add(uri, handler)
            return handler

        return decorator

    async def _get_skeleton(self, params: _Params, ctx: Context[AuthT]) -> HandlerResult[_Skeleton]:
        handler = self._feeds.find(params.feed)
        skeleton: HandlerResult[_Skeleton] = await run_flow_async(call_application(handler, params, ctx))
        return skeleton
