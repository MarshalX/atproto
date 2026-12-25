import typing as t

import typing_extensions as te

from atproto_oauth.models import OAuthSessionData, OAuthStateData

DEFAULT_STATE_TTL: t.Final = 3600.0

V = t.TypeVar('V')


class Store(te.Protocol[V]):
    """Key-value storage."""

    def get(self, key: str) -> t.Optional[t.Union[V, t.Dict[str, t.Any]]]:
        """Return the value of the key, or :obj:`None` when there is none.

        The value may come back as the dictionary its ``to_dict()`` made.
        """
        ...

    def set(self, key: str, value: V) -> None:
        """Store the value in place of the previous one of the key."""
        ...

    def delete(self, key: str) -> None:
        """Delete the key. Must not fail when there is none."""
        ...


class AsyncStore(te.Protocol[V]):
    """Asynchronous key-value storage."""

    async def get(self, key: str) -> t.Optional[t.Union[V, t.Dict[str, t.Any]]]:
        """Return the value of the key, or :obj:`None` when there is none.

        The value may come back as the dictionary its ``to_dict()`` made.
        """
        ...

    async def set(self, key: str, value: V) -> None:
        """Store the value in place of the previous one of the key."""
        ...

    async def delete(self, key: str) -> None:
        """Delete the key. Must not fail when there is none."""
        ...


@te.runtime_checkable
class AtomicSessionStore(Store[OAuthSessionData], te.Protocol):
    """Session storage that several processes can share without overwriting a newer session."""

    def compare_and_set(self, key: str, expected: OAuthSessionData, value: t.Optional[OAuthSessionData]) -> bool:
        """Replace the expected session in one atomic step, or delete it when the new value is :obj:`None`.

        Returns:
            :obj:`bool`: Whether the expected session was stored. Nothing changes when it was not.
        """
        ...


class AsyncAtomicSessionStore(AsyncStore[OAuthSessionData], te.Protocol):
    """Asynchronous counterpart of :class:`AtomicSessionStore`."""

    async def compare_and_set(self, key: str, expected: OAuthSessionData, value: t.Optional[OAuthSessionData]) -> bool:
        """Replace the expected session in one atomic step, or delete it when the new value is :obj:`None`.

        Returns:
            :obj:`bool`: Whether the expected session was stored. Nothing changes when it was not.
        """
        ...


StateStore = Store[OAuthStateData]
SessionStore = Store[OAuthSessionData]
AsyncStateStore = AsyncStore[OAuthStateData]
AsyncSessionStore = AsyncStore[OAuthSessionData]
