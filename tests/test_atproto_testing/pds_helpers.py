import inspect
import typing as t

from atproto_client import AsyncClient, Client, models
from atproto_testing import Account, MemoryPds

AnyClient = t.Union[Client, AsyncClient]

POST: t.Final = 'app.bsky.feed.post'
CREATED_AT: t.Final = '2026-12-23T00:00:00.000Z'


async def finish(result: t.Any) -> t.Any:
    """Get the result of a method of either client."""
    return await result if inspect.isawaitable(result) else result


def make_post(text: str, **kwargs: t.Any) -> t.Dict[str, t.Any]:
    return {'$type': POST, 'text': text, 'createdAt': CREATED_AT, **kwargs}


def login(pds: MemoryPds, account: Account) -> Client:
    client = pds.client()
    client.login(account.handle, account.password)
    return client


def create_post(client: Client, account: Account, text: str, **kwargs: t.Any) -> t.Any:
    data = {'repo': account.did, 'collection': POST, 'record': make_post(text), **kwargs}
    return client.com.atproto.repo.create_record(t.cast('models.ComAtprotoRepoCreateRecord.DataDict', data))
