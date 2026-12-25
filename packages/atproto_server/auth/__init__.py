import typing as t

from atproto_core.lazy_exports import lazy_exports

if t.TYPE_CHECKING:
    from atproto_server.auth.admin import AdminAuth, AdminCredentials, AsyncAdminAuth
    from atproto_server.auth.base import NO_AUTH, AsyncAuth, Auth, any_of
    from atproto_server.auth.bearer import AsyncBearerAuth, BearerAuth
    from atproto_server.auth.oauth import AsyncOAuthWebFlow, LoginFailure, OAuthWebFlow, SignedCookie
    from atproto_server.auth.replay import AsyncMemoryReplayStore, AsyncReplayStore, MemoryReplayStore, ReplayStore
    from atproto_server.auth.service import AsyncServiceAuth, ServiceAuth, ServiceCredentials
    from atproto_server.auth.session import ServiceSession, create_service_jwt

__getattr__, __dir__ = lazy_exports(
    __name__,
    attributes={
        'atproto_server.auth.admin': (
            'AdminAuth',
            'AdminCredentials',
            'AsyncAdminAuth',
        ),
        'atproto_server.auth.base': (
            'NO_AUTH',
            'AsyncAuth',
            'Auth',
            'any_of',
        ),
        'atproto_server.auth.bearer': (
            'AsyncBearerAuth',
            'BearerAuth',
        ),
        'atproto_server.auth.oauth': (
            'AsyncOAuthWebFlow',
            'LoginFailure',
            'OAuthWebFlow',
            'SignedCookie',
        ),
        'atproto_server.auth.replay': (
            'AsyncMemoryReplayStore',
            'AsyncReplayStore',
            'MemoryReplayStore',
            'ReplayStore',
        ),
        'atproto_server.auth.service': (
            'AsyncServiceAuth',
            'ServiceAuth',
            'ServiceCredentials',
        ),
        'atproto_server.auth.session': (
            'ServiceSession',
            'create_service_jwt',
        ),
    },
)

__all__ = [
    'NO_AUTH',
    'AdminAuth',
    'AdminCredentials',
    'AsyncAdminAuth',
    'AsyncAuth',
    'AsyncBearerAuth',
    'AsyncMemoryReplayStore',
    'AsyncOAuthWebFlow',
    'AsyncReplayStore',
    'AsyncServiceAuth',
    'Auth',
    'BearerAuth',
    'LoginFailure',
    'MemoryReplayStore',
    'OAuthWebFlow',
    'ReplayStore',
    'ServiceAuth',
    'ServiceCredentials',
    'ServiceSession',
    'SignedCookie',
    'any_of',
    'create_service_jwt',
]
