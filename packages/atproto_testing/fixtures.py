"""Fixtures for pytest.

Import them in ``conftest.py``, or add ``pytest_plugins = ['atproto_testing.fixtures']`` to the topmost one.
"""

import pytest

from atproto_testing.identities import Identities


@pytest.fixture
def identities() -> Identities:
    """Accounts of one test."""
    return Identities()
