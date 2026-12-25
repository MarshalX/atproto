import pytest


@pytest.fixture(params=[False, True], ids=['sync', 'async'])
def is_async(request: pytest.FixtureRequest) -> bool:
    return bool(request.param)
