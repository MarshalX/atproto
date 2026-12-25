import subprocess
import sys

import atproto_repo
import pytest
from atproto_repo import sync


def test_every_public_name_resolves() -> None:
    for name in atproto_repo.__all__:
        assert getattr(atproto_repo, name) is not None


@pytest.mark.parametrize(
    'module',
    ['_mst', 'commit', 'exceptions', 'proof', 'sync.tracker', 'tree', 'verify', 'writer'],
    ids=lambda name: name,
)
def test_modules_import_in_any_order(module: str) -> None:
    subprocess.run([sys.executable, '-c', f'import atproto_repo.{module}, atproto_core.car'], check=True)  # noqa: S603


def test_car_loads_only_the_tree() -> None:
    code = 'import sys, atproto_core.car\nprint("\\n".join(sys.modules))'
    modules = subprocess.run(  # noqa: S603
        [sys.executable, '-c', code], capture_output=True, text=True, check=True
    ).stdout.split()

    assert 'cryptography' not in modules
    assert 'atproto_client' not in modules
    assert {name for name in modules if name.startswith('atproto_repo.')} == {
        'atproto_repo._mst',
        'atproto_repo.exceptions',
    }


def test_following_loads_on_use() -> None:
    code = 'import sys, atproto_repo.sync\nprint("\\n".join(sys.modules))'
    modules = subprocess.run(  # noqa: S603
        [sys.executable, '-c', code], capture_output=True, text=True, check=True
    ).stdout.split()

    assert {name for name in modules if name.startswith('atproto_repo')} == {'atproto_repo', 'atproto_repo.sync'}
    assert not {'sqlite3', 'redis', 'httpx', 'atproto_client'}.intersection(modules)
    assert all(getattr(sync, name) is not None for name in sync.__all__)
