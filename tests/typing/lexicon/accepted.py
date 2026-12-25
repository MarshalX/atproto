import typing as t

import typing_extensions as te
from atproto_client import models
from atproto_lexicon import method

P = t.TypeVar('P')
D = t.TypeVar('D')
O = t.TypeVar('O')  # noqa: E741
M = t.TypeVar('M')


def query(module: method.QueryModule[P, O]) -> method.Query[P, O]:
    return module.Main


def procedure(module: method.ProcedureModule[P, D, O]) -> method.Procedure[P, D, O]:
    return module.Main


def subscription(module: method.SubscriptionModule[P, M]) -> method.Subscription[P, M]:
    return module.Main


te.assert_type(
    query(models.AppBskyFeedGetFeedSkeleton),
    method.Query[models.AppBskyFeedGetFeedSkeleton.ServerParams, models.AppBskyFeedGetFeedSkeleton.Response],
)
te.assert_type(
    query(models.AppBskyActorGetProfile),
    method.Query[models.AppBskyActorGetProfile.Params, models.AppBskyActorDefs.ProfileViewDetailed],
)
te.assert_type(query(models.ComAtprotoSyncGetRepo), method.Query[models.ComAtprotoSyncGetRepo.Params, bytes])
te.assert_type(query(models.ComAtprotoServerGetSession), method.Query[None, models.ComAtprotoServerGetSession.Response])

te.assert_type(
    procedure(models.ComAtprotoServerCreateInviteCodes),
    method.Procedure[
        None, models.ComAtprotoServerCreateInviteCodes.ServerData, models.ComAtprotoServerCreateInviteCodes.Response
    ],
)
te.assert_type(
    procedure(models.ComAtprotoRepoUploadBlob),
    method.Procedure[None, bytes, models.ComAtprotoRepoUploadBlob.Response],
)
te.assert_type(procedure(models.ComAtprotoServerDeleteSession), method.Procedure[None, None, None])

te.assert_type(
    subscription(models.ComAtprotoSyncSubscribeRepos),
    method.Subscription[models.ComAtprotoSyncSubscribeRepos.Params, models.ComAtprotoSyncSubscribeRepos.Message],
)

te.assert_type(
    models.AppBskyActorGetProfile.Main.output, t.Optional[t.Type[models.AppBskyActorDefs.ProfileViewDetailed]]
)
te.assert_type(models.AppBskyFeedGetFeedSkeleton.ServerParams(feed='at://a.b/c.d.e/f').limit, int)
te.assert_type(models.AppBskyFeedGetFeedSkeleton.Params(feed='at://a.b/c.d.e/f').limit, t.Optional[int])
te.assert_type(models.ComAtprotoServerCreateInviteCodes.ServerData(use_count=1).code_count, int)

error_name: models.AppBskyFeedGetFeedSkeleton.ErrorName = 'UnknownFeed'
message: models.ComAtprotoSyncSubscribeRepos.Message = models.ComAtprotoSyncSubscribeRepos.Info(name='OutdatedCursor')

hand_written: method.Query[models.AppBskyActorGetProfile.Params, models.AppBskyActorDefs.ProfileView] = method.Query(
    nsid='com.example.getProfile',
    params=models.AppBskyActorGetProfile.Params,
    output_ref=method.Lazy(lambda: models.AppBskyActorDefs.ProfileView),
)
