import json
import os

from atproto import models
from atproto_crypto.jwk import generate_p256_jwk, load_private_jwk
from atproto_server import AsyncXrpcServer, Context
from atproto_server.auth import ServiceCredentials
from atproto_server.exceptions import ForbiddenError, InvalidRequestError
from atproto_server.labels import AsyncLabeler, SQLiteLabelStore

# A report of these accounts becomes a label at once. Nobody else can report.
MODERATORS = {'did:plc:kvwvcn5iqfooopmyzvb4qzba'}


def load_key() -> str:
    """Read the key of the labels from a file. Keep the file: copies of labels that others have do not fit a new key."""
    if not os.path.exists('labeler_key.json'):
        with open('labeler_key.json', 'w', opener=lambda path, flags: os.open(path, flags, 0o600)) as f:
            json.dump(generate_p256_jwk(), f)

    with open('labeler_key.json') as f:
        return f.read()


labeler = AsyncLabeler('did:plc:abc', load_private_jwk(json.loads(load_key())), SQLiteLabelStore('labels.db'))


@labeler.create_report
async def label_reported_post(
    data: models.ComAtprotoModerationCreateReport.Data, ctx: Context[ServiceCredentials]
) -> int:
    if ctx.auth.did not in MODERATORS:
        raise ForbiddenError('Only moderators can report')
    if not isinstance(data.subject, models.ComAtprotoRepoStrongRef.Main):
        raise InvalidRequestError('Only records can be reported')

    label = await labeler.create(data.subject.uri, 'spam')
    print(f'{label.uri} is labeled as {label.val}')
    return 1


server = AsyncXrpcServer()
server.include(labeler)

app = server.asgi()

if __name__ == '__main__':
    server.run(port=8000)  # for development
