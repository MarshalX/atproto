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
    from atproto_client.models.unknown_type import UnknownType
from atproto_client.models import base, unknown_union


class ProfileViewBasic(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`."""

    did: string_formats.Did  #: Did.
    handle: string_formats.Handle  #: Handle.
    associated: t.Optional['models.AppBskyActorDefs.ProfileAssociated'] = None  #: Associated.
    avatar: t.Optional[string_formats.Uri] = None  #: Avatar.
    banner: t.Optional[string_formats.Uri] = None  #: Banner.
    created_at: t.Optional[string_formats.DateTime] = None  #: Created at.
    debug: t.Optional['UnknownType'] = None  #: Debug information for internal development.
    display_name: te.Annotated[
        t.Optional[str], Field(max_length=640), strict_lexicon.StringLength(max_bytes=640, max_graphemes=64)
    ] = None  #: Display name.
    labels: t.Optional[t.List['models.ComAtprotoLabelDefs.Label']] = None  #: Labels.
    pronouns: t.Optional[str] = None  #: Pronouns.
    status: t.Optional['models.AppBskyActorDefs.StatusView'] = None  #: Status.
    verification: t.Optional['models.AppBskyActorDefs.VerificationState'] = None  #: Verification.
    viewer: t.Optional['models.AppBskyActorDefs.ViewerState'] = None  #: Viewer.

    py_type: t.Literal['app.bsky.actor.defs#profileViewBasic'] = Field(
        default='app.bsky.actor.defs#profileViewBasic', alias='$type', frozen=True
    )


class ProfileView(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`."""

    did: string_formats.Did  #: Did.
    handle: string_formats.Handle  #: Handle.
    associated: t.Optional['models.AppBskyActorDefs.ProfileAssociated'] = None  #: Associated.
    avatar: t.Optional[string_formats.Uri] = None  #: Avatar.
    banner: t.Optional[string_formats.Uri] = None  #: Banner.
    created_at: t.Optional[string_formats.DateTime] = None  #: Created at.
    debug: t.Optional['UnknownType'] = None  #: Debug information for internal development.
    description: te.Annotated[
        t.Optional[str], Field(max_length=2560), strict_lexicon.StringLength(max_bytes=2560, max_graphemes=256)
    ] = None  #: Description.
    display_name: te.Annotated[
        t.Optional[str], Field(max_length=640), strict_lexicon.StringLength(max_bytes=640, max_graphemes=64)
    ] = None  #: Display name.
    indexed_at: t.Optional[string_formats.DateTime] = None  #: Indexed at.
    labels: t.Optional[t.List['models.ComAtprotoLabelDefs.Label']] = None  #: Labels.
    pronouns: t.Optional[str] = None  #: Pronouns.
    status: t.Optional['models.AppBskyActorDefs.StatusView'] = None  #: Status.
    verification: t.Optional['models.AppBskyActorDefs.VerificationState'] = None  #: Verification.
    viewer: t.Optional['models.AppBskyActorDefs.ViewerState'] = None  #: Viewer.

    py_type: t.Literal['app.bsky.actor.defs#profileView'] = Field(
        default='app.bsky.actor.defs#profileView', alias='$type', frozen=True
    )


class ProfileViewDetailed(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`."""

    did: string_formats.Did  #: Did.
    handle: string_formats.Handle  #: Handle.
    associated: t.Optional['models.AppBskyActorDefs.ProfileAssociated'] = None  #: Associated.
    avatar: t.Optional[string_formats.Uri] = None  #: Avatar.
    banner: t.Optional[string_formats.Uri] = None  #: Banner.
    created_at: t.Optional[string_formats.DateTime] = None  #: Created at.
    debug: t.Optional['UnknownType'] = None  #: Debug information for internal development.
    description: te.Annotated[
        t.Optional[str], Field(max_length=2560), strict_lexicon.StringLength(max_bytes=2560, max_graphemes=256)
    ] = None  #: Description.
    display_name: te.Annotated[
        t.Optional[str], Field(max_length=640), strict_lexicon.StringLength(max_bytes=640, max_graphemes=64)
    ] = None  #: Display name.
    followers_count: t.Optional[int] = None  #: Followers count.
    follows_count: t.Optional[int] = None  #: Follows count.
    indexed_at: t.Optional[string_formats.DateTime] = None  #: Indexed at.
    joined_via_starter_pack: t.Optional['models.AppBskyGraphDefs.StarterPackViewBasic'] = (
        None  #: Joined via starter pack.
    )
    labels: t.Optional[t.List['models.ComAtprotoLabelDefs.Label']] = None  #: Labels.
    links: t.Optional[t.List['models.AppBskyActorDefs.ProfileLinkView']] = (
        None  #: The profile's links, in display order. Links that were taken down or don't resolve are left out.
    )
    pinned_post: t.Optional['models.ComAtprotoRepoStrongRef.Main'] = None  #: Pinned post.
    posts_count: t.Optional[int] = None  #: Posts count.
    pronouns: t.Optional[str] = None  #: Pronouns.
    status: t.Optional['models.AppBskyActorDefs.StatusView'] = None  #: Status.
    verification: t.Optional['models.AppBskyActorDefs.VerificationState'] = None  #: Verification.
    viewer: t.Optional['models.AppBskyActorDefs.ViewerState'] = None  #: Viewer.
    website: t.Optional[string_formats.Uri] = None  #: Deprecated: use links instead.

    py_type: t.Literal['app.bsky.actor.defs#profileViewDetailed'] = Field(
        default='app.bsky.actor.defs#profileViewDetailed', alias='$type', frozen=True
    )


class ProfileAssociated(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`."""

    activity_subscription: t.Optional['models.AppBskyActorDefs.ProfileAssociatedActivitySubscription'] = (
        None  #: Activity subscription.
    )
    chat: t.Optional['models.AppBskyActorDefs.ProfileAssociatedChat'] = None  #: Chat.
    feedgens: t.Optional[int] = None  #: Feedgens.
    germ: t.Optional['models.AppBskyActorDefs.ProfileAssociatedGerm'] = None  #: Germ.
    labeler: t.Optional[bool] = None  #: Labeler.
    lists: t.Optional[int] = None  #: Lists.
    starter_packs: t.Optional[int] = None  #: Starter packs.

    py_type: t.Literal['app.bsky.actor.defs#profileAssociated'] = Field(
        default='app.bsky.actor.defs#profileAssociated', alias='$type', frozen=True
    )


class ProfileAssociatedChat(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`."""

    allow_incoming: t.Union[t.Literal['all', 'none', 'following'], str]  #: Allow incoming.
    allow_group_invites: t.Optional[t.Union[t.Literal['all', 'none', 'following'], str]] = None  #: Allow group invites.

    py_type: t.Literal['app.bsky.actor.defs#profileAssociatedChat'] = Field(
        default='app.bsky.actor.defs#profileAssociatedChat', alias='$type', frozen=True
    )


class ProfileAssociatedGerm(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`."""

    message_me_url: string_formats.Uri  #: Message me url.
    show_button_to: t.Union[t.Literal['usersIFollow', 'everyone'], str]  #: Show button to.

    py_type: t.Literal['app.bsky.actor.defs#profileAssociatedGerm'] = Field(
        default='app.bsky.actor.defs#profileAssociatedGerm', alias='$type', frozen=True
    )


class ProfileLinkView(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`."""

    cid: string_formats.Cid  #: Cid.
    uri: string_formats.AtUri  #: The app.bsky.actor.link record, e.g. for reporting the link.
    url: string_formats.Uri  #: The link destination.
    icon: t.Optional[string_formats.Uri] = None  #: Image URL for the destination site's icon.
    labels: t.Optional[t.List['models.ComAtprotoLabelDefs.Label']] = None  #: Labels.
    title: te.Annotated[
        t.Optional[str], Field(max_length=320), strict_lexicon.StringLength(max_bytes=320, max_graphemes=40)
    ] = None  #: Title.

    py_type: t.Literal['app.bsky.actor.defs#profileLinkView'] = Field(
        default='app.bsky.actor.defs#profileLinkView', alias='$type', frozen=True
    )


class ProfileAssociatedActivitySubscription(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`."""

    allow_subscriptions: t.Union[t.Literal['followers', 'mutuals', 'none'], str]  #: Allow subscriptions.

    py_type: t.Literal['app.bsky.actor.defs#profileAssociatedActivitySubscription'] = Field(
        default='app.bsky.actor.defs#profileAssociatedActivitySubscription', alias='$type', frozen=True
    )


class ViewerState(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`. Metadata about the requesting account's relationship with the subject account. Only has meaningful content for authed requests."""

    activity_subscription: t.Optional['models.AppBskyNotificationDefs.ActivitySubscription'] = (
        None  #: This property is present only in selected cases, as an optimization.
    )
    blocked_by: t.Optional[bool] = None  #: Blocked by.
    blocking: t.Optional[string_formats.AtUri] = None  #: Blocking.
    blocking_by_list: t.Optional['models.AppBskyGraphDefs.ListViewBasic'] = None  #: Blocking by list.
    followed_by: t.Optional[string_formats.AtUri] = None  #: Followed by.
    following: t.Optional[string_formats.AtUri] = None  #: Following.
    known_followers: t.Optional['models.AppBskyActorDefs.KnownFollowers'] = (
        None  #: This property is present only in selected cases, as an optimization.
    )
    muted: t.Optional[bool] = (
        None  #: Whether the account is fully muted, directly or via a mutelist. False when the mute is scoped to specific kinds; see mutedOnlyReposts and mutedOnlyQuoteposts.
    )
    muted_by_list: t.Optional['models.AppBskyGraphDefs.ListViewBasic'] = None  #: Muted by list.
    muted_only_quoteposts: t.Optional[bool] = (
        None  #: Whether the account's quote posts are muted. Scoped mutes are exclusive with muted: this can be true while muted is false. If muted is true, this will be false.
    )
    muted_only_reposts: t.Optional[bool] = (
        None  #: Whether the account's reposts are muted. Scoped mutes are exclusive with muted: this can be true while muted is false. If muted is true, this will be false.
    )

    py_type: t.Literal['app.bsky.actor.defs#viewerState'] = Field(
        default='app.bsky.actor.defs#viewerState', alias='$type', frozen=True
    )


class KnownFollowers(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`. The subject's followers whom you also follow."""

    count: int  #: Count.
    followers: t.List['models.AppBskyActorDefs.ProfileViewBasic'] = Field(min_length=0, max_length=5)  #: Followers.

    py_type: t.Literal['app.bsky.actor.defs#knownFollowers'] = Field(
        default='app.bsky.actor.defs#knownFollowers', alias='$type', frozen=True
    )


class VerificationState(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`. Represents the verification information about the user this object is attached to."""

    trusted_verifier_status: t.Union[
        t.Literal['valid', 'invalid', 'none'], str
    ]  #: The user's status as a trusted verifier.
    verifications: t.List[
        'models.AppBskyActorDefs.VerificationView'
    ]  #: All verifications issued by trusted verifiers on behalf of this user. Verifications by untrusted verifiers are not included.
    verified_status: t.Union[t.Literal['valid', 'invalid', 'none'], str]  #: The user's status as a verified account.

    py_type: t.Literal['app.bsky.actor.defs#verificationState'] = Field(
        default='app.bsky.actor.defs#verificationState', alias='$type', frozen=True
    )


class VerificationView(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`. An individual verification for an associated subject."""

    created_at: string_formats.DateTime  #: Timestamp when the verification was created.
    is_valid: bool  #: True if the verification passes validation, otherwise false.
    issuer: string_formats.Did  #: The user who issued this verification.
    uri: string_formats.AtUri  #: The AT-URI of the verification record.
    issuer_display_name: t.Optional[str] = None  #: The display name of the issuer.
    issuer_handle: t.Optional[string_formats.Handle] = None  #: The handle of the issuer.

    py_type: t.Literal['app.bsky.actor.defs#verificationView'] = Field(
        default='app.bsky.actor.defs#verificationView', alias='$type', frozen=True
    )


Preferences = t.List[
    unknown_union.OpenUnion[
        t.Union[
            'models.AppBskyActorDefs.AdultContentPref',
            'models.AppBskyActorDefs.ContentLabelPref',
            'models.AppBskyActorDefs.SavedFeedsPref',
            'models.AppBskyActorDefs.SavedFeedsPrefV2',
            'models.AppBskyActorDefs.PersonalDetailsPref',
            'models.AppBskyActorDefs.DeclaredAgePref',
            'models.AppBskyActorDefs.FeedViewPref',
            'models.AppBskyActorDefs.ThreadViewPref',
            'models.AppBskyActorDefs.InterestsPref',
            'models.AppBskyActorDefs.MutedWordsPref',
            'models.AppBskyActorDefs.HiddenPostsPref',
            'models.AppBskyActorDefs.BskyAppStatePref',
            'models.AppBskyActorDefs.LabelersPref',
            'models.AppBskyActorDefs.PostInteractionSettingsPref',
            'models.AppBskyActorDefs.VerificationPrefs',
            'models.AppBskyActorDefs.LiveEventPreferences',
        ]
    ]
]


class AdultContentPref(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`."""

    enabled: bool = False  #: Enabled.

    py_type: t.Literal['app.bsky.actor.defs#adultContentPref'] = Field(
        default='app.bsky.actor.defs#adultContentPref', alias='$type', frozen=True
    )


class ContentLabelPref(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`."""

    label: str  #: Label.
    visibility: t.Union[t.Literal['ignore', 'show', 'warn', 'hide'], str]  #: Visibility.
    labeler_did: t.Optional[string_formats.Did] = (
        None  #: Which labeler does this preference apply to? If undefined, applies globally.
    )

    py_type: t.Literal['app.bsky.actor.defs#contentLabelPref'] = Field(
        default='app.bsky.actor.defs#contentLabelPref', alias='$type', frozen=True
    )


class SavedFeed(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`."""

    id: str  #: Id.
    pinned: bool  #: Pinned.
    type: t.Union[t.Literal['feed', 'list', 'timeline'], str]  #: Type.
    value: str  #: Value.

    py_type: t.Literal['app.bsky.actor.defs#savedFeed'] = Field(
        default='app.bsky.actor.defs#savedFeed', alias='$type', frozen=True
    )


class SavedFeedsPrefV2(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`."""

    items: t.List['models.AppBskyActorDefs.SavedFeed']  #: Items.

    py_type: t.Literal['app.bsky.actor.defs#savedFeedsPrefV2'] = Field(
        default='app.bsky.actor.defs#savedFeedsPrefV2', alias='$type', frozen=True
    )


class SavedFeedsPref(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`."""

    pinned: t.List[string_formats.AtUri]  #: Pinned.
    saved: t.List[string_formats.AtUri]  #: Saved.
    timeline_index: t.Optional[int] = None  #: Timeline index.

    py_type: t.Literal['app.bsky.actor.defs#savedFeedsPref'] = Field(
        default='app.bsky.actor.defs#savedFeedsPref', alias='$type', frozen=True
    )


class PersonalDetailsPref(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`."""

    birth_date: t.Optional[string_formats.DateTime] = None  #: The birth date of account owner.

    py_type: t.Literal['app.bsky.actor.defs#personalDetailsPref'] = Field(
        default='app.bsky.actor.defs#personalDetailsPref', alias='$type', frozen=True
    )


class DeclaredAgePref(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`. Read-only preference containing value(s) inferred from the user's declared birthdate. Absence of this preference object in the response indicates that the user has not made a declaration."""

    is_over_age13: t.Optional[bool] = None  #: Indicates if the user has declared that they are over 13 years of age.
    is_over_age16: t.Optional[bool] = None  #: Indicates if the user has declared that they are over 16 years of age.
    is_over_age18: t.Optional[bool] = None  #: Indicates if the user has declared that they are over 18 years of age.

    py_type: t.Literal['app.bsky.actor.defs#declaredAgePref'] = Field(
        default='app.bsky.actor.defs#declaredAgePref', alias='$type', frozen=True
    )


class FeedViewPref(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`."""

    feed: str  #: The URI of the feed, or an identifier which describes the feed.
    hide_quote_posts: t.Optional[bool] = None  #: Hide quote posts in the feed.
    hide_replies: t.Optional[bool] = None  #: Hide replies in the feed.
    hide_replies_by_like_count: t.Optional[int] = (
        None  #: Hide replies in the feed if they do not have this number of likes.
    )
    hide_replies_by_unfollowed: t.Optional[bool] = True  #: Hide replies in the feed if they are not by followed users.
    hide_reposts: t.Optional[bool] = None  #: Hide reposts in the feed.

    py_type: t.Literal['app.bsky.actor.defs#feedViewPref'] = Field(
        default='app.bsky.actor.defs#feedViewPref', alias='$type', frozen=True
    )


class ThreadViewPref(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`."""

    sort: t.Optional[t.Union[t.Literal['oldest', 'newest', 'most-likes', 'random', 'hotness'], str]] = (
        None  #: Sorting mode for threads.
    )

    py_type: t.Literal['app.bsky.actor.defs#threadViewPref'] = Field(
        default='app.bsky.actor.defs#threadViewPref', alias='$type', frozen=True
    )


class InterestsPref(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`."""

    tags: t.List[
        te.Annotated[str, Field(max_length=640), strict_lexicon.StringLength(max_bytes=640, max_graphemes=64)]
    ] = Field(
        max_length=100
    )  #: A list of tags which describe the account owner's interests gathered during onboarding.
    updated_at: t.Optional[string_formats.DateTime] = (
        None  #: The timestamp when the account owner last updated their interests.
    )

    py_type: t.Literal['app.bsky.actor.defs#interestsPref'] = Field(
        default='app.bsky.actor.defs#interestsPref', alias='$type', frozen=True
    )


MutedWordTarget = te.Annotated[
    t.Union[t.Literal['content', 'tag'], str],
    Field(max_length=640),
    strict_lexicon.StringLength(max_bytes=640, max_graphemes=64),
]  #: Muted word target


class MutedWord(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`. A word that the account owner has muted."""

    targets: t.List['models.AppBskyActorDefs.MutedWordTarget']  #: The intended targets of the muted word.
    value: te.Annotated[
        str, Field(max_length=10000), strict_lexicon.StringLength(max_bytes=10000, max_graphemes=1000)
    ]  #: The muted word itself.
    actor_target: t.Optional[t.Union[t.Literal['all', 'exclude-following'], str]] = (
        'all'  #: Groups of users to apply the muted word to. If undefined, applies to all users.
    )
    expires_at: t.Optional[string_formats.DateTime] = (
        None  #: The date and time at which the muted word will expire and no longer be applied.
    )
    id: t.Optional[str] = None  #: Id.

    py_type: t.Literal['app.bsky.actor.defs#mutedWord'] = Field(
        default='app.bsky.actor.defs#mutedWord', alias='$type', frozen=True
    )


class MutedWordsPref(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`."""

    items: t.List['models.AppBskyActorDefs.MutedWord']  #: A list of words the account owner has muted.

    py_type: t.Literal['app.bsky.actor.defs#mutedWordsPref'] = Field(
        default='app.bsky.actor.defs#mutedWordsPref', alias='$type', frozen=True
    )


class HiddenPostsPref(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`."""

    items: t.List[string_formats.AtUri]  #: A list of URIs of posts the account owner has hidden.

    py_type: t.Literal['app.bsky.actor.defs#hiddenPostsPref'] = Field(
        default='app.bsky.actor.defs#hiddenPostsPref', alias='$type', frozen=True
    )


class LabelersPref(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`."""

    labelers: t.List['models.AppBskyActorDefs.LabelerPrefItem']  #: Labelers.

    py_type: t.Literal['app.bsky.actor.defs#labelersPref'] = Field(
        default='app.bsky.actor.defs#labelersPref', alias='$type', frozen=True
    )


class LabelerPrefItem(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`."""

    did: string_formats.Did  #: Did.

    py_type: t.Literal['app.bsky.actor.defs#labelerPrefItem'] = Field(
        default='app.bsky.actor.defs#labelerPrefItem', alias='$type', frozen=True
    )


class BskyAppStatePref(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`. A grab bag of state that's specific to the bsky.app program. Third-party apps shouldn't use this."""

    active_progress_guide: t.Optional['models.AppBskyActorDefs.BskyAppProgressGuide'] = None  #: Active progress guide.
    is_beta_user: t.Optional[bool] = None  #: Indicates if the user is participating in the beta features program.
    nuxs: te.Annotated[t.Optional[t.List['models.AppBskyActorDefs.Nux']], Field(max_length=100)] = (
        None  #: Storage for NUXs the user has encountered.
    )
    queued_nudges: te.Annotated[
        t.Optional[t.List[te.Annotated[str, Field(max_length=100), strict_lexicon.StringLength(max_bytes=100)]]],
        Field(max_length=1000),
    ] = None  #: An array of tokens which identify nudges (modals, popups, tours, highlight dots) that should be shown to the user.

    py_type: t.Literal['app.bsky.actor.defs#bskyAppStatePref'] = Field(
        default='app.bsky.actor.defs#bskyAppStatePref', alias='$type', frozen=True
    )


class BskyAppProgressGuide(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`. If set, an active progress guide. Once completed, can be set to undefined. Should have unspecced fields tracking progress."""

    guide: te.Annotated[str, Field(max_length=100), strict_lexicon.StringLength(max_bytes=100)]  #: Guide.

    py_type: t.Literal['app.bsky.actor.defs#bskyAppProgressGuide'] = Field(
        default='app.bsky.actor.defs#bskyAppProgressGuide', alias='$type', frozen=True
    )


class Nux(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`. A new user experiences (NUX) storage object."""

    completed: bool = False  #: Completed.
    id: te.Annotated[str, Field(max_length=100), strict_lexicon.StringLength(max_bytes=100)]  #: Id.
    data: te.Annotated[
        t.Optional[str], Field(max_length=3000), strict_lexicon.StringLength(max_bytes=3000, max_graphemes=300)
    ] = None  #: Arbitrary data for the NUX. The structure is defined by the NUX itself. Limited to 300 characters.
    expires_at: t.Optional[string_formats.DateTime] = (
        None  #: The date and time at which the NUX will expire and should be considered completed.
    )

    py_type: t.Literal['app.bsky.actor.defs#nux'] = Field(default='app.bsky.actor.defs#nux', alias='$type', frozen=True)


class VerificationPrefs(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`. Preferences for how verified accounts appear in the app."""

    hide_badges: t.Optional[bool] = False  #: Hide the blue check badges for verified accounts and trusted verifiers.

    py_type: t.Literal['app.bsky.actor.defs#verificationPrefs'] = Field(
        default='app.bsky.actor.defs#verificationPrefs', alias='$type', frozen=True
    )


class LiveEventPreferences(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`. Preferences for live events."""

    hidden_feed_ids: t.Optional[t.List[str]] = None  #: A list of feed IDs that the user has hidden from live events.
    hide_all_feeds: t.Optional[bool] = False  #: Whether to hide all feeds from live events.

    py_type: t.Literal['app.bsky.actor.defs#liveEventPreferences'] = Field(
        default='app.bsky.actor.defs#liveEventPreferences', alias='$type', frozen=True
    )


class PostInteractionSettingsPref(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`. Default post interaction settings for the account. These values should be applied as default values when creating new posts. These refs should mirror the threadgate and postgate records exactly."""

    postgate_embedding_rules: te.Annotated[
        t.Optional[t.List[unknown_union.OpenUnion['models.AppBskyFeedPostgate.DisableRule']]], Field(max_length=5)
    ] = None  #: Matches postgate record. List of rules defining who can embed this users posts. If value is an empty array or is undefined, no particular rules apply and anyone can embed.
    threadgate_allow_rules: te.Annotated[
        t.Optional[
            t.List[
                unknown_union.OpenUnion[
                    t.Union[
                        'models.AppBskyFeedThreadgate.MentionRule',
                        'models.AppBskyFeedThreadgate.FollowerRule',
                        'models.AppBskyFeedThreadgate.FollowingRule',
                        'models.AppBskyFeedThreadgate.ListRule',
                    ]
                ]
            ]
        ],
        Field(max_length=5),
    ] = None  #: Matches threadgate record. List of rules defining who can reply to this users posts. If value is an empty array, no one can reply. If value is undefined, anyone can reply.

    py_type: t.Literal['app.bsky.actor.defs#postInteractionSettingsPref'] = Field(
        default='app.bsky.actor.defs#postInteractionSettingsPref', alias='$type', frozen=True
    )


class StatusView(base.ModelBase):
    """Definition model for :obj:`app.bsky.actor.defs`."""

    record: 'UnknownType'  #: Record.
    status: t.Union['models.AppBskyActorStatus.Live', str]  #: The status for the account.
    cid: t.Optional[string_formats.Cid] = None  #: Cid.
    embed: t.Optional[unknown_union.OpenUnion['models.AppBskyEmbedExternal.View']] = (
        None  #: An optional embed associated with the status.
    )
    expires_at: t.Optional[string_formats.DateTime] = (
        None  #: The date when this status will expire. The application might choose to no longer return the status after expiration.
    )
    is_active: t.Optional[bool] = (
        None  #: True if the status is not expired, false if it is expired. Only present if expiration was set.
    )
    is_disabled: t.Optional[bool] = (
        None  #: True if the user's go-live access has been disabled by a moderator, false otherwise.
    )
    labels: t.Optional[t.List['models.ComAtprotoLabelDefs.Label']] = None  #: Labels.
    uri: t.Optional[string_formats.AtUri] = None  #: Uri.

    py_type: t.Literal['app.bsky.actor.defs#statusView'] = Field(
        default='app.bsky.actor.defs#statusView', alias='$type', frozen=True
    )
