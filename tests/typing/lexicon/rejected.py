import typing as t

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


query(models.ComAtprotoRepoUploadBlob)  # pyrefly: ignore[bad-argument-type]
query(models.AppBskyFeedPost)  # pyrefly: ignore[bad-argument-type]
procedure(models.AppBskyActorGetProfile)  # pyrefly: ignore[bad-argument-type]
subscription(models.AppBskyActorGetProfile)  # pyrefly: ignore[bad-argument-type]

ProfileQuery = method.Query[models.AppBskyActorGetProfile.Params, models.AppBskyActorDefs.ProfileView]

other_output: ProfileQuery = query(models.AppBskyActorGetProfile)  # pyrefly: ignore[bad-assignment]
direct_type: ProfileQuery = method.Query('com.example.a', output_ref=models.AppBskyActorDefs.ProfileViewBasic)  # pyrefly: ignore[bad-assignment]
lazy_type: ProfileQuery = method.Query('com.example.a', output_ref=method.Lazy(lambda: bytes))  # pyrefly: ignore[bad-assignment]

no_default: int = models.AppBskyFeedGetFeedSkeleton.Params(feed='at://a.b/c.d.e/f').limit  # pyrefly: ignore[bad-assignment]
error_name: models.AppBskyFeedGetFeedSkeleton.ErrorName = 'Unknown'  # pyrefly: ignore[bad-assignment]
no_errors: models.AppBskyActorGetProfile.ErrorName = 'Unknown'  # pyrefly: ignore[bad-assignment]
message: models.ComAtprotoSyncSubscribeRepos.Message = models.AppBskyActorDefs.ProfileView(did='', handle='')  # pyrefly: ignore[bad-assignment]

models.AppBskyActorGetProfile.Main.nsid = 'com.example.a'  # pyrefly: ignore[read-only]
