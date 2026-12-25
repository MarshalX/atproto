#######################################################################
# THIS IS THE AUTO-GENERATED CODE. DON'T EDIT IT BY HANDS!
# Copyright (C) 2023-2026 Ilya (Marshal) <https://github.com/MarshalX>.
# This file is part of Python atproto SDK. Licenced under MIT.
#######################################################################

import asyncio
import typing as t
import warnings

import typing_extensions as te
from atproto_core.exceptions import AtProtocolError
from atproto_core.uri import AtUri

from atproto_client import models
from atproto_client.client.async_raw import AsyncClientRaw
from atproto_client.client.base import is_method_not_served
from atproto_client.client.methods_mixin import SessionMethodsMixin, TimeMethodsMixin
from atproto_client.client.methods_mixin.headers import HeadersConfigurationMethodsMixin
from atproto_client.client.methods_mixin.session import AsyncSessionDispatchMixin
from atproto_client.client.session import Session, SessionEvent, SessionResponse
from atproto_client.exceptions import BadRequestError, LoginRequiredError
from atproto_client.models.languages import DEFAULT_LANGUAGE_CODE1
from atproto_client.utils import TextBuilder, facet_detection

if t.TYPE_CHECKING:
    from atproto_client._response_limit import MaxResponseSize
    from atproto_client.client.auth import AuthSession
    from atproto_client.client.base import InvokeType
    from atproto_client.request import Response


class AsyncClient(
    AsyncSessionDispatchMixin, SessionMethodsMixin, TimeMethodsMixin, HeadersConfigurationMethodsMixin, AsyncClientRaw
):
    """High-level client for XRPC of ATProto."""

    def __init__(self, base_url: t.Optional[str] = None, *args: t.Any, **kwargs: t.Any) -> None:
        super().__init__(base_url, *args, **kwargs)

        #: Profile of the logged-in account, when it was fetched at login.
        self.me: t.Optional[models.AppBskyActorDefs.ProfileViewDetailed] = None

    @te.override
    async def _invoke(self, invoke_type: 'InvokeType', **kwargs: t.Any) -> 'Response':
        ignore_session_check = kwargs.pop('ignore_session_check', False)
        if ignore_session_check:
            return await super()._invoke(invoke_type, **kwargs)

        async with self._refresh_lock:
            if self._session and self._session.access_jwt and self._should_refresh_session():
                await self._refresh_and_set_session()

        return await super()._invoke(invoke_type, **kwargs)

    async def _set_session(self, event: SessionEvent, session: SessionResponse) -> None:
        self._set_session_common(session, self._base_url)
        await self._call_on_session_change_callbacks(event)

    async def _get_and_set_session(
        self, login: str, password: str, auth_factor_token: t.Optional[str] = None
    ) -> 'models.ComAtprotoServerCreateSession.Response':
        session = await self.com.atproto.server.create_session(
            models.ComAtprotoServerCreateSession.Data(
                identifier=login, password=password, auth_factor_token=auth_factor_token
            ),
            ignore_session_check=True,
        )
        await self._set_session(SessionEvent.CREATE, session)
        return session

    async def _refresh_and_set_session(self) -> 'models.ComAtprotoServerRefreshSession.Response':
        if not self._session or not self._session.refresh_jwt:
            raise LoginRequiredError

        refresh_session = await self.com.atproto.server.refresh_session(
            headers=self._get_refresh_auth_headers(), ignore_session_check=True
        )
        await self._set_session(SessionEvent.REFRESH, refresh_session)

        return refresh_session

    async def _import_session_string(self, session_string: str) -> Session:
        import_session = Session.decode(session_string)
        await self._set_session(SessionEvent.IMPORT, import_session)

        return import_session

    async def login(
        self,
        login: t.Optional[str] = None,
        password: t.Optional[str] = None,
        session_string: t.Optional[str] = None,
        auth_factor_token: t.Optional[str] = None,
        fetch_bsky_profile: bool = True,
    ) -> t.Optional['models.AppBskyActorDefs.ProfileViewDetailed']:
        """Authorize a client and get profile info.

        Args:
            login: Handle/username of the account.
            password: Main or app-specific password of the account.
            session_string: Session string (use
                :py:meth:`~atproto_client.client.methods_mixin.session.SessionMethodsMixin.export_session_string`
                to get it).
            auth_factor_token: Auth factor token (for Email 2FA).
            fetch_bsky_profile: Look up the Bluesky profile of the account after authorizing.

        Note:
            Either `session_string` or `login` and `password` should be provided.

        Note:
            Authorization itself uses only ``com.atproto.server``. The profile lookup is
            ``app.bsky.actor.getProfile``, which not every PDS serves. A PDS that does not serve it
            does not fail the login: :py:attr:`~atproto_client.client.client.Client.me` is
            :obj:`None` and a warning is emitted. Any other failure of the lookup, such as an
            expired session, propagates. Pass ``fetch_bsky_profile=False`` on a PDS without
            ``app.bsky`` to skip the request and the warning.

        Returns:
            :obj:`models.AppBskyActorDefs.ProfileViewDetailed`: Profile information,
            or :obj:`None` when it was not fetched.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        if session_string:
            session = await self._import_session_string(session_string)
        elif login and password:
            session = await self._get_and_set_session(login, password, auth_factor_token)
        else:
            raise ValueError('Either session_string or login and password should be provided.')

        self.me = None
        if fetch_bsky_profile:
            self.me = await self._fetch_bsky_profile(session.handle)

        return self.me

    async def login_oauth(
        self,
        session: 'AuthSession',
        fetch_bsky_profile: bool = False,
        max_response_size: 'MaxResponseSize' = 'auto',
    ) -> t.Optional['models.AppBskyActorDefs.ProfileViewDetailed']:
        """Authorize a client with an OAuth session.

        Every request is then sent to the PDS of the account and signed by the session,
        which also keeps its tokens fresh. A previous session of the client is replaced.

        Args:
            session: OAuth session from :py:mod:`atproto_oauth`.
            fetch_bsky_profile: Look up the Bluesky profile of the account.
                The granted scope must allow ``app.bsky.actor.getProfile``.
            max_response_size: Number of bytes that any response may have after decompression.
                ``'auto'`` allows 16 MiB to methods that answer with JSON or with nothing, and does not limit
                methods that answer with a file, queries invoked without ``output_encoding``
                and requests sent through ``request``. :obj:`None` removes the limit.

        Note:
            Session change callbacks are not called and the session can not be exported as a string.
            An OAuth session is persisted by the session store of the OAuth client.

        Returns:
            :obj:`models.AppBskyActorDefs.ProfileViewDetailed`: Profile information,
            or :obj:`None` when it was not fetched.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        self._session_dispatcher.set_auth_session(session, max_response_size)

        self.me = None
        if fetch_bsky_profile:
            self.me = await self._fetch_bsky_profile(session.did)

        return self.me

    async def logout_oauth(self) -> None:
        """Detach the OAuth session from the client.

        Note:
            The session is not revoked. Call ``revoke()`` of the session for that.
        """
        self._session_dispatcher.set_auth_session(None)
        self.me = None

    async def _fetch_bsky_profile(self, handle: str) -> t.Optional['models.AppBskyActorDefs.ProfileViewDetailed']:
        try:
            return await self.app.bsky.actor.get_profile(models.AppBskyActorGetProfile.Params(actor=handle))
        except AtProtocolError as e:
            if not is_method_not_served(e):
                raise

            warnings.warn(
                f"Authorized, but could not fetch the Bluesky profile of '{handle}': {e}. "
                '`me` is None. Pass `fetch_bsky_profile=False` to skip this lookup.',
                stacklevel=3,
            )
            return None

    async def detect_facets(self, text: str) -> t.List[models.AppBskyRichtextFacet.Main]:
        """Detect facets in the text: mentions, links, hashtags and cashtags.

        The handles of the mentions are resolved to DIDs, which makes network requests.
        Mentions of handles that don't resolve are dropped.
        Use :func:`atproto_client.utils.facet_detection.detect_facets` to detect them without network requests.

        Example:
            >>> from atproto import Client
            >>> client = Client()
            >>> client.login('my-handle', 'my-password')
            >>> text = 'Hello @bsky.app! #pythontime https://atproto.blue'
            >>> client.send_post(text, facets=client.detect_facets(text))

        Args:
            text: Text to detect facets in.

        Returns:
            :obj:`list` of :obj:`models.AppBskyRichtextFacet.Main`: Detected facets sorted by position.
        """
        facets = facet_detection.detect_facets(text)

        dids: t.Dict[str, t.Optional[str]] = {}
        for mention in facet_detection.detect_mentions(text):
            handle = mention.handle.lower()
            if handle not in dids:
                try:
                    response = await self.resolve_handle(handle)
                    dids[handle] = response.did
                except BadRequestError:
                    # 400 error (handle doesn't resolve) - skip mention
                    dids[handle] = None

            did = dids[handle]
            if did is None:
                continue

            facets.append(
                models.AppBskyRichtextFacet.Main(
                    features=[models.AppBskyRichtextFacet.Mention(did=did)],
                    index=models.AppBskyRichtextFacet.ByteSlice(
                        byte_start=mention.byte_start,
                        byte_end=mention.byte_end,
                    ),
                )
            )

        return sorted(facets, key=lambda facet: facet.index.byte_start)

    async def send_post(
        self,
        text: t.Union[str, TextBuilder],
        profile_identify: t.Optional[str] = None,
        reply_to: t.Optional['models.AppBskyFeedPost.ReplyRef'] = None,
        embed: t.Optional[
            t.Union[
                'models.AppBskyEmbedImages.Main',
                'models.AppBskyEmbedExternal.Main',
                'models.AppBskyEmbedRecord.Main',
                'models.AppBskyEmbedRecordWithMedia.Main',
                'models.AppBskyEmbedVideo.Main',
            ]
        ] = None,
        langs: t.Optional[t.List[str]] = None,
        facets: t.Optional[t.List['models.AppBskyRichtextFacet.Main']] = None,
    ) -> 'models.AppBskyFeedPost.CreateRecordResponse':
        """Send post.

        Note:
            If `profile_identify` is not provided will be sent to the current profile.

            The async default language is ``en``.
            Available languages are async defined in :py:mod:`atproto.xrpc_client.models.languages`.

        Args:
            text: Text of the post.
            profile_identify: Handle or DID. Where to send post.
            reply_to: Root and parent of the post to reply to.
            embed: Embed models that should be attached to the post.
            langs: List of used languages in the post.
            facets: List of facets (rich text items).

        Returns:
            :obj:`models.AppBskyFeedPost.CreateRecordResponse`: Reference to the created record.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        if isinstance(text, TextBuilder):
            facets = text.build_facets()
            text = text.build_text()

        repo = self.me.did if self.me else self._auth_session_did
        if profile_identify:
            repo = profile_identify

        if not repo:
            raise LoginRequiredError

        if not langs:
            langs = [DEFAULT_LANGUAGE_CODE1]

        record = models.AppBskyFeedPost.Record(
            created_at=self.get_current_time_iso(),
            text=text,
            reply=reply_to,
            embed=embed,
            langs=langs,
            facets=facets,
        )
        return await self.app.bsky.feed.post.create(repo, record)

    async def delete_post(self, post_uri: str) -> bool:
        """Delete post.

        Args:
            post_uri: AT URI of the post.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        uri = AtUri.from_str(post_uri)
        return await self.app.bsky.feed.post.delete(uri.hostname, uri.rkey)

    async def send_images(
        self,
        text: t.Union[str, TextBuilder],
        images: t.List[bytes],
        image_alts: t.Optional[t.List[str]] = None,
        profile_identify: t.Optional[str] = None,
        reply_to: t.Optional['models.AppBskyFeedPost.ReplyRef'] = None,
        langs: t.Optional[t.List[str]] = None,
        facets: t.Optional[t.List['models.AppBskyRichtextFacet.Main']] = None,
        image_aspect_ratios: t.Optional[t.List['models.AppBskyEmbedDefs.AspectRatio']] = None,
    ) -> 'models.AppBskyFeedPost.CreateRecordResponse':
        """Send post with multiple attached images (up to 4 images).

        Note:
            If `profile_identify` is not provided will be sent to the current profile.

        Args:
            text: Text of the post.
            images: List of binary images to attach. The length must be less than or equal to 4.
            image_alts: List of text version of the images.
                        The length should be shorter than or equal to the length of `images`.
            profile_identify: Handle or DID. Where to send post.
            reply_to: Root and parent of the post to reply to.
            langs: List of used languages in the post.
            facets: List of facets (rich text items).
            image_aspect_ratios: List of aspect ratios of the images.
                        The length should be shorter than or equal to the length of `images`.

        Returns:
            :obj:`models.AppBskyFeedPost.CreateRecordResponse`: Reference to the created record.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        if image_alts is None:
            image_alts = [''] * len(images)
        else:
            # padding with empty string if len is insufficient
            diff = len(images) - len(image_alts)
            image_alts = image_alts + [''] * diff  # [''] * (minus) => []

        if image_aspect_ratios is None:
            aligned_image_aspect_ratios = [None] * len(images)
        else:
            # padding with None if len is insufficient
            diff = len(images) - len(image_aspect_ratios)
            aligned_image_aspect_ratios = image_aspect_ratios + [None] * diff

        uploads = await asyncio.gather(*[self.upload_blob(image) for image in images])
        embed_images = [
            models.AppBskyEmbedImages.Image(alt=alt, image=upload.blob, aspect_ratio=aspect_ratio)
            for alt, upload, aspect_ratio in zip(image_alts, uploads, aligned_image_aspect_ratios)
        ]

        return await self.send_post(
            text,
            profile_identify=profile_identify,
            reply_to=reply_to,
            embed=models.AppBskyEmbedImages.Main(images=embed_images),
            langs=langs,
            facets=facets,
        )

    async def send_image(
        self,
        text: t.Union[str, TextBuilder],
        image: bytes,
        image_alt: str,
        profile_identify: t.Optional[str] = None,
        reply_to: t.Optional['models.AppBskyFeedPost.ReplyRef'] = None,
        langs: t.Optional[t.List[str]] = None,
        facets: t.Optional[t.List['models.AppBskyRichtextFacet.Main']] = None,
        image_aspect_ratio: t.Optional['models.AppBskyEmbedDefs.AspectRatio'] = None,
    ) -> 'models.AppBskyFeedPost.CreateRecordResponse':
        """Send post with attached image.

        Note:
            If `profile_identify` is not provided will be sent to the current profile.

        Args:
            text: Text of the post.
            image: Binary image to attach.
            image_alt: Text version of the image.
            profile_identify: Handle or DID. Where to send post.
            reply_to: Root and parent of the post to reply to.
            langs: List of used languages in the post.
            facets: List of facets (rich text items).
            image_aspect_ratio: Aspect ratio of the image.

        Returns:
            :obj:`models.AppBskyFeedPost.CreateRecordResponse`: Reference to the created record.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        image_aspect_ratios = None
        if image_aspect_ratio:
            image_aspect_ratios = [image_aspect_ratio]

        return await self.send_images(
            text,
            images=[image],
            image_alts=[image_alt],
            profile_identify=profile_identify,
            reply_to=reply_to,
            langs=langs,
            facets=facets,
            image_aspect_ratios=image_aspect_ratios,
        )

    async def send_video(
        self,
        text: t.Union[str, TextBuilder],
        video: bytes,
        video_alt: t.Optional[str] = None,
        profile_identify: t.Optional[str] = None,
        reply_to: t.Optional['models.AppBskyFeedPost.ReplyRef'] = None,
        langs: t.Optional[t.List[str]] = None,
        facets: t.Optional[t.List['models.AppBskyRichtextFacet.Main']] = None,
        video_aspect_ratio: t.Optional['models.AppBskyEmbedDefs.AspectRatio'] = None,
    ) -> 'models.AppBskyFeedPost.CreateRecordResponse':
        """Send post with attached video.

        Note:
            If `profile_identify` is not provided will be sent to the current profile.

        Args:
            text: Text of the post.
            video: Binary video to attach.
            video_alt: Text version of the video.
            profile_identify: Handle or DID. Where to send post.
            reply_to: Root and parent of the post to reply to.
            langs: List of used languages in the post.
            facets: List of facets (rich text items).
            video_aspect_ratio: Aspect ratio of the video.

        Returns:
            :obj:`models.AppBskyFeedPost.CreateRecordResponse`: Reference to the created record.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        if video_alt is None:
            video_alt = ''

        upload = await self.upload_blob(video)

        return await self.send_post(
            text,
            profile_identify=profile_identify,
            reply_to=reply_to,
            embed=models.AppBskyEmbedVideo.Main(video=upload.blob, alt=video_alt, aspect_ratio=video_aspect_ratio),
            langs=langs,
            facets=facets,
        )

    async def get_post(
        self, post_rkey: str, profile_identify: t.Optional[str] = None, cid: t.Optional[str] = None
    ) -> 'models.AppBskyFeedPost.GetRecordResponse':
        """Get post.

        Args:
            post_rkey: ID (slug) of the post.
            profile_identify: Handler or DID. Who created the post.
            cid: The CID of the version of the post.

        Returns:
            :obj:`models.AppBskyFeedPost.GetRecordResponse`: Post.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        repo = self.me.did if self.me else self._auth_session_did
        if profile_identify:
            repo = profile_identify

        if not repo:
            raise LoginRequiredError

        return await self.app.bsky.feed.post.get(repo, post_rkey, cid)

    async def get_posts(self, uris: t.List[str]) -> 'models.AppBskyFeedGetPosts.Response':
        """Get posts.

        Args:
            uris: Uris (AT URI).

        Example:
            .. code-block:: python

                client.get_posts(['at://did:plc:kvwvcn5iqfooopmyzvb4qzba/app.bsky.feed.post/3k2yihcrp6f2c'])

        Returns:
            :obj:`models.AppBskyFeedGetPosts.Response`: Posts.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        return await self.app.bsky.feed.get_posts(
            models.AppBskyFeedGetPosts.Params(
                uris=uris,
            )
        )

    async def get_post_thread(
        self, uri: str, depth: t.Optional[int] = None, parent_height: t.Optional[int] = None
    ) -> 'models.AppBskyFeedGetPostThread.Response':
        """Get post thread.

        Args:
            uri: AT URI.
            depth: Depth of the thread.
            parent_height: Height of the parent post.

        Returns:
            :obj:`models.AppBskyFeedGetPostThread.Response`: Post thread.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        return await self.app.bsky.feed.get_post_thread(
            models.AppBskyFeedGetPostThread.Params(
                uri=uri,
                depth=depth,
                parent_height=parent_height,
            )
        )

    async def get_likes(
        self, uri: str, cid: t.Optional[str] = None, cursor: t.Optional[str] = None, limit: t.Optional[int] = None
    ) -> 'models.AppBskyFeedGetLikes.Response':
        """Get likes.

        Args:
            uri: AT URI.
            cid: CID.
            cursor: Cursor of the last like in the previous page.
            limit: Limit count of likes to return.

        Returns:
            :obj:`models.AppBskyFeedGetLikes.Response`: Likes.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        return await self.app.bsky.feed.get_likes(
            models.AppBskyFeedGetLikes.Params(uri=uri, cid=cid, cursor=cursor, limit=limit)
        )

    async def get_reposted_by(
        self, uri: str, cid: t.Optional[str] = None, cursor: t.Optional[str] = None, limit: t.Optional[int] = None
    ) -> 'models.AppBskyFeedGetRepostedBy.Response':
        """Get reposted by (reposts).

        Args:
            uri: AT URI.
            cid: CID.
            cursor: Cursor of the last like in the previous page.
            limit: Limit count of likes to return.

        Returns:
            :obj:`models.AppBskyFeedGetRepostedBy.Response`: Reposts.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        return await self.app.bsky.feed.get_reposted_by(
            models.AppBskyFeedGetRepostedBy.Params(uri=uri, cid=cid, cursor=cursor, limit=limit)
        )

    async def get_timeline(
        self, algorithm: t.Optional[str] = None, cursor: t.Optional[str] = None, limit: t.Optional[int] = None
    ) -> 'models.AppBskyFeedGetTimeline.Response':
        """Get home timeline.

        Args:
            algorithm: Algorithm.
            cursor: Cursor of the last like in the previous page.
            limit: Limit count of likes to return.

        Returns:
            :obj:`models.AppBskyFeedGetTimeline.Response`: Home timeline.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        return await self.app.bsky.feed.get_timeline(
            models.AppBskyFeedGetTimeline.Params(algorithm=algorithm, cursor=cursor, limit=limit)
        )

    async def get_author_feed(
        self,
        actor: str,
        cursor: t.Optional[str] = None,
        filter: t.Optional[str] = None,
        limit: t.Optional[int] = None,
        include_pins: bool = False,
    ) -> 'models.AppBskyFeedGetAuthorFeed.Response':
        """Get author (profile) feed.

        Args:
            actor: Actor (handle or DID).
            cursor: Cursor of the last like in the previous page.
            filter: Filter.
            limit: Limit count of likes to return.
            include_pins: Include pins.

        Returns:
            :obj:`models.AppBskyFeedGetAuthorFeed.Response`: Feed.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        return await self.app.bsky.feed.get_author_feed(
            models.AppBskyFeedGetAuthorFeed.Params(
                actor=actor, cursor=cursor, filter=filter, include_pins=include_pins, limit=limit
            )
        )

    async def like(self, uri: str, cid: str) -> 'models.AppBskyFeedLike.CreateRecordResponse':
        """Like the record.

        Args:
            cid: The CID of the record.
            uri: The URI of the record.

        Note:
            Record could be post, custom feed, etc.

        Returns:
            :obj:`models.AppBskyFeedLike.CreateRecordResponse`: Reference to the created record.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        subject_obj = models.ComAtprotoRepoStrongRef.Main(cid=cid, uri=uri)

        repo = self.me.did if self.me else self._auth_session_did
        if not repo:
            raise LoginRequiredError

        record = models.AppBskyFeedLike.Record(created_at=self.get_current_time_iso(), subject=subject_obj)
        return await self.app.bsky.feed.like.create(repo, record)

    async def unlike(self, like_uri: str) -> bool:
        """Unlike the post.

        Args:
            like_uri: AT URI of the like.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        uri = AtUri.from_str(like_uri)
        return await self.app.bsky.feed.like.delete(uri.hostname, uri.rkey)

    async def repost(self, uri: str, cid: str) -> 'models.AppBskyFeedRepost.CreateRecordResponse':
        """Repost post.

        Args:
            cid: The CID of the post.
            uri: The URI of the post.

        Returns:
            :obj:`models.AppBskyFeedRepost.CreateRecordResponse`: Reference to the reposted record.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        subject_obj = models.ComAtprotoRepoStrongRef.Main(cid=cid, uri=uri)

        repo = self.me.did if self.me else self._auth_session_did
        if not repo:
            raise LoginRequiredError

        record = models.AppBskyFeedRepost.Record(created_at=self.get_current_time_iso(), subject=subject_obj)
        return await self.app.bsky.feed.repost.create(repo, record)

    async def unrepost(self, repost_uri: str) -> bool:
        """Unrepost the post (delete repost).

        Args:
            repost_uri: AT URI of the repost.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        uri = AtUri.from_str(repost_uri)
        return await self.app.bsky.feed.repost.delete(uri.hostname, uri.rkey)

    async def follow(self, subject: str) -> 'models.AppBskyGraphFollow.CreateRecordResponse':
        """Follow the profile.

        Args:
            subject: DID of the profile.

        Returns:
            :obj:`models.AppBskyGraphFollow.CreateRecordResponse`: Reference to the created record.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        repo = self.me.did if self.me else self._auth_session_did
        if not repo:
            raise LoginRequiredError

        record = models.AppBskyGraphFollow.Record(created_at=self.get_current_time_iso(), subject=subject)
        return await self.app.bsky.graph.follow.create(repo, record)

    async def unfollow(self, follow_uri: str) -> bool:
        """Unfollow the profile.

        Args:
            follow_uri: AT URI of the follow.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        uri = AtUri.from_str(follow_uri)
        return await self.app.bsky.graph.follow.delete(uri.hostname, uri.rkey)

    async def get_follows(
        self, actor: str, cursor: t.Optional[str] = None, limit: t.Optional[int] = None
    ) -> 'models.AppBskyGraphGetFollows.Response':
        """Get follows of the profile.

        Args:
            actor: Actor (handle or DID).
            cursor: Cursor of the next page.
            limit: Limit count of follows to return.

        Returns:
            :obj:`models.AppBskyGraphGetFollows.Response`: Follows.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        return await self.app.bsky.graph.get_follows(
            models.AppBskyGraphGetFollows.Params(actor=actor, cursor=cursor, limit=limit)
        )

    async def get_followers(
        self, actor: str, cursor: t.Optional[str] = None, limit: t.Optional[int] = None
    ) -> 'models.AppBskyGraphGetFollowers.Response':
        """Get followers of the profile.

        Args:
            actor: Actor (handle or DID).
            cursor: Cursor of the next page.
            limit: Limit count of followers to return.

        Returns:
            :obj:`models.AppBskyGraphGetFollowers.Response`: Followers.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        return await self.app.bsky.graph.get_followers(
            models.AppBskyGraphGetFollowers.Params(actor=actor, cursor=cursor, limit=limit)
        )

    async def get_profile(self, actor: str) -> 'models.AppBskyActorDefs.ProfileViewDetailed':
        """Get profile.

        Args:
            actor: Actor (handle or DID).

        Returns:
            :obj:`models.AppBskyActorDefs.ProfileViewDetailed`: Profile.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        return await self.app.bsky.actor.get_profile(models.AppBskyActorGetProfile.Params(actor=actor))

    async def get_profiles(self, actors: t.List[str]) -> 'models.AppBskyActorGetProfiles.Response':
        """Get profiles.

        Args:
            actors: List of actors (handles or DIDs).

        Returns:
            :obj:`models.AppBskyActorGetProfiles.Response`: Profiles.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        return await self.app.bsky.actor.get_profiles(models.AppBskyActorGetProfiles.Params(actors=actors))

    async def mute(self, actor: str) -> bool:
        """Mute actor (profile).

        Args:
            actor: Actor (handle or DID).

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        return await self.app.bsky.graph.mute_actor(models.AppBskyGraphMuteActor.Data(actor=actor))

    async def unmute(self, actor: str) -> bool:
        """Unmute actor (profile).

        Args:
            actor: Actor (handle or DID).

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        return await self.app.bsky.graph.unmute_actor(models.AppBskyGraphUnmuteActor.Data(actor=actor))

    async def resolve_handle(self, handle: str) -> 'models.ComAtprotoIdentityResolveHandle.Response':
        """Resolve the handle.

        Args:
            handle: Handle.

        Returns:
            :obj:`models.ComAtprotoIdentityResolveHandle.Response`: Resolved handle (DID).

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        return await self.com.atproto.identity.resolve_handle(
            models.ComAtprotoIdentityResolveHandle.Params(handle=handle)
        )

    async def update_handle(self, handle: str) -> bool:
        """Update the handle.

        Args:
            handle: New handle.

        Returns:
            :obj:`bool`: Success status.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        return await self.com.atproto.identity.update_handle(models.ComAtprotoIdentityUpdateHandle.Data(handle=handle))

    async def upload_blob(
        self, data: bytes, mime_type: t.Optional[str] = None
    ) -> 'models.ComAtprotoRepoUploadBlob.Response':
        """Upload blob.

        Args:
            data: Binary data.
            mime_type: MIME type of the data. If not set, ``application/octet-stream`` is sent.

        Returns:
            :obj:`models.ComAtprotoRepoUploadBlob.Response`: Uploaded blob reference.

        Raises:
            :class:`atproto.exceptions.AtProtocolError`: Base exception.
        """
        headers = {'Content-Type': mime_type} if mime_type else None
        return await self.com.atproto.repo.upload_blob(data, headers=headers)

    #: Alias for :attr:`unfollow`
    delete_follow = unfollow
    #: Alias for :attr:`unlike`
    delete_like = unlike
    #: Alias for :attr:`unrepost`
    delete_repost = unrepost
    #: Alias for :attr:`send_post`
    post = send_post
    #: Alias for :attr:`delete_post`
    unsend = delete_post
