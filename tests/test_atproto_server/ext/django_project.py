"""Django project of the tests. Its settings can be configured only once in a process."""

import contextlib
import types
import typing as t

if t.TYPE_CHECKING:
    from django.urls import URLPattern, URLResolver

MIDDLEWARE: t.Final = (
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
)
READ_BODY: t.Final = f'{__name__}.create_reading_middleware'


def create_reading_middleware(get_response: t.Callable[..., t.Any]) -> t.Callable[..., t.Any]:
    """Create middleware that reads the body of every request."""
    from asgiref.sync import iscoroutinefunction

    def read_body(request: t.Any) -> t.Any:
        assert isinstance(request.body, bytes)
        return get_response(request)

    async def read_body_async(request: t.Any) -> t.Any:
        return await read_body(request)

    return read_body_async if iscoroutinefunction(get_response) else read_body


vars(create_reading_middleware).update(sync_capable=True, async_capable=True)


def configure() -> None:
    """Set the project up. Django Ninja needs it before it is imported."""
    import django
    from django.conf import settings

    if settings.configured:
        return

    settings.configure(
        ALLOWED_HOSTS=['127.0.0.1', 'localhost', 'testserver'],
        DATABASES={'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}},
        INSTALLED_APPS=['django.contrib.auth', 'django.contrib.contenttypes', 'django.contrib.sessions'],
        MIDDLEWARE=MIDDLEWARE,
        SECRET_KEY='tests',  # noqa: S106
        SESSION_ENGINE='django.contrib.sessions.backends.signed_cookies',
        USE_TZ=True,
    )
    django.setup()


@contextlib.contextmanager
def use_urls(
    create_patterns: t.Callable[[], 't.List[t.Union[URLPattern, URLResolver]]'], **settings: t.Any
) -> t.Generator[None, None, None]:
    """Run the project with other URL patterns and settings."""
    configure()
    from django.test import override_settings

    urls = types.ModuleType('urls')
    vars(urls)['urlpatterns'] = create_patterns()
    with override_settings(ROOT_URLCONF=urls, **settings):
        yield
