import typing as t

from atproto_client.models import type_conversion as type_conversion
from atproto_client.models.models_loader import make_lazy_accessors

if t.TYPE_CHECKING:
    from atproto_client.models.app.bsky.actor import (
        content_visibility_declaration as AppBskyActorContentVisibilityDeclaration,
    )
    from atproto_client.models.app.bsky.actor import defs as AppBskyActorDefs
    from atproto_client.models.app.bsky.actor import get_preferences as AppBskyActorGetPreferences
    from atproto_client.models.app.bsky.actor import get_profile as AppBskyActorGetProfile
    from atproto_client.models.app.bsky.actor import get_profiles as AppBskyActorGetProfiles
    from atproto_client.models.app.bsky.actor import get_suggestions as AppBskyActorGetSuggestions
    from atproto_client.models.app.bsky.actor import link as AppBskyActorLink
    from atproto_client.models.app.bsky.actor import profile as AppBskyActorProfile
    from atproto_client.models.app.bsky.actor import put_preferences as AppBskyActorPutPreferences
    from atproto_client.models.app.bsky.actor import search_actors as AppBskyActorSearchActors
    from atproto_client.models.app.bsky.actor import search_actors_typeahead as AppBskyActorSearchActorsTypeahead
    from atproto_client.models.app.bsky.actor import status as AppBskyActorStatus
    from atproto_client.models.app.bsky.ageassurance import begin as AppBskyAgeassuranceBegin
    from atproto_client.models.app.bsky.ageassurance import defs as AppBskyAgeassuranceDefs
    from atproto_client.models.app.bsky.ageassurance import get_config as AppBskyAgeassuranceGetConfig
    from atproto_client.models.app.bsky.ageassurance import get_state as AppBskyAgeassuranceGetState
    from atproto_client.models.app.bsky.bookmark import create_bookmark as AppBskyBookmarkCreateBookmark
    from atproto_client.models.app.bsky.bookmark import defs as AppBskyBookmarkDefs
    from atproto_client.models.app.bsky.bookmark import delete_bookmark as AppBskyBookmarkDeleteBookmark
    from atproto_client.models.app.bsky.bookmark import get_bookmarks as AppBskyBookmarkGetBookmarks
    from atproto_client.models.app.bsky.contact import defs as AppBskyContactDefs
    from atproto_client.models.app.bsky.contact import dismiss_match as AppBskyContactDismissMatch
    from atproto_client.models.app.bsky.contact import get_matches as AppBskyContactGetMatches
    from atproto_client.models.app.bsky.contact import get_sync_status as AppBskyContactGetSyncStatus
    from atproto_client.models.app.bsky.contact import import_contacts as AppBskyContactImportContacts
    from atproto_client.models.app.bsky.contact import remove_data as AppBskyContactRemoveData
    from atproto_client.models.app.bsky.contact import send_notification as AppBskyContactSendNotification
    from atproto_client.models.app.bsky.contact import start_phone_verification as AppBskyContactStartPhoneVerification
    from atproto_client.models.app.bsky.contact import verify_phone as AppBskyContactVerifyPhone
    from atproto_client.models.app.bsky.draft import create_draft as AppBskyDraftCreateDraft
    from atproto_client.models.app.bsky.draft import defs as AppBskyDraftDefs
    from atproto_client.models.app.bsky.draft import delete_draft as AppBskyDraftDeleteDraft
    from atproto_client.models.app.bsky.draft import get_drafts as AppBskyDraftGetDrafts
    from atproto_client.models.app.bsky.draft import update_draft as AppBskyDraftUpdateDraft
    from atproto_client.models.app.bsky.embed import defs as AppBskyEmbedDefs
    from atproto_client.models.app.bsky.embed import external as AppBskyEmbedExternal
    from atproto_client.models.app.bsky.embed import gallery as AppBskyEmbedGallery
    from atproto_client.models.app.bsky.embed import get_embed_external_view as AppBskyEmbedGetEmbedExternalView
    from atproto_client.models.app.bsky.embed import images as AppBskyEmbedImages
    from atproto_client.models.app.bsky.embed import record as AppBskyEmbedRecord
    from atproto_client.models.app.bsky.embed import record_with_media as AppBskyEmbedRecordWithMedia
    from atproto_client.models.app.bsky.embed import video as AppBskyEmbedVideo
    from atproto_client.models.app.bsky.feed import defs as AppBskyFeedDefs
    from atproto_client.models.app.bsky.feed import describe_feed_generator as AppBskyFeedDescribeFeedGenerator
    from atproto_client.models.app.bsky.feed import generator as AppBskyFeedGenerator
    from atproto_client.models.app.bsky.feed import get_actor_feeds as AppBskyFeedGetActorFeeds
    from atproto_client.models.app.bsky.feed import get_actor_likes as AppBskyFeedGetActorLikes
    from atproto_client.models.app.bsky.feed import get_author_feed as AppBskyFeedGetAuthorFeed
    from atproto_client.models.app.bsky.feed import get_feed as AppBskyFeedGetFeed
    from atproto_client.models.app.bsky.feed import get_feed_generator as AppBskyFeedGetFeedGenerator
    from atproto_client.models.app.bsky.feed import get_feed_generators as AppBskyFeedGetFeedGenerators
    from atproto_client.models.app.bsky.feed import get_feed_skeleton as AppBskyFeedGetFeedSkeleton
    from atproto_client.models.app.bsky.feed import get_likes as AppBskyFeedGetLikes
    from atproto_client.models.app.bsky.feed import get_list_feed as AppBskyFeedGetListFeed
    from atproto_client.models.app.bsky.feed import get_post_thread as AppBskyFeedGetPostThread
    from atproto_client.models.app.bsky.feed import get_post_versions as AppBskyFeedGetPostVersions
    from atproto_client.models.app.bsky.feed import get_posts as AppBskyFeedGetPosts
    from atproto_client.models.app.bsky.feed import get_quotes as AppBskyFeedGetQuotes
    from atproto_client.models.app.bsky.feed import get_reposted_by as AppBskyFeedGetRepostedBy
    from atproto_client.models.app.bsky.feed import get_suggested_feeds as AppBskyFeedGetSuggestedFeeds
    from atproto_client.models.app.bsky.feed import get_timeline as AppBskyFeedGetTimeline
    from atproto_client.models.app.bsky.feed import like as AppBskyFeedLike
    from atproto_client.models.app.bsky.feed import post as AppBskyFeedPost
    from atproto_client.models.app.bsky.feed import postgate as AppBskyFeedPostgate
    from atproto_client.models.app.bsky.feed import repost as AppBskyFeedRepost
    from atproto_client.models.app.bsky.feed import search_posts as AppBskyFeedSearchPosts
    from atproto_client.models.app.bsky.feed import search_posts_v2 as AppBskyFeedSearchPostsV2
    from atproto_client.models.app.bsky.feed import search_topics as AppBskyFeedSearchTopics
    from atproto_client.models.app.bsky.feed import send_interactions as AppBskyFeedSendInteractions
    from atproto_client.models.app.bsky.feed import threadgate as AppBskyFeedThreadgate
    from atproto_client.models.app.bsky.graph import block as AppBskyGraphBlock
    from atproto_client.models.app.bsky.graph import defs as AppBskyGraphDefs
    from atproto_client.models.app.bsky.graph import follow as AppBskyGraphFollow
    from atproto_client.models.app.bsky.graph import get_actor_starter_packs as AppBskyGraphGetActorStarterPacks
    from atproto_client.models.app.bsky.graph import get_blocks as AppBskyGraphGetBlocks
    from atproto_client.models.app.bsky.graph import get_followers as AppBskyGraphGetFollowers
    from atproto_client.models.app.bsky.graph import get_follows as AppBskyGraphGetFollows
    from atproto_client.models.app.bsky.graph import get_known_followers as AppBskyGraphGetKnownFollowers
    from atproto_client.models.app.bsky.graph import get_list as AppBskyGraphGetList
    from atproto_client.models.app.bsky.graph import get_list_blocks as AppBskyGraphGetListBlocks
    from atproto_client.models.app.bsky.graph import get_list_mutes as AppBskyGraphGetListMutes
    from atproto_client.models.app.bsky.graph import get_lists as AppBskyGraphGetLists
    from atproto_client.models.app.bsky.graph import get_lists_with_membership as AppBskyGraphGetListsWithMembership
    from atproto_client.models.app.bsky.graph import get_mutes as AppBskyGraphGetMutes
    from atproto_client.models.app.bsky.graph import get_relationships as AppBskyGraphGetRelationships
    from atproto_client.models.app.bsky.graph import get_starter_pack as AppBskyGraphGetStarterPack
    from atproto_client.models.app.bsky.graph import get_starter_packs as AppBskyGraphGetStarterPacks
    from atproto_client.models.app.bsky.graph import (
        get_starter_packs_with_membership as AppBskyGraphGetStarterPacksWithMembership,
    )
    from atproto_client.models.app.bsky.graph import (
        get_suggested_follows_by_actor as AppBskyGraphGetSuggestedFollowsByActor,
    )
    from atproto_client.models.app.bsky.graph import list as AppBskyGraphList
    from atproto_client.models.app.bsky.graph import listblock as AppBskyGraphListblock
    from atproto_client.models.app.bsky.graph import listitem as AppBskyGraphListitem
    from atproto_client.models.app.bsky.graph import mute_actor as AppBskyGraphMuteActor
    from atproto_client.models.app.bsky.graph import mute_actor_list as AppBskyGraphMuteActorList
    from atproto_client.models.app.bsky.graph import mute_thread as AppBskyGraphMuteThread
    from atproto_client.models.app.bsky.graph import referencelistoptout as AppBskyGraphReferencelistoptout
    from atproto_client.models.app.bsky.graph import search_starter_packs as AppBskyGraphSearchStarterPacks
    from atproto_client.models.app.bsky.graph import search_starter_packs_v2 as AppBskyGraphSearchStarterPacksV2
    from atproto_client.models.app.bsky.graph import starterpack as AppBskyGraphStarterpack
    from atproto_client.models.app.bsky.graph import unmute_actor as AppBskyGraphUnmuteActor
    from atproto_client.models.app.bsky.graph import unmute_actor_list as AppBskyGraphUnmuteActorList
    from atproto_client.models.app.bsky.graph import unmute_thread as AppBskyGraphUnmuteThread
    from atproto_client.models.app.bsky.graph import verification as AppBskyGraphVerification
    from atproto_client.models.app.bsky.labeler import defs as AppBskyLabelerDefs
    from atproto_client.models.app.bsky.labeler import get_services as AppBskyLabelerGetServices
    from atproto_client.models.app.bsky.labeler import service as AppBskyLabelerService
    from atproto_client.models.app.bsky.notification import declaration as AppBskyNotificationDeclaration
    from atproto_client.models.app.bsky.notification import defs as AppBskyNotificationDefs
    from atproto_client.models.app.bsky.notification import (
        get_grouped_notifications as AppBskyNotificationGetGroupedNotifications,
    )
    from atproto_client.models.app.bsky.notification import get_preferences as AppBskyNotificationGetPreferences
    from atproto_client.models.app.bsky.notification import get_unread_count as AppBskyNotificationGetUnreadCount
    from atproto_client.models.app.bsky.notification import (
        list_activity_subscriptions as AppBskyNotificationListActivitySubscriptions,
    )
    from atproto_client.models.app.bsky.notification import list_notifications as AppBskyNotificationListNotifications
    from atproto_client.models.app.bsky.notification import (
        put_activity_subscription as AppBskyNotificationPutActivitySubscription,
    )
    from atproto_client.models.app.bsky.notification import put_preferences as AppBskyNotificationPutPreferences
    from atproto_client.models.app.bsky.notification import put_preferences_v2 as AppBskyNotificationPutPreferencesV2
    from atproto_client.models.app.bsky.notification import register_push as AppBskyNotificationRegisterPush
    from atproto_client.models.app.bsky.notification import unregister_push as AppBskyNotificationUnregisterPush
    from atproto_client.models.app.bsky.notification import update_seen as AppBskyNotificationUpdateSeen
    from atproto_client.models.app.bsky.richtext import facet as AppBskyRichtextFacet
    from atproto_client.models.app.bsky.unspecced import defs as AppBskyUnspeccedDefs
    from atproto_client.models.app.bsky.unspecced import get_age_assurance_state as AppBskyUnspeccedGetAgeAssuranceState
    from atproto_client.models.app.bsky.unspecced import (
        get_atmosphere_activity_recommendations as AppBskyUnspeccedGetAtmosphereActivityRecommendations,
    )
    from atproto_client.models.app.bsky.unspecced import get_atmosphere_apps as AppBskyUnspeccedGetAtmosphereApps
    from atproto_client.models.app.bsky.unspecced import (
        get_atmosphere_explore_article_recommendations as AppBskyUnspeccedGetAtmosphereExploreArticleRecommendations,
    )
    from atproto_client.models.app.bsky.unspecced import (
        get_atmosphere_explore_gallery_recommendations as AppBskyUnspeccedGetAtmosphereExploreGalleryRecommendations,
    )
    from atproto_client.models.app.bsky.unspecced import (
        get_atmosphere_explore_publication_recommendations as AppBskyUnspeccedGetAtmosphereExplorePublicationRecommendations,
    )
    from atproto_client.models.app.bsky.unspecced import (
        get_atmosphere_explore_tab as AppBskyUnspeccedGetAtmosphereExploreTab,
    )
    from atproto_client.models.app.bsky.unspecced import (
        get_atmosphere_recommendations as AppBskyUnspeccedGetAtmosphereRecommendations,
    )
    from atproto_client.models.app.bsky.unspecced import (
        get_atmosphere_recommended_activity as AppBskyUnspeccedGetAtmosphereRecommendedActivity,
    )
    from atproto_client.models.app.bsky.unspecced import (
        get_atmosphere_record_view as AppBskyUnspeccedGetAtmosphereRecordView,
    )
    from atproto_client.models.app.bsky.unspecced import (
        get_atmosphere_record_views as AppBskyUnspeccedGetAtmosphereRecordViews,
    )
    from atproto_client.models.app.bsky.unspecced import (
        get_atmosphere_timeline_v2 as AppBskyUnspeccedGetAtmosphereTimelineV2,
    )
    from atproto_client.models.app.bsky.unspecced import get_config as AppBskyUnspeccedGetConfig
    from atproto_client.models.app.bsky.unspecced import (
        get_onboarding_suggested_starter_packs as AppBskyUnspeccedGetOnboardingSuggestedStarterPacks,
    )
    from atproto_client.models.app.bsky.unspecced import (
        get_onboarding_suggested_starter_packs_skeleton as AppBskyUnspeccedGetOnboardingSuggestedStarterPacksSkeleton,
    )
    from atproto_client.models.app.bsky.unspecced import (
        get_onboarding_suggested_users_skeleton as AppBskyUnspeccedGetOnboardingSuggestedUsersSkeleton,
    )
    from atproto_client.models.app.bsky.unspecced import (
        get_popular_feed_generators as AppBskyUnspeccedGetPopularFeedGenerators,
    )
    from atproto_client.models.app.bsky.unspecced import (
        get_post_thread_other_v2 as AppBskyUnspeccedGetPostThreadOtherV2,
    )
    from atproto_client.models.app.bsky.unspecced import get_post_thread_v2 as AppBskyUnspeccedGetPostThreadV2
    from atproto_client.models.app.bsky.unspecced import get_suggested_feeds as AppBskyUnspeccedGetSuggestedFeeds
    from atproto_client.models.app.bsky.unspecced import (
        get_suggested_feeds_skeleton as AppBskyUnspeccedGetSuggestedFeedsSkeleton,
    )
    from atproto_client.models.app.bsky.unspecced import (
        get_suggested_onboarding_users as AppBskyUnspeccedGetSuggestedOnboardingUsers,
    )
    from atproto_client.models.app.bsky.unspecced import (
        get_suggested_starter_packs as AppBskyUnspeccedGetSuggestedStarterPacks,
    )
    from atproto_client.models.app.bsky.unspecced import (
        get_suggested_starter_packs_skeleton as AppBskyUnspeccedGetSuggestedStarterPacksSkeleton,
    )
    from atproto_client.models.app.bsky.unspecced import get_suggested_users as AppBskyUnspeccedGetSuggestedUsers
    from atproto_client.models.app.bsky.unspecced import (
        get_suggested_users_for_discover as AppBskyUnspeccedGetSuggestedUsersForDiscover,
    )
    from atproto_client.models.app.bsky.unspecced import (
        get_suggested_users_for_discover_skeleton as AppBskyUnspeccedGetSuggestedUsersForDiscoverSkeleton,
    )
    from atproto_client.models.app.bsky.unspecced import (
        get_suggested_users_for_explore as AppBskyUnspeccedGetSuggestedUsersForExplore,
    )
    from atproto_client.models.app.bsky.unspecced import (
        get_suggested_users_for_explore_skeleton as AppBskyUnspeccedGetSuggestedUsersForExploreSkeleton,
    )
    from atproto_client.models.app.bsky.unspecced import (
        get_suggested_users_for_see_more as AppBskyUnspeccedGetSuggestedUsersForSeeMore,
    )
    from atproto_client.models.app.bsky.unspecced import (
        get_suggested_users_for_see_more_skeleton as AppBskyUnspeccedGetSuggestedUsersForSeeMoreSkeleton,
    )
    from atproto_client.models.app.bsky.unspecced import (
        get_suggested_users_skeleton as AppBskyUnspeccedGetSuggestedUsersSkeleton,
    )
    from atproto_client.models.app.bsky.unspecced import (
        get_suggestions_skeleton as AppBskyUnspeccedGetSuggestionsSkeleton,
    )
    from atproto_client.models.app.bsky.unspecced import get_tagged_suggestions as AppBskyUnspeccedGetTaggedSuggestions
    from atproto_client.models.app.bsky.unspecced import get_trending_topics as AppBskyUnspeccedGetTrendingTopics
    from atproto_client.models.app.bsky.unspecced import get_trends as AppBskyUnspeccedGetTrends
    from atproto_client.models.app.bsky.unspecced import get_trends_skeleton as AppBskyUnspeccedGetTrendsSkeleton
    from atproto_client.models.app.bsky.unspecced import init_age_assurance as AppBskyUnspeccedInitAgeAssurance
    from atproto_client.models.app.bsky.unspecced import search_actors_skeleton as AppBskyUnspeccedSearchActorsSkeleton
    from atproto_client.models.app.bsky.unspecced import search_posts_skeleton as AppBskyUnspeccedSearchPostsSkeleton
    from atproto_client.models.app.bsky.unspecced import (
        search_starter_packs_skeleton as AppBskyUnspeccedSearchStarterPacksSkeleton,
    )
    from atproto_client.models.app.bsky.video import abort_upload as AppBskyVideoAbortUpload
    from atproto_client.models.app.bsky.video import defs as AppBskyVideoDefs
    from atproto_client.models.app.bsky.video import finish_upload as AppBskyVideoFinishUpload
    from atproto_client.models.app.bsky.video import get_job_status as AppBskyVideoGetJobStatus
    from atproto_client.models.app.bsky.video import get_upload_limits as AppBskyVideoGetUploadLimits
    from atproto_client.models.app.bsky.video import get_upload_status as AppBskyVideoGetUploadStatus
    from atproto_client.models.app.bsky.video import start_upload as AppBskyVideoStartUpload
    from atproto_client.models.app.bsky.video import upload_part as AppBskyVideoUploadPart
    from atproto_client.models.app.bsky.video import upload_video as AppBskyVideoUploadVideo
    from atproto_client.models.chat.bsky.actor import declaration as ChatBskyActorDeclaration
    from atproto_client.models.chat.bsky.actor import defs as ChatBskyActorDefs
    from atproto_client.models.chat.bsky.actor import delete_account as ChatBskyActorDeleteAccount
    from atproto_client.models.chat.bsky.actor import export_account_data as ChatBskyActorExportAccountData
    from atproto_client.models.chat.bsky.actor import get_status as ChatBskyActorGetStatus
    from atproto_client.models.chat.bsky.convo import accept_convo as ChatBskyConvoAcceptConvo
    from atproto_client.models.chat.bsky.convo import add_reaction as ChatBskyConvoAddReaction
    from atproto_client.models.chat.bsky.convo import defs as ChatBskyConvoDefs
    from atproto_client.models.chat.bsky.convo import delete_message_for_self as ChatBskyConvoDeleteMessageForSelf
    from atproto_client.models.chat.bsky.convo import get_convo as ChatBskyConvoGetConvo
    from atproto_client.models.chat.bsky.convo import get_convo_availability as ChatBskyConvoGetConvoAvailability
    from atproto_client.models.chat.bsky.convo import get_convo_for_members as ChatBskyConvoGetConvoForMembers
    from atproto_client.models.chat.bsky.convo import get_convo_members as ChatBskyConvoGetConvoMembers
    from atproto_client.models.chat.bsky.convo import get_log as ChatBskyConvoGetLog
    from atproto_client.models.chat.bsky.convo import get_messages as ChatBskyConvoGetMessages
    from atproto_client.models.chat.bsky.convo import get_unread_counts as ChatBskyConvoGetUnreadCounts
    from atproto_client.models.chat.bsky.convo import leave_convo as ChatBskyConvoLeaveConvo
    from atproto_client.models.chat.bsky.convo import list_convo_requests as ChatBskyConvoListConvoRequests
    from atproto_client.models.chat.bsky.convo import list_convos as ChatBskyConvoListConvos
    from atproto_client.models.chat.bsky.convo import lock_convo as ChatBskyConvoLockConvo
    from atproto_client.models.chat.bsky.convo import mute_convo as ChatBskyConvoMuteConvo
    from atproto_client.models.chat.bsky.convo import remove_reaction as ChatBskyConvoRemoveReaction
    from atproto_client.models.chat.bsky.convo import send_message as ChatBskyConvoSendMessage
    from atproto_client.models.chat.bsky.convo import send_message_batch as ChatBskyConvoSendMessageBatch
    from atproto_client.models.chat.bsky.convo import unlock_convo as ChatBskyConvoUnlockConvo
    from atproto_client.models.chat.bsky.convo import unmute_convo as ChatBskyConvoUnmuteConvo
    from atproto_client.models.chat.bsky.convo import update_all_read as ChatBskyConvoUpdateAllRead
    from atproto_client.models.chat.bsky.convo import update_read as ChatBskyConvoUpdateRead
    from atproto_client.models.chat.bsky.embed import join_link as ChatBskyEmbedJoinLink
    from atproto_client.models.chat.bsky.group import add_members as ChatBskyGroupAddMembers
    from atproto_client.models.chat.bsky.group import approve_join_request as ChatBskyGroupApproveJoinRequest
    from atproto_client.models.chat.bsky.group import create_group as ChatBskyGroupCreateGroup
    from atproto_client.models.chat.bsky.group import create_join_link as ChatBskyGroupCreateJoinLink
    from atproto_client.models.chat.bsky.group import defs as ChatBskyGroupDefs
    from atproto_client.models.chat.bsky.group import disable_join_link as ChatBskyGroupDisableJoinLink
    from atproto_client.models.chat.bsky.group import edit_group as ChatBskyGroupEditGroup
    from atproto_client.models.chat.bsky.group import edit_join_link as ChatBskyGroupEditJoinLink
    from atproto_client.models.chat.bsky.group import enable_join_link as ChatBskyGroupEnableJoinLink
    from atproto_client.models.chat.bsky.group import get_join_link_previews as ChatBskyGroupGetJoinLinkPreviews
    from atproto_client.models.chat.bsky.group import list_join_requests as ChatBskyGroupListJoinRequests
    from atproto_client.models.chat.bsky.group import list_mutual_groups as ChatBskyGroupListMutualGroups
    from atproto_client.models.chat.bsky.group import reject_join_request as ChatBskyGroupRejectJoinRequest
    from atproto_client.models.chat.bsky.group import remove_members as ChatBskyGroupRemoveMembers
    from atproto_client.models.chat.bsky.group import request_join as ChatBskyGroupRequestJoin
    from atproto_client.models.chat.bsky.group import update_join_requests_read as ChatBskyGroupUpdateJoinRequestsRead
    from atproto_client.models.chat.bsky.group import withdraw_join_request as ChatBskyGroupWithdrawJoinRequest
    from atproto_client.models.chat.bsky.moderation import defs as ChatBskyModerationDefs
    from atproto_client.models.chat.bsky.moderation import get_actor_metadata as ChatBskyModerationGetActorMetadata
    from atproto_client.models.chat.bsky.moderation import get_convo as ChatBskyModerationGetConvo
    from atproto_client.models.chat.bsky.moderation import get_convo_members as ChatBskyModerationGetConvoMembers
    from atproto_client.models.chat.bsky.moderation import get_convos as ChatBskyModerationGetConvos
    from atproto_client.models.chat.bsky.moderation import get_message_context as ChatBskyModerationGetMessageContext
    from atproto_client.models.chat.bsky.moderation import subscribe_mod_events as ChatBskyModerationSubscribeModEvents
    from atproto_client.models.chat.bsky.moderation import update_actor_access as ChatBskyModerationUpdateActorAccess
    from atproto_client.models.chat.bsky.notification import defs as ChatBskyNotificationDefs
    from atproto_client.models.chat.bsky.notification import get_preferences as ChatBskyNotificationGetPreferences
    from atproto_client.models.chat.bsky.notification import put_preferences as ChatBskyNotificationPutPreferences
    from atproto_client.models.com.atproto.admin import defs as ComAtprotoAdminDefs
    from atproto_client.models.com.atproto.admin import delete_account as ComAtprotoAdminDeleteAccount
    from atproto_client.models.com.atproto.admin import disable_account_invites as ComAtprotoAdminDisableAccountInvites
    from atproto_client.models.com.atproto.admin import disable_invite_codes as ComAtprotoAdminDisableInviteCodes
    from atproto_client.models.com.atproto.admin import enable_account_invites as ComAtprotoAdminEnableAccountInvites
    from atproto_client.models.com.atproto.admin import get_account_info as ComAtprotoAdminGetAccountInfo
    from atproto_client.models.com.atproto.admin import get_account_infos as ComAtprotoAdminGetAccountInfos
    from atproto_client.models.com.atproto.admin import get_invite_codes as ComAtprotoAdminGetInviteCodes
    from atproto_client.models.com.atproto.admin import get_subject_status as ComAtprotoAdminGetSubjectStatus
    from atproto_client.models.com.atproto.admin import search_accounts as ComAtprotoAdminSearchAccounts
    from atproto_client.models.com.atproto.admin import send_email as ComAtprotoAdminSendEmail
    from atproto_client.models.com.atproto.admin import update_account_email as ComAtprotoAdminUpdateAccountEmail
    from atproto_client.models.com.atproto.admin import update_account_handle as ComAtprotoAdminUpdateAccountHandle
    from atproto_client.models.com.atproto.admin import update_account_password as ComAtprotoAdminUpdateAccountPassword
    from atproto_client.models.com.atproto.admin import (
        update_account_signing_key as ComAtprotoAdminUpdateAccountSigningKey,
    )
    from atproto_client.models.com.atproto.admin import update_subject_status as ComAtprotoAdminUpdateSubjectStatus
    from atproto_client.models.com.atproto.identity import defs as ComAtprotoIdentityDefs
    from atproto_client.models.com.atproto.identity import (
        get_recommended_did_credentials as ComAtprotoIdentityGetRecommendedDidCredentials,
    )
    from atproto_client.models.com.atproto.identity import refresh_identity as ComAtprotoIdentityRefreshIdentity
    from atproto_client.models.com.atproto.identity import (
        request_plc_operation_signature as ComAtprotoIdentityRequestPlcOperationSignature,
    )
    from atproto_client.models.com.atproto.identity import resolve_did as ComAtprotoIdentityResolveDid
    from atproto_client.models.com.atproto.identity import resolve_handle as ComAtprotoIdentityResolveHandle
    from atproto_client.models.com.atproto.identity import resolve_identity as ComAtprotoIdentityResolveIdentity
    from atproto_client.models.com.atproto.identity import sign_plc_operation as ComAtprotoIdentitySignPlcOperation
    from atproto_client.models.com.atproto.identity import submit_plc_operation as ComAtprotoIdentitySubmitPlcOperation
    from atproto_client.models.com.atproto.identity import update_handle as ComAtprotoIdentityUpdateHandle
    from atproto_client.models.com.atproto.label import defs as ComAtprotoLabelDefs
    from atproto_client.models.com.atproto.label import query_labels as ComAtprotoLabelQueryLabels
    from atproto_client.models.com.atproto.label import record as ComAtprotoLabelRecord
    from atproto_client.models.com.atproto.label import subscribe_labels as ComAtprotoLabelSubscribeLabels
    from atproto_client.models.com.atproto.lexicon import resolve_lexicon as ComAtprotoLexiconResolveLexicon
    from atproto_client.models.com.atproto.lexicon import schema as ComAtprotoLexiconSchema
    from atproto_client.models.com.atproto.managedspace import check_access as ComAtprotoManagedspaceCheckAccess
    from atproto_client.models.com.atproto.managedspace import policy as ComAtprotoManagedspacePolicy
    from atproto_client.models.com.atproto.memberspace import defs as ComAtprotoMemberspaceDefs
    from atproto_client.models.com.atproto.memberspace import list_members as ComAtprotoMemberspaceListMembers
    from atproto_client.models.com.atproto.memberspace import member as ComAtprotoMemberspaceMember
    from atproto_client.models.com.atproto.memberspace import policy as ComAtprotoMemberspacePolicy
    from atproto_client.models.com.atproto.memberspace import put_members as ComAtprotoMemberspacePutMembers
    from atproto_client.models.com.atproto.memberspace import remove_members as ComAtprotoMemberspaceRemoveMembers
    from atproto_client.models.com.atproto.moderation import create_report as ComAtprotoModerationCreateReport
    from atproto_client.models.com.atproto.moderation import defs as ComAtprotoModerationDefs
    from atproto_client.models.com.atproto.personalspace import policy as ComAtprotoPersonalspacePolicy
    from atproto_client.models.com.atproto.repo import apply_writes as ComAtprotoRepoApplyWrites
    from atproto_client.models.com.atproto.repo import create_record as ComAtprotoRepoCreateRecord
    from atproto_client.models.com.atproto.repo import defs as ComAtprotoRepoDefs
    from atproto_client.models.com.atproto.repo import delete_record as ComAtprotoRepoDeleteRecord
    from atproto_client.models.com.atproto.repo import describe_repo as ComAtprotoRepoDescribeRepo
    from atproto_client.models.com.atproto.repo import get_record as ComAtprotoRepoGetRecord
    from atproto_client.models.com.atproto.repo import import_repo as ComAtprotoRepoImportRepo
    from atproto_client.models.com.atproto.repo import list_missing_blobs as ComAtprotoRepoListMissingBlobs
    from atproto_client.models.com.atproto.repo import list_records as ComAtprotoRepoListRecords
    from atproto_client.models.com.atproto.repo import put_record as ComAtprotoRepoPutRecord
    from atproto_client.models.com.atproto.repo import strong_ref as ComAtprotoRepoStrongRef
    from atproto_client.models.com.atproto.repo import upload_blob as ComAtprotoRepoUploadBlob
    from atproto_client.models.com.atproto.server import activate_account as ComAtprotoServerActivateAccount
    from atproto_client.models.com.atproto.server import check_account_status as ComAtprotoServerCheckAccountStatus
    from atproto_client.models.com.atproto.server import confirm_email as ComAtprotoServerConfirmEmail
    from atproto_client.models.com.atproto.server import create_account as ComAtprotoServerCreateAccount
    from atproto_client.models.com.atproto.server import create_app_password as ComAtprotoServerCreateAppPassword
    from atproto_client.models.com.atproto.server import create_invite_code as ComAtprotoServerCreateInviteCode
    from atproto_client.models.com.atproto.server import create_invite_codes as ComAtprotoServerCreateInviteCodes
    from atproto_client.models.com.atproto.server import create_session as ComAtprotoServerCreateSession
    from atproto_client.models.com.atproto.server import deactivate_account as ComAtprotoServerDeactivateAccount
    from atproto_client.models.com.atproto.server import defs as ComAtprotoServerDefs
    from atproto_client.models.com.atproto.server import delete_account as ComAtprotoServerDeleteAccount
    from atproto_client.models.com.atproto.server import delete_session as ComAtprotoServerDeleteSession
    from atproto_client.models.com.atproto.server import describe_server as ComAtprotoServerDescribeServer
    from atproto_client.models.com.atproto.server import (
        get_account_invite_codes as ComAtprotoServerGetAccountInviteCodes,
    )
    from atproto_client.models.com.atproto.server import get_service_auth as ComAtprotoServerGetServiceAuth
    from atproto_client.models.com.atproto.server import get_session as ComAtprotoServerGetSession
    from atproto_client.models.com.atproto.server import list_app_passwords as ComAtprotoServerListAppPasswords
    from atproto_client.models.com.atproto.server import refresh_session as ComAtprotoServerRefreshSession
    from atproto_client.models.com.atproto.server import request_account_delete as ComAtprotoServerRequestAccountDelete
    from atproto_client.models.com.atproto.server import (
        request_email_confirmation as ComAtprotoServerRequestEmailConfirmation,
    )
    from atproto_client.models.com.atproto.server import request_email_update as ComAtprotoServerRequestEmailUpdate
    from atproto_client.models.com.atproto.server import request_password_reset as ComAtprotoServerRequestPasswordReset
    from atproto_client.models.com.atproto.server import reserve_kem_key as ComAtprotoServerReserveKemKey
    from atproto_client.models.com.atproto.server import reserve_signing_key as ComAtprotoServerReserveSigningKey
    from atproto_client.models.com.atproto.server import reset_password as ComAtprotoServerResetPassword
    from atproto_client.models.com.atproto.server import revoke_app_password as ComAtprotoServerRevokeAppPassword
    from atproto_client.models.com.atproto.server import update_email as ComAtprotoServerUpdateEmail
    from atproto_client.models.com.atproto.space import apply_writes as ComAtprotoSpaceApplyWrites
    from atproto_client.models.com.atproto.space import authorize_space_sync as ComAtprotoSpaceAuthorizeSpaceSync
    from atproto_client.models.com.atproto.space import clear_records as ComAtprotoSpaceClearRecords
    from atproto_client.models.com.atproto.space import confirm_registration as ComAtprotoSpaceConfirmRegistration
    from atproto_client.models.com.atproto.space import create_record as ComAtprotoSpaceCreateRecord
    from atproto_client.models.com.atproto.space import create_space as ComAtprotoSpaceCreateSpace
    from atproto_client.models.com.atproto.space import defs as ComAtprotoSpaceDefs
    from atproto_client.models.com.atproto.space import delete_record as ComAtprotoSpaceDeleteRecord
    from atproto_client.models.com.atproto.space import delete_space as ComAtprotoSpaceDeleteSpace
    from atproto_client.models.com.atproto.space import export_space_meta as ComAtprotoSpaceExportSpaceMeta
    from atproto_client.models.com.atproto.space import get_blob as ComAtprotoSpaceGetBlob
    from atproto_client.models.com.atproto.space import get_delegation_token as ComAtprotoSpaceGetDelegationToken
    from atproto_client.models.com.atproto.space import get_latest_commit as ComAtprotoSpaceGetLatestCommit
    from atproto_client.models.com.atproto.space import get_record as ComAtprotoSpaceGetRecord
    from atproto_client.models.com.atproto.space import get_repo as ComAtprotoSpaceGetRepo
    from atproto_client.models.com.atproto.space import get_space as ComAtprotoSpaceGetSpace
    from atproto_client.models.com.atproto.space import import_repo as ComAtprotoSpaceImportRepo
    from atproto_client.models.com.atproto.space import import_space_meta as ComAtprotoSpaceImportSpaceMeta
    from atproto_client.models.com.atproto.space import list_blobs as ComAtprotoSpaceListBlobs
    from atproto_client.models.com.atproto.space import list_records as ComAtprotoSpaceListRecords
    from atproto_client.models.com.atproto.space import list_repo_ops as ComAtprotoSpaceListRepoOps
    from atproto_client.models.com.atproto.space import list_spaces as ComAtprotoSpaceListSpaces
    from atproto_client.models.com.atproto.space import list_writers as ComAtprotoSpaceListWriters
    from atproto_client.models.com.atproto.space import (
        notify_credentials_revoked as ComAtprotoSpaceNotifyCredentialsRevoked,
    )
    from atproto_client.models.com.atproto.space import notify_repo_update as ComAtprotoSpaceNotifyRepoUpdate
    from atproto_client.models.com.atproto.space import notify_space_update as ComAtprotoSpaceNotifySpaceUpdate
    from atproto_client.models.com.atproto.space import policy as ComAtprotoSpacePolicy
    from atproto_client.models.com.atproto.space import put_record as ComAtprotoSpacePutRecord
    from atproto_client.models.com.atproto.space import remove_writer as ComAtprotoSpaceRemoveWriter
    from atproto_client.models.com.atproto.space import update_space as ComAtprotoSpaceUpdateSpace
    from atproto_client.models.com.atproto.sync import defs as ComAtprotoSyncDefs
    from atproto_client.models.com.atproto.sync import get_blob as ComAtprotoSyncGetBlob
    from atproto_client.models.com.atproto.sync import get_blocks as ComAtprotoSyncGetBlocks
    from atproto_client.models.com.atproto.sync import get_checkout as ComAtprotoSyncGetCheckout
    from atproto_client.models.com.atproto.sync import get_head as ComAtprotoSyncGetHead
    from atproto_client.models.com.atproto.sync import get_host_status as ComAtprotoSyncGetHostStatus
    from atproto_client.models.com.atproto.sync import get_latest_commit as ComAtprotoSyncGetLatestCommit
    from atproto_client.models.com.atproto.sync import get_record as ComAtprotoSyncGetRecord
    from atproto_client.models.com.atproto.sync import get_repo as ComAtprotoSyncGetRepo
    from atproto_client.models.com.atproto.sync import get_repo_status as ComAtprotoSyncGetRepoStatus
    from atproto_client.models.com.atproto.sync import list_blobs as ComAtprotoSyncListBlobs
    from atproto_client.models.com.atproto.sync import list_hosts as ComAtprotoSyncListHosts
    from atproto_client.models.com.atproto.sync import list_repos as ComAtprotoSyncListRepos
    from atproto_client.models.com.atproto.sync import list_repos_by_collection as ComAtprotoSyncListReposByCollection
    from atproto_client.models.com.atproto.sync import notify_of_update as ComAtprotoSyncNotifyOfUpdate
    from atproto_client.models.com.atproto.sync import request_crawl as ComAtprotoSyncRequestCrawl
    from atproto_client.models.com.atproto.sync import subscribe_repos as ComAtprotoSyncSubscribeRepos
    from atproto_client.models.com.atproto.temp import add_reserved_handle as ComAtprotoTempAddReservedHandle
    from atproto_client.models.com.atproto.temp import (
        check_handle_availability as ComAtprotoTempCheckHandleAvailability,
    )
    from atproto_client.models.com.atproto.temp import check_signup_queue as ComAtprotoTempCheckSignupQueue
    from atproto_client.models.com.atproto.temp import dereference_scope as ComAtprotoTempDereferenceScope
    from atproto_client.models.com.atproto.temp import fetch_labels as ComAtprotoTempFetchLabels
    from atproto_client.models.com.atproto.temp import (
        request_phone_verification as ComAtprotoTempRequestPhoneVerification,
    )
    from atproto_client.models.com.atproto.temp import (
        revoke_account_credentials as ComAtprotoTempRevokeAccountCredentials,
    )
    from atproto_client.models.com.germnetwork import declaration as ComGermnetworkDeclaration
    from atproto_client.models.internal.bsky.actor import get_profiles as InternalBskyActorGetProfiles
    from atproto_client.models.internal.bsky.contact import send_notification as InternalBskyContactSendNotification
    from atproto_client.models.internal.bsky.feed import get_author_feed as InternalBskyFeedGetAuthorFeed
    from atproto_client.models.internal.bsky.feed import get_post_thread as InternalBskyFeedGetPostThread
    from atproto_client.models.internal.bsky.feed import get_posts as InternalBskyFeedGetPosts
    from atproto_client.models.internal.bsky.feed import get_quotes as InternalBskyFeedGetQuotes
    from atproto_client.models.internal.bsky.graph import get_relationships as InternalBskyGraphGetRelationships
    from atproto_client.models.internal.bsky.identity import resolve_handle as InternalBskyIdentityResolveHandle
    from atproto_client.models.internal.bsky.moderation import defs as InternalBskyModerationDefs
    from atproto_client.models.internal.bsky.unspecced import get_trends as InternalBskyUnspeccedGetTrends
    from atproto_client.models.network.bsky.jetstream import get_block as NetworkBskyJetstreamGetBlock
    from atproto_client.models.network.bsky.jetstream import get_segment as NetworkBskyJetstreamGetSegment
    from atproto_client.models.network.bsky.jetstream import (
        get_zstd_dictionary as NetworkBskyJetstreamGetZstdDictionary,
    )
    from atproto_client.models.network.bsky.jetstream import list_segments as NetworkBskyJetstreamListSegments
    from atproto_client.models.network.bsky.jetstream import plan_snapshot as NetworkBskyJetstreamPlanSnapshot
    from atproto_client.models.network.bsky.jetstream import subscribe_events as NetworkBskyJetstreamSubscribeEvents
    from atproto_client.models.place.stream import defs as PlaceStreamDefs
    from atproto_client.models.place.stream import livestream as PlaceStreamLivestream
    from atproto_client.models.place.stream.badge import defs as PlaceStreamBadgeDefs
    from atproto_client.models.place.stream.chat import defs as PlaceStreamChatDefs
    from atproto_client.models.place.stream.chat import pinned_record as PlaceStreamChatPinnedRecord
    from atproto_client.models.place.stream.chat import profile as PlaceStreamChatProfile
    from atproto_client.models.site.standard import document as SiteStandardDocument
    from atproto_client.models.site.standard import publication as SiteStandardPublication
    from atproto_client.models.site.standard.graph import recommend as SiteStandardGraphRecommend
    from atproto_client.models.site.standard.graph import subscription as SiteStandardGraphSubscription
    from atproto_client.models.site.standard.theme import basic as SiteStandardThemeBasic
    from atproto_client.models.site.standard.theme import color as SiteStandardThemeColor
    from atproto_client.models.social.grain import defs as SocialGrainDefs
    from atproto_client.models.social.grain import favorite as SocialGrainFavorite
    from atproto_client.models.social.grain import gallery as SocialGrainGallery
    from atproto_client.models.social.grain import photo as SocialGrainPhoto
    from atproto_client.models.social.grain.gallery import item as SocialGrainGalleryItem
    from atproto_client.models.tools.ozone.communication import create_template as ToolsOzoneCommunicationCreateTemplate
    from atproto_client.models.tools.ozone.communication import defs as ToolsOzoneCommunicationDefs
    from atproto_client.models.tools.ozone.communication import delete_template as ToolsOzoneCommunicationDeleteTemplate
    from atproto_client.models.tools.ozone.communication import list_templates as ToolsOzoneCommunicationListTemplates
    from atproto_client.models.tools.ozone.communication import update_template as ToolsOzoneCommunicationUpdateTemplate
    from atproto_client.models.tools.ozone.hosting import get_account_history as ToolsOzoneHostingGetAccountHistory
    from atproto_client.models.tools.ozone.inbox import ack_push_notifications as ToolsOzoneInboxAckPushNotifications
    from atproto_client.models.tools.ozone.inbox import appeal_actioned_subject as ToolsOzoneInboxAppealActionedSubject
    from atproto_client.models.tools.ozone.inbox import (
        claim_push_notifications as ToolsOzoneInboxClaimPushNotifications,
    )
    from atproto_client.models.tools.ozone.inbox import defs as ToolsOzoneInboxDefs
    from atproto_client.models.tools.ozone.inbox import get_account_status as ToolsOzoneInboxGetAccountStatus
    from atproto_client.models.tools.ozone.inbox import get_actioned_subject as ToolsOzoneInboxGetActionedSubject
    from atproto_client.models.tools.ozone.inbox import (
        get_notification_preferences as ToolsOzoneInboxGetNotificationPreferences,
    )
    from atproto_client.models.tools.ozone.inbox import get_push_preference as ToolsOzoneInboxGetPushPreference
    from atproto_client.models.tools.ozone.inbox import get_report as ToolsOzoneInboxGetReport
    from atproto_client.models.tools.ozone.inbox import get_unread_count as ToolsOzoneInboxGetUnreadCount
    from atproto_client.models.tools.ozone.inbox import list_actioned_subjects as ToolsOzoneInboxListActionedSubjects
    from atproto_client.models.tools.ozone.inbox import list_notifications as ToolsOzoneInboxListNotifications
    from atproto_client.models.tools.ozone.inbox import list_reports as ToolsOzoneInboxListReports
    from atproto_client.models.tools.ozone.inbox import (
        put_notification_preferences as ToolsOzoneInboxPutNotificationPreferences,
    )
    from atproto_client.models.tools.ozone.inbox import update_seen as ToolsOzoneInboxUpdateSeen
    from atproto_client.models.tools.ozone.moderation import (
        cancel_scheduled_actions as ToolsOzoneModerationCancelScheduledActions,
    )
    from atproto_client.models.tools.ozone.moderation import defs as ToolsOzoneModerationDefs
    from atproto_client.models.tools.ozone.moderation import emit_event as ToolsOzoneModerationEmitEvent
    from atproto_client.models.tools.ozone.moderation import emit_events as ToolsOzoneModerationEmitEvents
    from atproto_client.models.tools.ozone.moderation import (
        get_account_preferences as ToolsOzoneModerationGetAccountPreferences,
    )
    from atproto_client.models.tools.ozone.moderation import (
        get_account_timeline as ToolsOzoneModerationGetAccountTimeline,
    )
    from atproto_client.models.tools.ozone.moderation import get_event as ToolsOzoneModerationGetEvent
    from atproto_client.models.tools.ozone.moderation import get_record as ToolsOzoneModerationGetRecord
    from atproto_client.models.tools.ozone.moderation import get_records as ToolsOzoneModerationGetRecords
    from atproto_client.models.tools.ozone.moderation import get_repo as ToolsOzoneModerationGetRepo
    from atproto_client.models.tools.ozone.moderation import get_reporter_stats as ToolsOzoneModerationGetReporterStats
    from atproto_client.models.tools.ozone.moderation import get_repos as ToolsOzoneModerationGetRepos
    from atproto_client.models.tools.ozone.moderation import get_subjects as ToolsOzoneModerationGetSubjects
    from atproto_client.models.tools.ozone.moderation import (
        list_scheduled_actions as ToolsOzoneModerationListScheduledActions,
    )
    from atproto_client.models.tools.ozone.moderation import query_events as ToolsOzoneModerationQueryEvents
    from atproto_client.models.tools.ozone.moderation import query_statuses as ToolsOzoneModerationQueryStatuses
    from atproto_client.models.tools.ozone.moderation import schedule_action as ToolsOzoneModerationScheduleAction
    from atproto_client.models.tools.ozone.moderation import search_repos as ToolsOzoneModerationSearchRepos
    from atproto_client.models.tools.ozone.queue import assign_moderator as ToolsOzoneQueueAssignModerator
    from atproto_client.models.tools.ozone.queue import create_queue as ToolsOzoneQueueCreateQueue
    from atproto_client.models.tools.ozone.queue import defs as ToolsOzoneQueueDefs
    from atproto_client.models.tools.ozone.queue import delete_queue as ToolsOzoneQueueDeleteQueue
    from atproto_client.models.tools.ozone.queue import get_assignments as ToolsOzoneQueueGetAssignments
    from atproto_client.models.tools.ozone.queue import list_queues as ToolsOzoneQueueListQueues
    from atproto_client.models.tools.ozone.queue import route_reports as ToolsOzoneQueueRouteReports
    from atproto_client.models.tools.ozone.queue import unassign_moderator as ToolsOzoneQueueUnassignModerator
    from atproto_client.models.tools.ozone.queue import update_queue as ToolsOzoneQueueUpdateQueue
    from atproto_client.models.tools.ozone.report import assign_moderator as ToolsOzoneReportAssignModerator
    from atproto_client.models.tools.ozone.report import close_report as ToolsOzoneReportCloseReport
    from atproto_client.models.tools.ozone.report import close_reports as ToolsOzoneReportCloseReports
    from atproto_client.models.tools.ozone.report import create_activity as ToolsOzoneReportCreateActivity
    from atproto_client.models.tools.ozone.report import defs as ToolsOzoneReportDefs
    from atproto_client.models.tools.ozone.report import get_assignments as ToolsOzoneReportGetAssignments
    from atproto_client.models.tools.ozone.report import get_historical_stats as ToolsOzoneReportGetHistoricalStats
    from atproto_client.models.tools.ozone.report import get_latest_report as ToolsOzoneReportGetLatestReport
    from atproto_client.models.tools.ozone.report import get_live_stats as ToolsOzoneReportGetLiveStats
    from atproto_client.models.tools.ozone.report import get_report as ToolsOzoneReportGetReport
    from atproto_client.models.tools.ozone.report import get_stat_group_details as ToolsOzoneReportGetStatGroupDetails
    from atproto_client.models.tools.ozone.report import list_activities as ToolsOzoneReportListActivities
    from atproto_client.models.tools.ozone.report import query_activities as ToolsOzoneReportQueryActivities
    from atproto_client.models.tools.ozone.report import (
        query_moderator_activity as ToolsOzoneReportQueryModeratorActivity,
    )
    from atproto_client.models.tools.ozone.report import query_reports as ToolsOzoneReportQueryReports
    from atproto_client.models.tools.ozone.report import reassign_queue as ToolsOzoneReportReassignQueue
    from atproto_client.models.tools.ozone.report import refresh_stats as ToolsOzoneReportRefreshStats
    from atproto_client.models.tools.ozone.report import unassign_moderator as ToolsOzoneReportUnassignModerator
    from atproto_client.models.tools.ozone.safelink import add_rule as ToolsOzoneSafelinkAddRule
    from atproto_client.models.tools.ozone.safelink import defs as ToolsOzoneSafelinkDefs
    from atproto_client.models.tools.ozone.safelink import query_events as ToolsOzoneSafelinkQueryEvents
    from atproto_client.models.tools.ozone.safelink import query_rules as ToolsOzoneSafelinkQueryRules
    from atproto_client.models.tools.ozone.safelink import remove_rule as ToolsOzoneSafelinkRemoveRule
    from atproto_client.models.tools.ozone.safelink import sync_source as ToolsOzoneSafelinkSyncSource
    from atproto_client.models.tools.ozone.safelink import update_rule as ToolsOzoneSafelinkUpdateRule
    from atproto_client.models.tools.ozone.server import get_capabilities as ToolsOzoneServerGetCapabilities
    from atproto_client.models.tools.ozone.server import get_config as ToolsOzoneServerGetConfig
    from atproto_client.models.tools.ozone.set import add_values as ToolsOzoneSetAddValues
    from atproto_client.models.tools.ozone.set import defs as ToolsOzoneSetDefs
    from atproto_client.models.tools.ozone.set import delete_set as ToolsOzoneSetDeleteSet
    from atproto_client.models.tools.ozone.set import delete_values as ToolsOzoneSetDeleteValues
    from atproto_client.models.tools.ozone.set import get_values as ToolsOzoneSetGetValues
    from atproto_client.models.tools.ozone.set import query_sets as ToolsOzoneSetQuerySets
    from atproto_client.models.tools.ozone.set import upsert_set as ToolsOzoneSetUpsertSet
    from atproto_client.models.tools.ozone.setting import defs as ToolsOzoneSettingDefs
    from atproto_client.models.tools.ozone.setting import list_options as ToolsOzoneSettingListOptions
    from atproto_client.models.tools.ozone.setting import remove_options as ToolsOzoneSettingRemoveOptions
    from atproto_client.models.tools.ozone.setting import upsert_option as ToolsOzoneSettingUpsertOption
    from atproto_client.models.tools.ozone.signature import defs as ToolsOzoneSignatureDefs
    from atproto_client.models.tools.ozone.signature import find_correlation as ToolsOzoneSignatureFindCorrelation
    from atproto_client.models.tools.ozone.signature import (
        find_related_accounts as ToolsOzoneSignatureFindRelatedAccounts,
    )
    from atproto_client.models.tools.ozone.signature import search_accounts as ToolsOzoneSignatureSearchAccounts
    from atproto_client.models.tools.ozone.team import add_member as ToolsOzoneTeamAddMember
    from atproto_client.models.tools.ozone.team import defs as ToolsOzoneTeamDefs
    from atproto_client.models.tools.ozone.team import delete_member as ToolsOzoneTeamDeleteMember
    from atproto_client.models.tools.ozone.team import list_members as ToolsOzoneTeamListMembers
    from atproto_client.models.tools.ozone.team import list_online_members as ToolsOzoneTeamListOnlineMembers
    from atproto_client.models.tools.ozone.team import update_member as ToolsOzoneTeamUpdateMember
    from atproto_client.models.tools.ozone.verification import defs as ToolsOzoneVerificationDefs
    from atproto_client.models.tools.ozone.verification import (
        grant_verifications as ToolsOzoneVerificationGrantVerifications,
    )
    from atproto_client.models.tools.ozone.verification import (
        list_verifications as ToolsOzoneVerificationListVerifications,
    )
    from atproto_client.models.tools.ozone.verification import (
        revoke_verifications as ToolsOzoneVerificationRevokeVerifications,
    )
    from atproto_client.models.utils import (
        create_strong_ref,
        get_model_as_dict,
        get_model_as_json,
        get_or_create,
        is_record_type,
    )
__getattr__, __dir__ = make_lazy_accessors(__name__)
__all__ = [
    'AppBskyActorContentVisibilityDeclaration',
    'AppBskyActorDefs',
    'AppBskyActorGetPreferences',
    'AppBskyActorGetProfile',
    'AppBskyActorGetProfiles',
    'AppBskyActorGetSuggestions',
    'AppBskyActorLink',
    'AppBskyActorProfile',
    'AppBskyActorPutPreferences',
    'AppBskyActorSearchActors',
    'AppBskyActorSearchActorsTypeahead',
    'AppBskyActorStatus',
    'AppBskyAgeassuranceBegin',
    'AppBskyAgeassuranceDefs',
    'AppBskyAgeassuranceGetConfig',
    'AppBskyAgeassuranceGetState',
    'AppBskyBookmarkCreateBookmark',
    'AppBskyBookmarkDefs',
    'AppBskyBookmarkDeleteBookmark',
    'AppBskyBookmarkGetBookmarks',
    'AppBskyContactDefs',
    'AppBskyContactDismissMatch',
    'AppBskyContactGetMatches',
    'AppBskyContactGetSyncStatus',
    'AppBskyContactImportContacts',
    'AppBskyContactRemoveData',
    'AppBskyContactSendNotification',
    'AppBskyContactStartPhoneVerification',
    'AppBskyContactVerifyPhone',
    'AppBskyDraftCreateDraft',
    'AppBskyDraftDefs',
    'AppBskyDraftDeleteDraft',
    'AppBskyDraftGetDrafts',
    'AppBskyDraftUpdateDraft',
    'AppBskyEmbedDefs',
    'AppBskyEmbedExternal',
    'AppBskyEmbedGallery',
    'AppBskyEmbedGetEmbedExternalView',
    'AppBskyEmbedImages',
    'AppBskyEmbedRecord',
    'AppBskyEmbedRecordWithMedia',
    'AppBskyEmbedVideo',
    'AppBskyFeedDefs',
    'AppBskyFeedDescribeFeedGenerator',
    'AppBskyFeedGenerator',
    'AppBskyFeedGetActorFeeds',
    'AppBskyFeedGetActorLikes',
    'AppBskyFeedGetAuthorFeed',
    'AppBskyFeedGetFeed',
    'AppBskyFeedGetFeedGenerator',
    'AppBskyFeedGetFeedGenerators',
    'AppBskyFeedGetFeedSkeleton',
    'AppBskyFeedGetLikes',
    'AppBskyFeedGetListFeed',
    'AppBskyFeedGetPostThread',
    'AppBskyFeedGetPostVersions',
    'AppBskyFeedGetPosts',
    'AppBskyFeedGetQuotes',
    'AppBskyFeedGetRepostedBy',
    'AppBskyFeedGetSuggestedFeeds',
    'AppBskyFeedGetTimeline',
    'AppBskyFeedLike',
    'AppBskyFeedPost',
    'AppBskyFeedPostgate',
    'AppBskyFeedRepost',
    'AppBskyFeedSearchPosts',
    'AppBskyFeedSearchPostsV2',
    'AppBskyFeedSearchTopics',
    'AppBskyFeedSendInteractions',
    'AppBskyFeedThreadgate',
    'AppBskyGraphBlock',
    'AppBskyGraphDefs',
    'AppBskyGraphFollow',
    'AppBskyGraphGetActorStarterPacks',
    'AppBskyGraphGetBlocks',
    'AppBskyGraphGetFollowers',
    'AppBskyGraphGetFollows',
    'AppBskyGraphGetKnownFollowers',
    'AppBskyGraphGetList',
    'AppBskyGraphGetListBlocks',
    'AppBskyGraphGetListMutes',
    'AppBskyGraphGetLists',
    'AppBskyGraphGetListsWithMembership',
    'AppBskyGraphGetMutes',
    'AppBskyGraphGetRelationships',
    'AppBskyGraphGetStarterPack',
    'AppBskyGraphGetStarterPacks',
    'AppBskyGraphGetStarterPacksWithMembership',
    'AppBskyGraphGetSuggestedFollowsByActor',
    'AppBskyGraphList',
    'AppBskyGraphListblock',
    'AppBskyGraphListitem',
    'AppBskyGraphMuteActor',
    'AppBskyGraphMuteActorList',
    'AppBskyGraphMuteThread',
    'AppBskyGraphReferencelistoptout',
    'AppBskyGraphSearchStarterPacks',
    'AppBskyGraphSearchStarterPacksV2',
    'AppBskyGraphStarterpack',
    'AppBskyGraphUnmuteActor',
    'AppBskyGraphUnmuteActorList',
    'AppBskyGraphUnmuteThread',
    'AppBskyGraphVerification',
    'AppBskyLabelerDefs',
    'AppBskyLabelerGetServices',
    'AppBskyLabelerService',
    'AppBskyNotificationDeclaration',
    'AppBskyNotificationDefs',
    'AppBskyNotificationGetGroupedNotifications',
    'AppBskyNotificationGetPreferences',
    'AppBskyNotificationGetUnreadCount',
    'AppBskyNotificationListActivitySubscriptions',
    'AppBskyNotificationListNotifications',
    'AppBskyNotificationPutActivitySubscription',
    'AppBskyNotificationPutPreferences',
    'AppBskyNotificationPutPreferencesV2',
    'AppBskyNotificationRegisterPush',
    'AppBskyNotificationUnregisterPush',
    'AppBskyNotificationUpdateSeen',
    'AppBskyRichtextFacet',
    'AppBskyUnspeccedDefs',
    'AppBskyUnspeccedGetAgeAssuranceState',
    'AppBskyUnspeccedGetAtmosphereActivityRecommendations',
    'AppBskyUnspeccedGetAtmosphereApps',
    'AppBskyUnspeccedGetAtmosphereExploreArticleRecommendations',
    'AppBskyUnspeccedGetAtmosphereExploreGalleryRecommendations',
    'AppBskyUnspeccedGetAtmosphereExplorePublicationRecommendations',
    'AppBskyUnspeccedGetAtmosphereExploreTab',
    'AppBskyUnspeccedGetAtmosphereRecommendations',
    'AppBskyUnspeccedGetAtmosphereRecommendedActivity',
    'AppBskyUnspeccedGetAtmosphereRecordView',
    'AppBskyUnspeccedGetAtmosphereRecordViews',
    'AppBskyUnspeccedGetAtmosphereTimelineV2',
    'AppBskyUnspeccedGetConfig',
    'AppBskyUnspeccedGetOnboardingSuggestedStarterPacks',
    'AppBskyUnspeccedGetOnboardingSuggestedStarterPacksSkeleton',
    'AppBskyUnspeccedGetOnboardingSuggestedUsersSkeleton',
    'AppBskyUnspeccedGetPopularFeedGenerators',
    'AppBskyUnspeccedGetPostThreadOtherV2',
    'AppBskyUnspeccedGetPostThreadV2',
    'AppBskyUnspeccedGetSuggestedFeeds',
    'AppBskyUnspeccedGetSuggestedFeedsSkeleton',
    'AppBskyUnspeccedGetSuggestedOnboardingUsers',
    'AppBskyUnspeccedGetSuggestedStarterPacks',
    'AppBskyUnspeccedGetSuggestedStarterPacksSkeleton',
    'AppBskyUnspeccedGetSuggestedUsers',
    'AppBskyUnspeccedGetSuggestedUsersForDiscover',
    'AppBskyUnspeccedGetSuggestedUsersForDiscoverSkeleton',
    'AppBskyUnspeccedGetSuggestedUsersForExplore',
    'AppBskyUnspeccedGetSuggestedUsersForExploreSkeleton',
    'AppBskyUnspeccedGetSuggestedUsersForSeeMore',
    'AppBskyUnspeccedGetSuggestedUsersForSeeMoreSkeleton',
    'AppBskyUnspeccedGetSuggestedUsersSkeleton',
    'AppBskyUnspeccedGetSuggestionsSkeleton',
    'AppBskyUnspeccedGetTaggedSuggestions',
    'AppBskyUnspeccedGetTrendingTopics',
    'AppBskyUnspeccedGetTrends',
    'AppBskyUnspeccedGetTrendsSkeleton',
    'AppBskyUnspeccedInitAgeAssurance',
    'AppBskyUnspeccedSearchActorsSkeleton',
    'AppBskyUnspeccedSearchPostsSkeleton',
    'AppBskyUnspeccedSearchStarterPacksSkeleton',
    'AppBskyVideoAbortUpload',
    'AppBskyVideoDefs',
    'AppBskyVideoFinishUpload',
    'AppBskyVideoGetJobStatus',
    'AppBskyVideoGetUploadLimits',
    'AppBskyVideoGetUploadStatus',
    'AppBskyVideoStartUpload',
    'AppBskyVideoUploadPart',
    'AppBskyVideoUploadVideo',
    'ChatBskyActorDeclaration',
    'ChatBskyActorDefs',
    'ChatBskyActorDeleteAccount',
    'ChatBskyActorExportAccountData',
    'ChatBskyActorGetStatus',
    'ChatBskyConvoAcceptConvo',
    'ChatBskyConvoAddReaction',
    'ChatBskyConvoDefs',
    'ChatBskyConvoDeleteMessageForSelf',
    'ChatBskyConvoGetConvo',
    'ChatBskyConvoGetConvoAvailability',
    'ChatBskyConvoGetConvoForMembers',
    'ChatBskyConvoGetConvoMembers',
    'ChatBskyConvoGetLog',
    'ChatBskyConvoGetMessages',
    'ChatBskyConvoGetUnreadCounts',
    'ChatBskyConvoLeaveConvo',
    'ChatBskyConvoListConvoRequests',
    'ChatBskyConvoListConvos',
    'ChatBskyConvoLockConvo',
    'ChatBskyConvoMuteConvo',
    'ChatBskyConvoRemoveReaction',
    'ChatBskyConvoSendMessage',
    'ChatBskyConvoSendMessageBatch',
    'ChatBskyConvoUnlockConvo',
    'ChatBskyConvoUnmuteConvo',
    'ChatBskyConvoUpdateAllRead',
    'ChatBskyConvoUpdateRead',
    'ChatBskyEmbedJoinLink',
    'ChatBskyGroupAddMembers',
    'ChatBskyGroupApproveJoinRequest',
    'ChatBskyGroupCreateGroup',
    'ChatBskyGroupCreateJoinLink',
    'ChatBskyGroupDefs',
    'ChatBskyGroupDisableJoinLink',
    'ChatBskyGroupEditGroup',
    'ChatBskyGroupEditJoinLink',
    'ChatBskyGroupEnableJoinLink',
    'ChatBskyGroupGetJoinLinkPreviews',
    'ChatBskyGroupListJoinRequests',
    'ChatBskyGroupListMutualGroups',
    'ChatBskyGroupRejectJoinRequest',
    'ChatBskyGroupRemoveMembers',
    'ChatBskyGroupRequestJoin',
    'ChatBskyGroupUpdateJoinRequestsRead',
    'ChatBskyGroupWithdrawJoinRequest',
    'ChatBskyModerationDefs',
    'ChatBskyModerationGetActorMetadata',
    'ChatBskyModerationGetConvo',
    'ChatBskyModerationGetConvoMembers',
    'ChatBskyModerationGetConvos',
    'ChatBskyModerationGetMessageContext',
    'ChatBskyModerationSubscribeModEvents',
    'ChatBskyModerationUpdateActorAccess',
    'ChatBskyNotificationDefs',
    'ChatBskyNotificationGetPreferences',
    'ChatBskyNotificationPutPreferences',
    'ComAtprotoAdminDefs',
    'ComAtprotoAdminDeleteAccount',
    'ComAtprotoAdminDisableAccountInvites',
    'ComAtprotoAdminDisableInviteCodes',
    'ComAtprotoAdminEnableAccountInvites',
    'ComAtprotoAdminGetAccountInfo',
    'ComAtprotoAdminGetAccountInfos',
    'ComAtprotoAdminGetInviteCodes',
    'ComAtprotoAdminGetSubjectStatus',
    'ComAtprotoAdminSearchAccounts',
    'ComAtprotoAdminSendEmail',
    'ComAtprotoAdminUpdateAccountEmail',
    'ComAtprotoAdminUpdateAccountHandle',
    'ComAtprotoAdminUpdateAccountPassword',
    'ComAtprotoAdminUpdateAccountSigningKey',
    'ComAtprotoAdminUpdateSubjectStatus',
    'ComAtprotoIdentityDefs',
    'ComAtprotoIdentityGetRecommendedDidCredentials',
    'ComAtprotoIdentityRefreshIdentity',
    'ComAtprotoIdentityRequestPlcOperationSignature',
    'ComAtprotoIdentityResolveDid',
    'ComAtprotoIdentityResolveHandle',
    'ComAtprotoIdentityResolveIdentity',
    'ComAtprotoIdentitySignPlcOperation',
    'ComAtprotoIdentitySubmitPlcOperation',
    'ComAtprotoIdentityUpdateHandle',
    'ComAtprotoLabelDefs',
    'ComAtprotoLabelQueryLabels',
    'ComAtprotoLabelRecord',
    'ComAtprotoLabelSubscribeLabels',
    'ComAtprotoLexiconResolveLexicon',
    'ComAtprotoLexiconSchema',
    'ComAtprotoManagedspaceCheckAccess',
    'ComAtprotoManagedspacePolicy',
    'ComAtprotoMemberspaceDefs',
    'ComAtprotoMemberspaceListMembers',
    'ComAtprotoMemberspaceMember',
    'ComAtprotoMemberspacePolicy',
    'ComAtprotoMemberspacePutMembers',
    'ComAtprotoMemberspaceRemoveMembers',
    'ComAtprotoModerationCreateReport',
    'ComAtprotoModerationDefs',
    'ComAtprotoPersonalspacePolicy',
    'ComAtprotoRepoApplyWrites',
    'ComAtprotoRepoCreateRecord',
    'ComAtprotoRepoDefs',
    'ComAtprotoRepoDeleteRecord',
    'ComAtprotoRepoDescribeRepo',
    'ComAtprotoRepoGetRecord',
    'ComAtprotoRepoImportRepo',
    'ComAtprotoRepoListMissingBlobs',
    'ComAtprotoRepoListRecords',
    'ComAtprotoRepoPutRecord',
    'ComAtprotoRepoStrongRef',
    'ComAtprotoRepoUploadBlob',
    'ComAtprotoServerActivateAccount',
    'ComAtprotoServerCheckAccountStatus',
    'ComAtprotoServerConfirmEmail',
    'ComAtprotoServerCreateAccount',
    'ComAtprotoServerCreateAppPassword',
    'ComAtprotoServerCreateInviteCode',
    'ComAtprotoServerCreateInviteCodes',
    'ComAtprotoServerCreateSession',
    'ComAtprotoServerDeactivateAccount',
    'ComAtprotoServerDefs',
    'ComAtprotoServerDeleteAccount',
    'ComAtprotoServerDeleteSession',
    'ComAtprotoServerDescribeServer',
    'ComAtprotoServerGetAccountInviteCodes',
    'ComAtprotoServerGetServiceAuth',
    'ComAtprotoServerGetSession',
    'ComAtprotoServerListAppPasswords',
    'ComAtprotoServerRefreshSession',
    'ComAtprotoServerRequestAccountDelete',
    'ComAtprotoServerRequestEmailConfirmation',
    'ComAtprotoServerRequestEmailUpdate',
    'ComAtprotoServerRequestPasswordReset',
    'ComAtprotoServerReserveKemKey',
    'ComAtprotoServerReserveSigningKey',
    'ComAtprotoServerResetPassword',
    'ComAtprotoServerRevokeAppPassword',
    'ComAtprotoServerUpdateEmail',
    'ComAtprotoSpaceApplyWrites',
    'ComAtprotoSpaceAuthorizeSpaceSync',
    'ComAtprotoSpaceClearRecords',
    'ComAtprotoSpaceConfirmRegistration',
    'ComAtprotoSpaceCreateRecord',
    'ComAtprotoSpaceCreateSpace',
    'ComAtprotoSpaceDefs',
    'ComAtprotoSpaceDeleteRecord',
    'ComAtprotoSpaceDeleteSpace',
    'ComAtprotoSpaceExportSpaceMeta',
    'ComAtprotoSpaceGetBlob',
    'ComAtprotoSpaceGetDelegationToken',
    'ComAtprotoSpaceGetLatestCommit',
    'ComAtprotoSpaceGetRecord',
    'ComAtprotoSpaceGetRepo',
    'ComAtprotoSpaceGetSpace',
    'ComAtprotoSpaceImportRepo',
    'ComAtprotoSpaceImportSpaceMeta',
    'ComAtprotoSpaceListBlobs',
    'ComAtprotoSpaceListRecords',
    'ComAtprotoSpaceListRepoOps',
    'ComAtprotoSpaceListSpaces',
    'ComAtprotoSpaceListWriters',
    'ComAtprotoSpaceNotifyCredentialsRevoked',
    'ComAtprotoSpaceNotifyRepoUpdate',
    'ComAtprotoSpaceNotifySpaceUpdate',
    'ComAtprotoSpacePolicy',
    'ComAtprotoSpacePutRecord',
    'ComAtprotoSpaceRemoveWriter',
    'ComAtprotoSpaceUpdateSpace',
    'ComAtprotoSyncDefs',
    'ComAtprotoSyncGetBlob',
    'ComAtprotoSyncGetBlocks',
    'ComAtprotoSyncGetCheckout',
    'ComAtprotoSyncGetHead',
    'ComAtprotoSyncGetHostStatus',
    'ComAtprotoSyncGetLatestCommit',
    'ComAtprotoSyncGetRecord',
    'ComAtprotoSyncGetRepo',
    'ComAtprotoSyncGetRepoStatus',
    'ComAtprotoSyncListBlobs',
    'ComAtprotoSyncListHosts',
    'ComAtprotoSyncListRepos',
    'ComAtprotoSyncListReposByCollection',
    'ComAtprotoSyncNotifyOfUpdate',
    'ComAtprotoSyncRequestCrawl',
    'ComAtprotoSyncSubscribeRepos',
    'ComAtprotoTempAddReservedHandle',
    'ComAtprotoTempCheckHandleAvailability',
    'ComAtprotoTempCheckSignupQueue',
    'ComAtprotoTempDereferenceScope',
    'ComAtprotoTempFetchLabels',
    'ComAtprotoTempRequestPhoneVerification',
    'ComAtprotoTempRevokeAccountCredentials',
    'ComGermnetworkDeclaration',
    'InternalBskyActorGetProfiles',
    'InternalBskyContactSendNotification',
    'InternalBskyFeedGetAuthorFeed',
    'InternalBskyFeedGetPostThread',
    'InternalBskyFeedGetPosts',
    'InternalBskyFeedGetQuotes',
    'InternalBskyGraphGetRelationships',
    'InternalBskyIdentityResolveHandle',
    'InternalBskyModerationDefs',
    'InternalBskyUnspeccedGetTrends',
    'NetworkBskyJetstreamGetBlock',
    'NetworkBskyJetstreamGetSegment',
    'NetworkBskyJetstreamGetZstdDictionary',
    'NetworkBskyJetstreamListSegments',
    'NetworkBskyJetstreamPlanSnapshot',
    'NetworkBskyJetstreamSubscribeEvents',
    'PlaceStreamBadgeDefs',
    'PlaceStreamChatDefs',
    'PlaceStreamChatPinnedRecord',
    'PlaceStreamChatProfile',
    'PlaceStreamDefs',
    'PlaceStreamLivestream',
    'SiteStandardDocument',
    'SiteStandardGraphRecommend',
    'SiteStandardGraphSubscription',
    'SiteStandardPublication',
    'SiteStandardThemeBasic',
    'SiteStandardThemeColor',
    'SocialGrainDefs',
    'SocialGrainFavorite',
    'SocialGrainGallery',
    'SocialGrainGalleryItem',
    'SocialGrainPhoto',
    'ToolsOzoneCommunicationCreateTemplate',
    'ToolsOzoneCommunicationDefs',
    'ToolsOzoneCommunicationDeleteTemplate',
    'ToolsOzoneCommunicationListTemplates',
    'ToolsOzoneCommunicationUpdateTemplate',
    'ToolsOzoneHostingGetAccountHistory',
    'ToolsOzoneInboxAckPushNotifications',
    'ToolsOzoneInboxAppealActionedSubject',
    'ToolsOzoneInboxClaimPushNotifications',
    'ToolsOzoneInboxDefs',
    'ToolsOzoneInboxGetAccountStatus',
    'ToolsOzoneInboxGetActionedSubject',
    'ToolsOzoneInboxGetNotificationPreferences',
    'ToolsOzoneInboxGetPushPreference',
    'ToolsOzoneInboxGetReport',
    'ToolsOzoneInboxGetUnreadCount',
    'ToolsOzoneInboxListActionedSubjects',
    'ToolsOzoneInboxListNotifications',
    'ToolsOzoneInboxListReports',
    'ToolsOzoneInboxPutNotificationPreferences',
    'ToolsOzoneInboxUpdateSeen',
    'ToolsOzoneModerationCancelScheduledActions',
    'ToolsOzoneModerationDefs',
    'ToolsOzoneModerationEmitEvent',
    'ToolsOzoneModerationEmitEvents',
    'ToolsOzoneModerationGetAccountPreferences',
    'ToolsOzoneModerationGetAccountTimeline',
    'ToolsOzoneModerationGetEvent',
    'ToolsOzoneModerationGetRecord',
    'ToolsOzoneModerationGetRecords',
    'ToolsOzoneModerationGetRepo',
    'ToolsOzoneModerationGetReporterStats',
    'ToolsOzoneModerationGetRepos',
    'ToolsOzoneModerationGetSubjects',
    'ToolsOzoneModerationListScheduledActions',
    'ToolsOzoneModerationQueryEvents',
    'ToolsOzoneModerationQueryStatuses',
    'ToolsOzoneModerationScheduleAction',
    'ToolsOzoneModerationSearchRepos',
    'ToolsOzoneQueueAssignModerator',
    'ToolsOzoneQueueCreateQueue',
    'ToolsOzoneQueueDefs',
    'ToolsOzoneQueueDeleteQueue',
    'ToolsOzoneQueueGetAssignments',
    'ToolsOzoneQueueListQueues',
    'ToolsOzoneQueueRouteReports',
    'ToolsOzoneQueueUnassignModerator',
    'ToolsOzoneQueueUpdateQueue',
    'ToolsOzoneReportAssignModerator',
    'ToolsOzoneReportCloseReport',
    'ToolsOzoneReportCloseReports',
    'ToolsOzoneReportCreateActivity',
    'ToolsOzoneReportDefs',
    'ToolsOzoneReportGetAssignments',
    'ToolsOzoneReportGetHistoricalStats',
    'ToolsOzoneReportGetLatestReport',
    'ToolsOzoneReportGetLiveStats',
    'ToolsOzoneReportGetReport',
    'ToolsOzoneReportGetStatGroupDetails',
    'ToolsOzoneReportListActivities',
    'ToolsOzoneReportQueryActivities',
    'ToolsOzoneReportQueryModeratorActivity',
    'ToolsOzoneReportQueryReports',
    'ToolsOzoneReportReassignQueue',
    'ToolsOzoneReportRefreshStats',
    'ToolsOzoneReportUnassignModerator',
    'ToolsOzoneSafelinkAddRule',
    'ToolsOzoneSafelinkDefs',
    'ToolsOzoneSafelinkQueryEvents',
    'ToolsOzoneSafelinkQueryRules',
    'ToolsOzoneSafelinkRemoveRule',
    'ToolsOzoneSafelinkSyncSource',
    'ToolsOzoneSafelinkUpdateRule',
    'ToolsOzoneServerGetCapabilities',
    'ToolsOzoneServerGetConfig',
    'ToolsOzoneSetAddValues',
    'ToolsOzoneSetDefs',
    'ToolsOzoneSetDeleteSet',
    'ToolsOzoneSetDeleteValues',
    'ToolsOzoneSetGetValues',
    'ToolsOzoneSetQuerySets',
    'ToolsOzoneSetUpsertSet',
    'ToolsOzoneSettingDefs',
    'ToolsOzoneSettingListOptions',
    'ToolsOzoneSettingRemoveOptions',
    'ToolsOzoneSettingUpsertOption',
    'ToolsOzoneSignatureDefs',
    'ToolsOzoneSignatureFindCorrelation',
    'ToolsOzoneSignatureFindRelatedAccounts',
    'ToolsOzoneSignatureSearchAccounts',
    'ToolsOzoneTeamAddMember',
    'ToolsOzoneTeamDefs',
    'ToolsOzoneTeamDeleteMember',
    'ToolsOzoneTeamListMembers',
    'ToolsOzoneTeamListOnlineMembers',
    'ToolsOzoneTeamUpdateMember',
    'ToolsOzoneVerificationDefs',
    'ToolsOzoneVerificationGrantVerifications',
    'ToolsOzoneVerificationListVerifications',
    'ToolsOzoneVerificationRevokeVerifications',
    'create_strong_ref',
    'get_model_as_dict',
    'get_model_as_json',
    'get_or_create',
    'ids',
    'is_record_type',
    'type_conversion',
]


class _PermissionSetIds:
    AppBskyAuthCreatePosts: str = 'app.bsky.authCreatePosts'
    AppBskyAuthDeleteContent: str = 'app.bsky.authDeleteContent'
    AppBskyAuthFullApp: str = 'app.bsky.authFullApp'
    AppBskyAuthManageFeedDeclarations: str = 'app.bsky.authManageFeedDeclarations'
    AppBskyAuthManageLabelerService: str = 'app.bsky.authManageLabelerService'
    AppBskyAuthManageModeration: str = 'app.bsky.authManageModeration'
    AppBskyAuthManageNotifications: str = 'app.bsky.authManageNotifications'
    AppBskyAuthManageProfile: str = 'app.bsky.authManageProfile'
    AppBskyAuthViewAll: str = 'app.bsky.authViewAll'
    ChatBskyAuthFullChatClient: str = 'chat.bsky.authFullChatClient'


class _Ids(_PermissionSetIds):
    AppBskyActorContentVisibilityDeclaration: str = 'app.bsky.actor.contentVisibilityDeclaration'
    AppBskyActorDefs: str = 'app.bsky.actor.defs'
    AppBskyActorGetPreferences: str = 'app.bsky.actor.getPreferences'
    AppBskyActorGetProfile: str = 'app.bsky.actor.getProfile'
    AppBskyActorGetProfiles: str = 'app.bsky.actor.getProfiles'
    AppBskyActorGetSuggestions: str = 'app.bsky.actor.getSuggestions'
    AppBskyActorLink: str = 'app.bsky.actor.link'
    AppBskyActorProfile: str = 'app.bsky.actor.profile'
    AppBskyActorPutPreferences: str = 'app.bsky.actor.putPreferences'
    AppBskyActorSearchActors: str = 'app.bsky.actor.searchActors'
    AppBskyActorSearchActorsTypeahead: str = 'app.bsky.actor.searchActorsTypeahead'
    AppBskyActorStatus: str = 'app.bsky.actor.status'
    AppBskyAgeassuranceBegin: str = 'app.bsky.ageassurance.begin'
    AppBskyAgeassuranceDefs: str = 'app.bsky.ageassurance.defs'
    AppBskyAgeassuranceGetConfig: str = 'app.bsky.ageassurance.getConfig'
    AppBskyAgeassuranceGetState: str = 'app.bsky.ageassurance.getState'
    AppBskyBookmarkCreateBookmark: str = 'app.bsky.bookmark.createBookmark'
    AppBskyBookmarkDefs: str = 'app.bsky.bookmark.defs'
    AppBskyBookmarkDeleteBookmark: str = 'app.bsky.bookmark.deleteBookmark'
    AppBskyBookmarkGetBookmarks: str = 'app.bsky.bookmark.getBookmarks'
    AppBskyContactDefs: str = 'app.bsky.contact.defs'
    AppBskyContactDismissMatch: str = 'app.bsky.contact.dismissMatch'
    AppBskyContactGetMatches: str = 'app.bsky.contact.getMatches'
    AppBskyContactGetSyncStatus: str = 'app.bsky.contact.getSyncStatus'
    AppBskyContactImportContacts: str = 'app.bsky.contact.importContacts'
    AppBskyContactRemoveData: str = 'app.bsky.contact.removeData'
    AppBskyContactSendNotification: str = 'app.bsky.contact.sendNotification'
    AppBskyContactStartPhoneVerification: str = 'app.bsky.contact.startPhoneVerification'
    AppBskyContactVerifyPhone: str = 'app.bsky.contact.verifyPhone'
    AppBskyDraftCreateDraft: str = 'app.bsky.draft.createDraft'
    AppBskyDraftDefs: str = 'app.bsky.draft.defs'
    AppBskyDraftDeleteDraft: str = 'app.bsky.draft.deleteDraft'
    AppBskyDraftGetDrafts: str = 'app.bsky.draft.getDrafts'
    AppBskyDraftUpdateDraft: str = 'app.bsky.draft.updateDraft'
    AppBskyEmbedDefs: str = 'app.bsky.embed.defs'
    AppBskyEmbedExternal: str = 'app.bsky.embed.external'
    AppBskyEmbedGallery: str = 'app.bsky.embed.gallery'
    AppBskyEmbedGetEmbedExternalView: str = 'app.bsky.embed.getEmbedExternalView'
    AppBskyEmbedImages: str = 'app.bsky.embed.images'
    AppBskyEmbedRecord: str = 'app.bsky.embed.record'
    AppBskyEmbedRecordWithMedia: str = 'app.bsky.embed.recordWithMedia'
    AppBskyEmbedVideo: str = 'app.bsky.embed.video'
    AppBskyFeedDefs: str = 'app.bsky.feed.defs'
    AppBskyFeedDescribeFeedGenerator: str = 'app.bsky.feed.describeFeedGenerator'
    AppBskyFeedGenerator: str = 'app.bsky.feed.generator'
    AppBskyFeedGetActorFeeds: str = 'app.bsky.feed.getActorFeeds'
    AppBskyFeedGetActorLikes: str = 'app.bsky.feed.getActorLikes'
    AppBskyFeedGetAuthorFeed: str = 'app.bsky.feed.getAuthorFeed'
    AppBskyFeedGetFeed: str = 'app.bsky.feed.getFeed'
    AppBskyFeedGetFeedGenerator: str = 'app.bsky.feed.getFeedGenerator'
    AppBskyFeedGetFeedGenerators: str = 'app.bsky.feed.getFeedGenerators'
    AppBskyFeedGetFeedSkeleton: str = 'app.bsky.feed.getFeedSkeleton'
    AppBskyFeedGetLikes: str = 'app.bsky.feed.getLikes'
    AppBskyFeedGetListFeed: str = 'app.bsky.feed.getListFeed'
    AppBskyFeedGetPostThread: str = 'app.bsky.feed.getPostThread'
    AppBskyFeedGetPostVersions: str = 'app.bsky.feed.getPostVersions'
    AppBskyFeedGetPosts: str = 'app.bsky.feed.getPosts'
    AppBskyFeedGetQuotes: str = 'app.bsky.feed.getQuotes'
    AppBskyFeedGetRepostedBy: str = 'app.bsky.feed.getRepostedBy'
    AppBskyFeedGetSuggestedFeeds: str = 'app.bsky.feed.getSuggestedFeeds'
    AppBskyFeedGetTimeline: str = 'app.bsky.feed.getTimeline'
    AppBskyFeedLike: str = 'app.bsky.feed.like'
    AppBskyFeedPost: str = 'app.bsky.feed.post'
    AppBskyFeedPostgate: str = 'app.bsky.feed.postgate'
    AppBskyFeedRepost: str = 'app.bsky.feed.repost'
    AppBskyFeedSearchPosts: str = 'app.bsky.feed.searchPosts'
    AppBskyFeedSearchPostsV2: str = 'app.bsky.feed.searchPostsV2'
    AppBskyFeedSearchTopics: str = 'app.bsky.feed.searchTopics'
    AppBskyFeedSendInteractions: str = 'app.bsky.feed.sendInteractions'
    AppBskyFeedThreadgate: str = 'app.bsky.feed.threadgate'
    AppBskyGraphBlock: str = 'app.bsky.graph.block'
    AppBskyGraphDefs: str = 'app.bsky.graph.defs'
    AppBskyGraphFollow: str = 'app.bsky.graph.follow'
    AppBskyGraphGetActorStarterPacks: str = 'app.bsky.graph.getActorStarterPacks'
    AppBskyGraphGetBlocks: str = 'app.bsky.graph.getBlocks'
    AppBskyGraphGetFollowers: str = 'app.bsky.graph.getFollowers'
    AppBskyGraphGetFollows: str = 'app.bsky.graph.getFollows'
    AppBskyGraphGetKnownFollowers: str = 'app.bsky.graph.getKnownFollowers'
    AppBskyGraphGetList: str = 'app.bsky.graph.getList'
    AppBskyGraphGetListBlocks: str = 'app.bsky.graph.getListBlocks'
    AppBskyGraphGetListMutes: str = 'app.bsky.graph.getListMutes'
    AppBskyGraphGetLists: str = 'app.bsky.graph.getLists'
    AppBskyGraphGetListsWithMembership: str = 'app.bsky.graph.getListsWithMembership'
    AppBskyGraphGetMutes: str = 'app.bsky.graph.getMutes'
    AppBskyGraphGetRelationships: str = 'app.bsky.graph.getRelationships'
    AppBskyGraphGetStarterPack: str = 'app.bsky.graph.getStarterPack'
    AppBskyGraphGetStarterPacks: str = 'app.bsky.graph.getStarterPacks'
    AppBskyGraphGetStarterPacksWithMembership: str = 'app.bsky.graph.getStarterPacksWithMembership'
    AppBskyGraphGetSuggestedFollowsByActor: str = 'app.bsky.graph.getSuggestedFollowsByActor'
    AppBskyGraphList: str = 'app.bsky.graph.list'
    AppBskyGraphListblock: str = 'app.bsky.graph.listblock'
    AppBskyGraphListitem: str = 'app.bsky.graph.listitem'
    AppBskyGraphMuteActor: str = 'app.bsky.graph.muteActor'
    AppBskyGraphMuteActorList: str = 'app.bsky.graph.muteActorList'
    AppBskyGraphMuteThread: str = 'app.bsky.graph.muteThread'
    AppBskyGraphReferencelistoptout: str = 'app.bsky.graph.referencelistoptout'
    AppBskyGraphSearchStarterPacks: str = 'app.bsky.graph.searchStarterPacks'
    AppBskyGraphSearchStarterPacksV2: str = 'app.bsky.graph.searchStarterPacksV2'
    AppBskyGraphStarterpack: str = 'app.bsky.graph.starterpack'
    AppBskyGraphUnmuteActor: str = 'app.bsky.graph.unmuteActor'
    AppBskyGraphUnmuteActorList: str = 'app.bsky.graph.unmuteActorList'
    AppBskyGraphUnmuteThread: str = 'app.bsky.graph.unmuteThread'
    AppBskyGraphVerification: str = 'app.bsky.graph.verification'
    AppBskyLabelerDefs: str = 'app.bsky.labeler.defs'
    AppBskyLabelerGetServices: str = 'app.bsky.labeler.getServices'
    AppBskyLabelerService: str = 'app.bsky.labeler.service'
    AppBskyNotificationDeclaration: str = 'app.bsky.notification.declaration'
    AppBskyNotificationDefs: str = 'app.bsky.notification.defs'
    AppBskyNotificationGetGroupedNotifications: str = 'app.bsky.notification.getGroupedNotifications'
    AppBskyNotificationGetPreferences: str = 'app.bsky.notification.getPreferences'
    AppBskyNotificationGetUnreadCount: str = 'app.bsky.notification.getUnreadCount'
    AppBskyNotificationListActivitySubscriptions: str = 'app.bsky.notification.listActivitySubscriptions'
    AppBskyNotificationListNotifications: str = 'app.bsky.notification.listNotifications'
    AppBskyNotificationPutActivitySubscription: str = 'app.bsky.notification.putActivitySubscription'
    AppBskyNotificationPutPreferences: str = 'app.bsky.notification.putPreferences'
    AppBskyNotificationPutPreferencesV2: str = 'app.bsky.notification.putPreferencesV2'
    AppBskyNotificationRegisterPush: str = 'app.bsky.notification.registerPush'
    AppBskyNotificationUnregisterPush: str = 'app.bsky.notification.unregisterPush'
    AppBskyNotificationUpdateSeen: str = 'app.bsky.notification.updateSeen'
    AppBskyRichtextFacet: str = 'app.bsky.richtext.facet'
    AppBskyUnspeccedDefs: str = 'app.bsky.unspecced.defs'
    AppBskyUnspeccedGetAgeAssuranceState: str = 'app.bsky.unspecced.getAgeAssuranceState'
    AppBskyUnspeccedGetAtmosphereActivityRecommendations: str = (
        'app.bsky.unspecced.getAtmosphereActivityRecommendations'
    )
    AppBskyUnspeccedGetAtmosphereApps: str = 'app.bsky.unspecced.getAtmosphereApps'
    AppBskyUnspeccedGetAtmosphereExploreArticleRecommendations: str = (
        'app.bsky.unspecced.getAtmosphereExploreArticleRecommendations'
    )
    AppBskyUnspeccedGetAtmosphereExploreGalleryRecommendations: str = (
        'app.bsky.unspecced.getAtmosphereExploreGalleryRecommendations'
    )
    AppBskyUnspeccedGetAtmosphereExplorePublicationRecommendations: str = (
        'app.bsky.unspecced.getAtmosphereExplorePublicationRecommendations'
    )
    AppBskyUnspeccedGetAtmosphereExploreTab: str = 'app.bsky.unspecced.getAtmosphereExploreTab'
    AppBskyUnspeccedGetAtmosphereRecommendations: str = 'app.bsky.unspecced.getAtmosphereRecommendations'
    AppBskyUnspeccedGetAtmosphereRecommendedActivity: str = 'app.bsky.unspecced.getAtmosphereRecommendedActivity'
    AppBskyUnspeccedGetAtmosphereRecordView: str = 'app.bsky.unspecced.getAtmosphereRecordView'
    AppBskyUnspeccedGetAtmosphereRecordViews: str = 'app.bsky.unspecced.getAtmosphereRecordViews'
    AppBskyUnspeccedGetAtmosphereTimelineV2: str = 'app.bsky.unspecced.getAtmosphereTimelineV2'
    AppBskyUnspeccedGetConfig: str = 'app.bsky.unspecced.getConfig'
    AppBskyUnspeccedGetOnboardingSuggestedStarterPacks: str = 'app.bsky.unspecced.getOnboardingSuggestedStarterPacks'
    AppBskyUnspeccedGetOnboardingSuggestedStarterPacksSkeleton: str = (
        'app.bsky.unspecced.getOnboardingSuggestedStarterPacksSkeleton'
    )
    AppBskyUnspeccedGetOnboardingSuggestedUsersSkeleton: str = 'app.bsky.unspecced.getOnboardingSuggestedUsersSkeleton'
    AppBskyUnspeccedGetPopularFeedGenerators: str = 'app.bsky.unspecced.getPopularFeedGenerators'
    AppBskyUnspeccedGetPostThreadOtherV2: str = 'app.bsky.unspecced.getPostThreadOtherV2'
    AppBskyUnspeccedGetPostThreadV2: str = 'app.bsky.unspecced.getPostThreadV2'
    AppBskyUnspeccedGetSuggestedFeeds: str = 'app.bsky.unspecced.getSuggestedFeeds'
    AppBskyUnspeccedGetSuggestedFeedsSkeleton: str = 'app.bsky.unspecced.getSuggestedFeedsSkeleton'
    AppBskyUnspeccedGetSuggestedOnboardingUsers: str = 'app.bsky.unspecced.getSuggestedOnboardingUsers'
    AppBskyUnspeccedGetSuggestedStarterPacks: str = 'app.bsky.unspecced.getSuggestedStarterPacks'
    AppBskyUnspeccedGetSuggestedStarterPacksSkeleton: str = 'app.bsky.unspecced.getSuggestedStarterPacksSkeleton'
    AppBskyUnspeccedGetSuggestedUsers: str = 'app.bsky.unspecced.getSuggestedUsers'
    AppBskyUnspeccedGetSuggestedUsersForDiscover: str = 'app.bsky.unspecced.getSuggestedUsersForDiscover'
    AppBskyUnspeccedGetSuggestedUsersForDiscoverSkeleton: str = (
        'app.bsky.unspecced.getSuggestedUsersForDiscoverSkeleton'
    )
    AppBskyUnspeccedGetSuggestedUsersForExplore: str = 'app.bsky.unspecced.getSuggestedUsersForExplore'
    AppBskyUnspeccedGetSuggestedUsersForExploreSkeleton: str = 'app.bsky.unspecced.getSuggestedUsersForExploreSkeleton'
    AppBskyUnspeccedGetSuggestedUsersForSeeMore: str = 'app.bsky.unspecced.getSuggestedUsersForSeeMore'
    AppBskyUnspeccedGetSuggestedUsersForSeeMoreSkeleton: str = 'app.bsky.unspecced.getSuggestedUsersForSeeMoreSkeleton'
    AppBskyUnspeccedGetSuggestedUsersSkeleton: str = 'app.bsky.unspecced.getSuggestedUsersSkeleton'
    AppBskyUnspeccedGetSuggestionsSkeleton: str = 'app.bsky.unspecced.getSuggestionsSkeleton'
    AppBskyUnspeccedGetTaggedSuggestions: str = 'app.bsky.unspecced.getTaggedSuggestions'
    AppBskyUnspeccedGetTrendingTopics: str = 'app.bsky.unspecced.getTrendingTopics'
    AppBskyUnspeccedGetTrends: str = 'app.bsky.unspecced.getTrends'
    AppBskyUnspeccedGetTrendsSkeleton: str = 'app.bsky.unspecced.getTrendsSkeleton'
    AppBskyUnspeccedInitAgeAssurance: str = 'app.bsky.unspecced.initAgeAssurance'
    AppBskyUnspeccedSearchActorsSkeleton: str = 'app.bsky.unspecced.searchActorsSkeleton'
    AppBskyUnspeccedSearchPostsSkeleton: str = 'app.bsky.unspecced.searchPostsSkeleton'
    AppBskyUnspeccedSearchStarterPacksSkeleton: str = 'app.bsky.unspecced.searchStarterPacksSkeleton'
    AppBskyVideoAbortUpload: str = 'app.bsky.video.abortUpload'
    AppBskyVideoDefs: str = 'app.bsky.video.defs'
    AppBskyVideoFinishUpload: str = 'app.bsky.video.finishUpload'
    AppBskyVideoGetJobStatus: str = 'app.bsky.video.getJobStatus'
    AppBskyVideoGetUploadLimits: str = 'app.bsky.video.getUploadLimits'
    AppBskyVideoGetUploadStatus: str = 'app.bsky.video.getUploadStatus'
    AppBskyVideoStartUpload: str = 'app.bsky.video.startUpload'
    AppBskyVideoUploadPart: str = 'app.bsky.video.uploadPart'
    AppBskyVideoUploadVideo: str = 'app.bsky.video.uploadVideo'
    ChatBskyActorDeclaration: str = 'chat.bsky.actor.declaration'
    ChatBskyActorDefs: str = 'chat.bsky.actor.defs'
    ChatBskyActorDeleteAccount: str = 'chat.bsky.actor.deleteAccount'
    ChatBskyActorExportAccountData: str = 'chat.bsky.actor.exportAccountData'
    ChatBskyActorGetStatus: str = 'chat.bsky.actor.getStatus'
    ChatBskyConvoAcceptConvo: str = 'chat.bsky.convo.acceptConvo'
    ChatBskyConvoAddReaction: str = 'chat.bsky.convo.addReaction'
    ChatBskyConvoDefs: str = 'chat.bsky.convo.defs'
    ChatBskyConvoDeleteMessageForSelf: str = 'chat.bsky.convo.deleteMessageForSelf'
    ChatBskyConvoGetConvo: str = 'chat.bsky.convo.getConvo'
    ChatBskyConvoGetConvoAvailability: str = 'chat.bsky.convo.getConvoAvailability'
    ChatBskyConvoGetConvoForMembers: str = 'chat.bsky.convo.getConvoForMembers'
    ChatBskyConvoGetConvoMembers: str = 'chat.bsky.convo.getConvoMembers'
    ChatBskyConvoGetLog: str = 'chat.bsky.convo.getLog'
    ChatBskyConvoGetMessages: str = 'chat.bsky.convo.getMessages'
    ChatBskyConvoGetUnreadCounts: str = 'chat.bsky.convo.getUnreadCounts'
    ChatBskyConvoLeaveConvo: str = 'chat.bsky.convo.leaveConvo'
    ChatBskyConvoListConvoRequests: str = 'chat.bsky.convo.listConvoRequests'
    ChatBskyConvoListConvos: str = 'chat.bsky.convo.listConvos'
    ChatBskyConvoLockConvo: str = 'chat.bsky.convo.lockConvo'
    ChatBskyConvoMuteConvo: str = 'chat.bsky.convo.muteConvo'
    ChatBskyConvoRemoveReaction: str = 'chat.bsky.convo.removeReaction'
    ChatBskyConvoSendMessage: str = 'chat.bsky.convo.sendMessage'
    ChatBskyConvoSendMessageBatch: str = 'chat.bsky.convo.sendMessageBatch'
    ChatBskyConvoUnlockConvo: str = 'chat.bsky.convo.unlockConvo'
    ChatBskyConvoUnmuteConvo: str = 'chat.bsky.convo.unmuteConvo'
    ChatBskyConvoUpdateAllRead: str = 'chat.bsky.convo.updateAllRead'
    ChatBskyConvoUpdateRead: str = 'chat.bsky.convo.updateRead'
    ChatBskyEmbedJoinLink: str = 'chat.bsky.embed.joinLink'
    ChatBskyGroupAddMembers: str = 'chat.bsky.group.addMembers'
    ChatBskyGroupApproveJoinRequest: str = 'chat.bsky.group.approveJoinRequest'
    ChatBskyGroupCreateGroup: str = 'chat.bsky.group.createGroup'
    ChatBskyGroupCreateJoinLink: str = 'chat.bsky.group.createJoinLink'
    ChatBskyGroupDefs: str = 'chat.bsky.group.defs'
    ChatBskyGroupDisableJoinLink: str = 'chat.bsky.group.disableJoinLink'
    ChatBskyGroupEditGroup: str = 'chat.bsky.group.editGroup'
    ChatBskyGroupEditJoinLink: str = 'chat.bsky.group.editJoinLink'
    ChatBskyGroupEnableJoinLink: str = 'chat.bsky.group.enableJoinLink'
    ChatBskyGroupGetJoinLinkPreviews: str = 'chat.bsky.group.getJoinLinkPreviews'
    ChatBskyGroupListJoinRequests: str = 'chat.bsky.group.listJoinRequests'
    ChatBskyGroupListMutualGroups: str = 'chat.bsky.group.listMutualGroups'
    ChatBskyGroupRejectJoinRequest: str = 'chat.bsky.group.rejectJoinRequest'
    ChatBskyGroupRemoveMembers: str = 'chat.bsky.group.removeMembers'
    ChatBskyGroupRequestJoin: str = 'chat.bsky.group.requestJoin'
    ChatBskyGroupUpdateJoinRequestsRead: str = 'chat.bsky.group.updateJoinRequestsRead'
    ChatBskyGroupWithdrawJoinRequest: str = 'chat.bsky.group.withdrawJoinRequest'
    ChatBskyModerationDefs: str = 'chat.bsky.moderation.defs'
    ChatBskyModerationGetActorMetadata: str = 'chat.bsky.moderation.getActorMetadata'
    ChatBskyModerationGetConvo: str = 'chat.bsky.moderation.getConvo'
    ChatBskyModerationGetConvoMembers: str = 'chat.bsky.moderation.getConvoMembers'
    ChatBskyModerationGetConvos: str = 'chat.bsky.moderation.getConvos'
    ChatBskyModerationGetMessageContext: str = 'chat.bsky.moderation.getMessageContext'
    ChatBskyModerationSubscribeModEvents: str = 'chat.bsky.moderation.subscribeModEvents'
    ChatBskyModerationUpdateActorAccess: str = 'chat.bsky.moderation.updateActorAccess'
    ChatBskyNotificationDefs: str = 'chat.bsky.notification.defs'
    ChatBskyNotificationGetPreferences: str = 'chat.bsky.notification.getPreferences'
    ChatBskyNotificationPutPreferences: str = 'chat.bsky.notification.putPreferences'
    ComAtprotoAdminDefs: str = 'com.atproto.admin.defs'
    ComAtprotoAdminDeleteAccount: str = 'com.atproto.admin.deleteAccount'
    ComAtprotoAdminDisableAccountInvites: str = 'com.atproto.admin.disableAccountInvites'
    ComAtprotoAdminDisableInviteCodes: str = 'com.atproto.admin.disableInviteCodes'
    ComAtprotoAdminEnableAccountInvites: str = 'com.atproto.admin.enableAccountInvites'
    ComAtprotoAdminGetAccountInfo: str = 'com.atproto.admin.getAccountInfo'
    ComAtprotoAdminGetAccountInfos: str = 'com.atproto.admin.getAccountInfos'
    ComAtprotoAdminGetInviteCodes: str = 'com.atproto.admin.getInviteCodes'
    ComAtprotoAdminGetSubjectStatus: str = 'com.atproto.admin.getSubjectStatus'
    ComAtprotoAdminSearchAccounts: str = 'com.atproto.admin.searchAccounts'
    ComAtprotoAdminSendEmail: str = 'com.atproto.admin.sendEmail'
    ComAtprotoAdminUpdateAccountEmail: str = 'com.atproto.admin.updateAccountEmail'
    ComAtprotoAdminUpdateAccountHandle: str = 'com.atproto.admin.updateAccountHandle'
    ComAtprotoAdminUpdateAccountPassword: str = 'com.atproto.admin.updateAccountPassword'
    ComAtprotoAdminUpdateAccountSigningKey: str = 'com.atproto.admin.updateAccountSigningKey'
    ComAtprotoAdminUpdateSubjectStatus: str = 'com.atproto.admin.updateSubjectStatus'
    ComAtprotoIdentityDefs: str = 'com.atproto.identity.defs'
    ComAtprotoIdentityGetRecommendedDidCredentials: str = 'com.atproto.identity.getRecommendedDidCredentials'
    ComAtprotoIdentityRefreshIdentity: str = 'com.atproto.identity.refreshIdentity'
    ComAtprotoIdentityRequestPlcOperationSignature: str = 'com.atproto.identity.requestPlcOperationSignature'
    ComAtprotoIdentityResolveDid: str = 'com.atproto.identity.resolveDid'
    ComAtprotoIdentityResolveHandle: str = 'com.atproto.identity.resolveHandle'
    ComAtprotoIdentityResolveIdentity: str = 'com.atproto.identity.resolveIdentity'
    ComAtprotoIdentitySignPlcOperation: str = 'com.atproto.identity.signPlcOperation'
    ComAtprotoIdentitySubmitPlcOperation: str = 'com.atproto.identity.submitPlcOperation'
    ComAtprotoIdentityUpdateHandle: str = 'com.atproto.identity.updateHandle'
    ComAtprotoLabelDefs: str = 'com.atproto.label.defs'
    ComAtprotoLabelQueryLabels: str = 'com.atproto.label.queryLabels'
    ComAtprotoLabelRecord: str = 'com.atproto.label.record'
    ComAtprotoLabelSubscribeLabels: str = 'com.atproto.label.subscribeLabels'
    ComAtprotoLexiconResolveLexicon: str = 'com.atproto.lexicon.resolveLexicon'
    ComAtprotoLexiconSchema: str = 'com.atproto.lexicon.schema'
    ComAtprotoManagedspaceCheckAccess: str = 'com.atproto.managedspace.checkAccess'
    ComAtprotoManagedspacePolicy: str = 'com.atproto.managedspace.policy'
    ComAtprotoMemberspaceDefs: str = 'com.atproto.memberspace.defs'
    ComAtprotoMemberspaceListMembers: str = 'com.atproto.memberspace.listMembers'
    ComAtprotoMemberspaceMember: str = 'com.atproto.memberspace.member'
    ComAtprotoMemberspacePolicy: str = 'com.atproto.memberspace.policy'
    ComAtprotoMemberspacePutMembers: str = 'com.atproto.memberspace.putMembers'
    ComAtprotoMemberspaceRemoveMembers: str = 'com.atproto.memberspace.removeMembers'
    ComAtprotoModerationCreateReport: str = 'com.atproto.moderation.createReport'
    ComAtprotoModerationDefs: str = 'com.atproto.moderation.defs'
    ComAtprotoPersonalspacePolicy: str = 'com.atproto.personalspace.policy'
    ComAtprotoRepoApplyWrites: str = 'com.atproto.repo.applyWrites'
    ComAtprotoRepoCreateRecord: str = 'com.atproto.repo.createRecord'
    ComAtprotoRepoDefs: str = 'com.atproto.repo.defs'
    ComAtprotoRepoDeleteRecord: str = 'com.atproto.repo.deleteRecord'
    ComAtprotoRepoDescribeRepo: str = 'com.atproto.repo.describeRepo'
    ComAtprotoRepoGetRecord: str = 'com.atproto.repo.getRecord'
    ComAtprotoRepoImportRepo: str = 'com.atproto.repo.importRepo'
    ComAtprotoRepoListMissingBlobs: str = 'com.atproto.repo.listMissingBlobs'
    ComAtprotoRepoListRecords: str = 'com.atproto.repo.listRecords'
    ComAtprotoRepoPutRecord: str = 'com.atproto.repo.putRecord'
    ComAtprotoRepoStrongRef: str = 'com.atproto.repo.strongRef'
    ComAtprotoRepoUploadBlob: str = 'com.atproto.repo.uploadBlob'
    ComAtprotoServerActivateAccount: str = 'com.atproto.server.activateAccount'
    ComAtprotoServerCheckAccountStatus: str = 'com.atproto.server.checkAccountStatus'
    ComAtprotoServerConfirmEmail: str = 'com.atproto.server.confirmEmail'
    ComAtprotoServerCreateAccount: str = 'com.atproto.server.createAccount'
    ComAtprotoServerCreateAppPassword: str = 'com.atproto.server.createAppPassword'
    ComAtprotoServerCreateInviteCode: str = 'com.atproto.server.createInviteCode'
    ComAtprotoServerCreateInviteCodes: str = 'com.atproto.server.createInviteCodes'
    ComAtprotoServerCreateSession: str = 'com.atproto.server.createSession'
    ComAtprotoServerDeactivateAccount: str = 'com.atproto.server.deactivateAccount'
    ComAtprotoServerDefs: str = 'com.atproto.server.defs'
    ComAtprotoServerDeleteAccount: str = 'com.atproto.server.deleteAccount'
    ComAtprotoServerDeleteSession: str = 'com.atproto.server.deleteSession'
    ComAtprotoServerDescribeServer: str = 'com.atproto.server.describeServer'
    ComAtprotoServerGetAccountInviteCodes: str = 'com.atproto.server.getAccountInviteCodes'
    ComAtprotoServerGetServiceAuth: str = 'com.atproto.server.getServiceAuth'
    ComAtprotoServerGetSession: str = 'com.atproto.server.getSession'
    ComAtprotoServerListAppPasswords: str = 'com.atproto.server.listAppPasswords'
    ComAtprotoServerRefreshSession: str = 'com.atproto.server.refreshSession'
    ComAtprotoServerRequestAccountDelete: str = 'com.atproto.server.requestAccountDelete'
    ComAtprotoServerRequestEmailConfirmation: str = 'com.atproto.server.requestEmailConfirmation'
    ComAtprotoServerRequestEmailUpdate: str = 'com.atproto.server.requestEmailUpdate'
    ComAtprotoServerRequestPasswordReset: str = 'com.atproto.server.requestPasswordReset'
    ComAtprotoServerReserveKemKey: str = 'com.atproto.server.reserveKemKey'
    ComAtprotoServerReserveSigningKey: str = 'com.atproto.server.reserveSigningKey'
    ComAtprotoServerResetPassword: str = 'com.atproto.server.resetPassword'
    ComAtprotoServerRevokeAppPassword: str = 'com.atproto.server.revokeAppPassword'
    ComAtprotoServerUpdateEmail: str = 'com.atproto.server.updateEmail'
    ComAtprotoSpaceApplyWrites: str = 'com.atproto.space.applyWrites'
    ComAtprotoSpaceAuthorizeSpaceSync: str = 'com.atproto.space.authorizeSpaceSync'
    ComAtprotoSpaceClearRecords: str = 'com.atproto.space.clearRecords'
    ComAtprotoSpaceConfirmRegistration: str = 'com.atproto.space.confirmRegistration'
    ComAtprotoSpaceCreateRecord: str = 'com.atproto.space.createRecord'
    ComAtprotoSpaceCreateSpace: str = 'com.atproto.space.createSpace'
    ComAtprotoSpaceDefs: str = 'com.atproto.space.defs'
    ComAtprotoSpaceDeleteRecord: str = 'com.atproto.space.deleteRecord'
    ComAtprotoSpaceDeleteSpace: str = 'com.atproto.space.deleteSpace'
    ComAtprotoSpaceExportSpaceMeta: str = 'com.atproto.space.exportSpaceMeta'
    ComAtprotoSpaceGetBlob: str = 'com.atproto.space.getBlob'
    ComAtprotoSpaceGetDelegationToken: str = 'com.atproto.space.getDelegationToken'
    ComAtprotoSpaceGetLatestCommit: str = 'com.atproto.space.getLatestCommit'
    ComAtprotoSpaceGetRecord: str = 'com.atproto.space.getRecord'
    ComAtprotoSpaceGetRepo: str = 'com.atproto.space.getRepo'
    ComAtprotoSpaceGetSpace: str = 'com.atproto.space.getSpace'
    ComAtprotoSpaceImportRepo: str = 'com.atproto.space.importRepo'
    ComAtprotoSpaceImportSpaceMeta: str = 'com.atproto.space.importSpaceMeta'
    ComAtprotoSpaceListBlobs: str = 'com.atproto.space.listBlobs'
    ComAtprotoSpaceListRecords: str = 'com.atproto.space.listRecords'
    ComAtprotoSpaceListRepoOps: str = 'com.atproto.space.listRepoOps'
    ComAtprotoSpaceListSpaces: str = 'com.atproto.space.listSpaces'
    ComAtprotoSpaceListWriters: str = 'com.atproto.space.listWriters'
    ComAtprotoSpaceNotifyCredentialsRevoked: str = 'com.atproto.space.notifyCredentialsRevoked'
    ComAtprotoSpaceNotifyRepoUpdate: str = 'com.atproto.space.notifyRepoUpdate'
    ComAtprotoSpaceNotifySpaceUpdate: str = 'com.atproto.space.notifySpaceUpdate'
    ComAtprotoSpacePolicy: str = 'com.atproto.space.policy'
    ComAtprotoSpacePutRecord: str = 'com.atproto.space.putRecord'
    ComAtprotoSpaceRemoveWriter: str = 'com.atproto.space.removeWriter'
    ComAtprotoSpaceUpdateSpace: str = 'com.atproto.space.updateSpace'
    ComAtprotoSyncDefs: str = 'com.atproto.sync.defs'
    ComAtprotoSyncGetBlob: str = 'com.atproto.sync.getBlob'
    ComAtprotoSyncGetBlocks: str = 'com.atproto.sync.getBlocks'
    ComAtprotoSyncGetCheckout: str = 'com.atproto.sync.getCheckout'
    ComAtprotoSyncGetHead: str = 'com.atproto.sync.getHead'
    ComAtprotoSyncGetHostStatus: str = 'com.atproto.sync.getHostStatus'
    ComAtprotoSyncGetLatestCommit: str = 'com.atproto.sync.getLatestCommit'
    ComAtprotoSyncGetRecord: str = 'com.atproto.sync.getRecord'
    ComAtprotoSyncGetRepo: str = 'com.atproto.sync.getRepo'
    ComAtprotoSyncGetRepoStatus: str = 'com.atproto.sync.getRepoStatus'
    ComAtprotoSyncListBlobs: str = 'com.atproto.sync.listBlobs'
    ComAtprotoSyncListHosts: str = 'com.atproto.sync.listHosts'
    ComAtprotoSyncListRepos: str = 'com.atproto.sync.listRepos'
    ComAtprotoSyncListReposByCollection: str = 'com.atproto.sync.listReposByCollection'
    ComAtprotoSyncNotifyOfUpdate: str = 'com.atproto.sync.notifyOfUpdate'
    ComAtprotoSyncRequestCrawl: str = 'com.atproto.sync.requestCrawl'
    ComAtprotoSyncSubscribeRepos: str = 'com.atproto.sync.subscribeRepos'
    ComAtprotoTempAddReservedHandle: str = 'com.atproto.temp.addReservedHandle'
    ComAtprotoTempCheckHandleAvailability: str = 'com.atproto.temp.checkHandleAvailability'
    ComAtprotoTempCheckSignupQueue: str = 'com.atproto.temp.checkSignupQueue'
    ComAtprotoTempDereferenceScope: str = 'com.atproto.temp.dereferenceScope'
    ComAtprotoTempFetchLabels: str = 'com.atproto.temp.fetchLabels'
    ComAtprotoTempRequestPhoneVerification: str = 'com.atproto.temp.requestPhoneVerification'
    ComAtprotoTempRevokeAccountCredentials: str = 'com.atproto.temp.revokeAccountCredentials'
    ComGermnetworkDeclaration: str = 'com.germnetwork.declaration'
    InternalBskyActorGetProfiles: str = 'internal.bsky.actor.getProfiles'
    InternalBskyContactSendNotification: str = 'internal.bsky.contact.sendNotification'
    InternalBskyFeedGetAuthorFeed: str = 'internal.bsky.feed.getAuthorFeed'
    InternalBskyFeedGetPostThread: str = 'internal.bsky.feed.getPostThread'
    InternalBskyFeedGetPosts: str = 'internal.bsky.feed.getPosts'
    InternalBskyFeedGetQuotes: str = 'internal.bsky.feed.getQuotes'
    InternalBskyGraphGetRelationships: str = 'internal.bsky.graph.getRelationships'
    InternalBskyIdentityResolveHandle: str = 'internal.bsky.identity.resolveHandle'
    InternalBskyModerationDefs: str = 'internal.bsky.moderation.defs'
    InternalBskyUnspeccedGetTrends: str = 'internal.bsky.unspecced.getTrends'
    NetworkBskyJetstreamGetBlock: str = 'network.bsky.jetstream.getBlock'
    NetworkBskyJetstreamGetSegment: str = 'network.bsky.jetstream.getSegment'
    NetworkBskyJetstreamGetZstdDictionary: str = 'network.bsky.jetstream.getZstdDictionary'
    NetworkBskyJetstreamListSegments: str = 'network.bsky.jetstream.listSegments'
    NetworkBskyJetstreamPlanSnapshot: str = 'network.bsky.jetstream.planSnapshot'
    NetworkBskyJetstreamSubscribeEvents: str = 'network.bsky.jetstream.subscribeEvents'
    PlaceStreamDefs: str = 'place.stream.defs'
    PlaceStreamLivestream: str = 'place.stream.livestream'
    PlaceStreamBadgeDefs: str = 'place.stream.badge.defs'
    PlaceStreamChatDefs: str = 'place.stream.chat.defs'
    PlaceStreamChatPinnedRecord: str = 'place.stream.chat.pinnedRecord'
    PlaceStreamChatProfile: str = 'place.stream.chat.profile'
    SiteStandardDocument: str = 'site.standard.document'
    SiteStandardPublication: str = 'site.standard.publication'
    SiteStandardGraphRecommend: str = 'site.standard.graph.recommend'
    SiteStandardGraphSubscription: str = 'site.standard.graph.subscription'
    SiteStandardThemeBasic: str = 'site.standard.theme.basic'
    SiteStandardThemeColor: str = 'site.standard.theme.color'
    SocialGrainDefs: str = 'social.grain.defs'
    SocialGrainFavorite: str = 'social.grain.favorite'
    SocialGrainGallery: str = 'social.grain.gallery'
    SocialGrainPhoto: str = 'social.grain.photo'
    SocialGrainGalleryItem: str = 'social.grain.gallery.item'
    ToolsOzoneCommunicationCreateTemplate: str = 'tools.ozone.communication.createTemplate'
    ToolsOzoneCommunicationDefs: str = 'tools.ozone.communication.defs'
    ToolsOzoneCommunicationDeleteTemplate: str = 'tools.ozone.communication.deleteTemplate'
    ToolsOzoneCommunicationListTemplates: str = 'tools.ozone.communication.listTemplates'
    ToolsOzoneCommunicationUpdateTemplate: str = 'tools.ozone.communication.updateTemplate'
    ToolsOzoneHostingGetAccountHistory: str = 'tools.ozone.hosting.getAccountHistory'
    ToolsOzoneInboxAckPushNotifications: str = 'tools.ozone.inbox.ackPushNotifications'
    ToolsOzoneInboxAppealActionedSubject: str = 'tools.ozone.inbox.appealActionedSubject'
    ToolsOzoneInboxClaimPushNotifications: str = 'tools.ozone.inbox.claimPushNotifications'
    ToolsOzoneInboxDefs: str = 'tools.ozone.inbox.defs'
    ToolsOzoneInboxGetAccountStatus: str = 'tools.ozone.inbox.getAccountStatus'
    ToolsOzoneInboxGetActionedSubject: str = 'tools.ozone.inbox.getActionedSubject'
    ToolsOzoneInboxGetNotificationPreferences: str = 'tools.ozone.inbox.getNotificationPreferences'
    ToolsOzoneInboxGetPushPreference: str = 'tools.ozone.inbox.getPushPreference'
    ToolsOzoneInboxGetReport: str = 'tools.ozone.inbox.getReport'
    ToolsOzoneInboxGetUnreadCount: str = 'tools.ozone.inbox.getUnreadCount'
    ToolsOzoneInboxListActionedSubjects: str = 'tools.ozone.inbox.listActionedSubjects'
    ToolsOzoneInboxListNotifications: str = 'tools.ozone.inbox.listNotifications'
    ToolsOzoneInboxListReports: str = 'tools.ozone.inbox.listReports'
    ToolsOzoneInboxPutNotificationPreferences: str = 'tools.ozone.inbox.putNotificationPreferences'
    ToolsOzoneInboxUpdateSeen: str = 'tools.ozone.inbox.updateSeen'
    ToolsOzoneModerationCancelScheduledActions: str = 'tools.ozone.moderation.cancelScheduledActions'
    ToolsOzoneModerationDefs: str = 'tools.ozone.moderation.defs'
    ToolsOzoneModerationEmitEvent: str = 'tools.ozone.moderation.emitEvent'
    ToolsOzoneModerationEmitEvents: str = 'tools.ozone.moderation.emitEvents'
    ToolsOzoneModerationGetAccountPreferences: str = 'tools.ozone.moderation.getAccountPreferences'
    ToolsOzoneModerationGetAccountTimeline: str = 'tools.ozone.moderation.getAccountTimeline'
    ToolsOzoneModerationGetEvent: str = 'tools.ozone.moderation.getEvent'
    ToolsOzoneModerationGetRecord: str = 'tools.ozone.moderation.getRecord'
    ToolsOzoneModerationGetRecords: str = 'tools.ozone.moderation.getRecords'
    ToolsOzoneModerationGetRepo: str = 'tools.ozone.moderation.getRepo'
    ToolsOzoneModerationGetReporterStats: str = 'tools.ozone.moderation.getReporterStats'
    ToolsOzoneModerationGetRepos: str = 'tools.ozone.moderation.getRepos'
    ToolsOzoneModerationGetSubjects: str = 'tools.ozone.moderation.getSubjects'
    ToolsOzoneModerationListScheduledActions: str = 'tools.ozone.moderation.listScheduledActions'
    ToolsOzoneModerationQueryEvents: str = 'tools.ozone.moderation.queryEvents'
    ToolsOzoneModerationQueryStatuses: str = 'tools.ozone.moderation.queryStatuses'
    ToolsOzoneModerationScheduleAction: str = 'tools.ozone.moderation.scheduleAction'
    ToolsOzoneModerationSearchRepos: str = 'tools.ozone.moderation.searchRepos'
    ToolsOzoneQueueAssignModerator: str = 'tools.ozone.queue.assignModerator'
    ToolsOzoneQueueCreateQueue: str = 'tools.ozone.queue.createQueue'
    ToolsOzoneQueueDefs: str = 'tools.ozone.queue.defs'
    ToolsOzoneQueueDeleteQueue: str = 'tools.ozone.queue.deleteQueue'
    ToolsOzoneQueueGetAssignments: str = 'tools.ozone.queue.getAssignments'
    ToolsOzoneQueueListQueues: str = 'tools.ozone.queue.listQueues'
    ToolsOzoneQueueRouteReports: str = 'tools.ozone.queue.routeReports'
    ToolsOzoneQueueUnassignModerator: str = 'tools.ozone.queue.unassignModerator'
    ToolsOzoneQueueUpdateQueue: str = 'tools.ozone.queue.updateQueue'
    ToolsOzoneReportAssignModerator: str = 'tools.ozone.report.assignModerator'
    ToolsOzoneReportCloseReport: str = 'tools.ozone.report.closeReport'
    ToolsOzoneReportCloseReports: str = 'tools.ozone.report.closeReports'
    ToolsOzoneReportCreateActivity: str = 'tools.ozone.report.createActivity'
    ToolsOzoneReportDefs: str = 'tools.ozone.report.defs'
    ToolsOzoneReportGetAssignments: str = 'tools.ozone.report.getAssignments'
    ToolsOzoneReportGetHistoricalStats: str = 'tools.ozone.report.getHistoricalStats'
    ToolsOzoneReportGetLatestReport: str = 'tools.ozone.report.getLatestReport'
    ToolsOzoneReportGetLiveStats: str = 'tools.ozone.report.getLiveStats'
    ToolsOzoneReportGetReport: str = 'tools.ozone.report.getReport'
    ToolsOzoneReportGetStatGroupDetails: str = 'tools.ozone.report.getStatGroupDetails'
    ToolsOzoneReportListActivities: str = 'tools.ozone.report.listActivities'
    ToolsOzoneReportQueryActivities: str = 'tools.ozone.report.queryActivities'
    ToolsOzoneReportQueryModeratorActivity: str = 'tools.ozone.report.queryModeratorActivity'
    ToolsOzoneReportQueryReports: str = 'tools.ozone.report.queryReports'
    ToolsOzoneReportReassignQueue: str = 'tools.ozone.report.reassignQueue'
    ToolsOzoneReportRefreshStats: str = 'tools.ozone.report.refreshStats'
    ToolsOzoneReportUnassignModerator: str = 'tools.ozone.report.unassignModerator'
    ToolsOzoneSafelinkAddRule: str = 'tools.ozone.safelink.addRule'
    ToolsOzoneSafelinkDefs: str = 'tools.ozone.safelink.defs'
    ToolsOzoneSafelinkQueryEvents: str = 'tools.ozone.safelink.queryEvents'
    ToolsOzoneSafelinkQueryRules: str = 'tools.ozone.safelink.queryRules'
    ToolsOzoneSafelinkRemoveRule: str = 'tools.ozone.safelink.removeRule'
    ToolsOzoneSafelinkSyncSource: str = 'tools.ozone.safelink.syncSource'
    ToolsOzoneSafelinkUpdateRule: str = 'tools.ozone.safelink.updateRule'
    ToolsOzoneServerGetCapabilities: str = 'tools.ozone.server.getCapabilities'
    ToolsOzoneServerGetConfig: str = 'tools.ozone.server.getConfig'
    ToolsOzoneSetAddValues: str = 'tools.ozone.set.addValues'
    ToolsOzoneSetDefs: str = 'tools.ozone.set.defs'
    ToolsOzoneSetDeleteSet: str = 'tools.ozone.set.deleteSet'
    ToolsOzoneSetDeleteValues: str = 'tools.ozone.set.deleteValues'
    ToolsOzoneSetGetValues: str = 'tools.ozone.set.getValues'
    ToolsOzoneSetQuerySets: str = 'tools.ozone.set.querySets'
    ToolsOzoneSetUpsertSet: str = 'tools.ozone.set.upsertSet'
    ToolsOzoneSettingDefs: str = 'tools.ozone.setting.defs'
    ToolsOzoneSettingListOptions: str = 'tools.ozone.setting.listOptions'
    ToolsOzoneSettingRemoveOptions: str = 'tools.ozone.setting.removeOptions'
    ToolsOzoneSettingUpsertOption: str = 'tools.ozone.setting.upsertOption'
    ToolsOzoneSignatureDefs: str = 'tools.ozone.signature.defs'
    ToolsOzoneSignatureFindCorrelation: str = 'tools.ozone.signature.findCorrelation'
    ToolsOzoneSignatureFindRelatedAccounts: str = 'tools.ozone.signature.findRelatedAccounts'
    ToolsOzoneSignatureSearchAccounts: str = 'tools.ozone.signature.searchAccounts'
    ToolsOzoneTeamAddMember: str = 'tools.ozone.team.addMember'
    ToolsOzoneTeamDefs: str = 'tools.ozone.team.defs'
    ToolsOzoneTeamDeleteMember: str = 'tools.ozone.team.deleteMember'
    ToolsOzoneTeamListMembers: str = 'tools.ozone.team.listMembers'
    ToolsOzoneTeamListOnlineMembers: str = 'tools.ozone.team.listOnlineMembers'
    ToolsOzoneTeamUpdateMember: str = 'tools.ozone.team.updateMember'
    ToolsOzoneVerificationDefs: str = 'tools.ozone.verification.defs'
    ToolsOzoneVerificationGrantVerifications: str = 'tools.ozone.verification.grantVerifications'
    ToolsOzoneVerificationListVerifications: str = 'tools.ozone.verification.listVerifications'
    ToolsOzoneVerificationRevokeVerifications: str = 'tools.ozone.verification.revokeVerifications'


ids = _Ids()
