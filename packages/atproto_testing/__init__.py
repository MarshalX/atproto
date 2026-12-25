"""Tests of servers and clients without a network.

Names are imported on first access. Fixtures for pytest are in ``atproto_testing.fixtures``.
"""

import typing as t

from atproto_core.lazy_exports import lazy_exports

if t.TYPE_CHECKING:
    from atproto_testing.client import test_client
    from atproto_testing.identities import Identities, Identity
    from atproto_testing.lifespan import run_lifespans
    from atproto_testing.pds import MemoryPds
    from atproto_testing.sessions import Account
    from atproto_testing.subscription import subscribe

__getattr__, __dir__ = lazy_exports(
    __name__,
    attributes={
        'atproto_testing.client': ('test_client',),
        'atproto_testing.identities': ('Identities', 'Identity'),
        'atproto_testing.lifespan': ('run_lifespans',),
        'atproto_testing.pds': ('MemoryPds',),
        'atproto_testing.sessions': ('Account',),
        'atproto_testing.subscription': ('subscribe',),
    },
)

__all__ = [
    'Account',
    'Identities',
    'Identity',
    'MemoryPds',
    'run_lifespans',
    'subscribe',
    'test_client',
]
