import typing as t

from atproto_server.exceptions import AuthRequiredError, MissingCredentialsError

if t.TYPE_CHECKING:
    from atproto_server.http import XrpcRequest


def bearer_error(message: str, code: str) -> AuthRequiredError:
    """Build a refusal of a bearer token. The code goes to the ``WWW-Authenticate`` header."""
    return AuthRequiredError(message, www_authenticate=f'Bearer error="{code}"')


def get_credentials(request: 'XrpcRequest', scheme: str, challenge: str) -> str:
    """Get what follows the scheme in the ``Authorization`` header.

    Args:
        request: Request to read.
        scheme: Expected scheme.
        challenge: ``WWW-Authenticate`` header of the refusal.

    Raises:
        :class:`MissingCredentialsError`: The header is absent or has another scheme.
        :class:`AuthRequiredError`: The header is repeated.
    """
    values = request.headers.get_all('authorization')
    if len(values) > 1:
        raise AuthRequiredError('Repeated Authorization header', www_authenticate=challenge)

    value = values[0] if values else ''
    actual_scheme, _, credentials = value.strip().partition(' ')
    if actual_scheme.lower() != scheme.lower():
        raise MissingCredentialsError(f'{scheme} credentials required', www_authenticate=challenge)

    return credentials.strip()


def get_bearer_token(request: 'XrpcRequest') -> str:
    return get_credentials(request, 'Bearer', 'Bearer error="MissingBearer"')
