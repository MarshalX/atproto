import pytest
from atproto_server.auth import _bounded


def test_budget_accumulates_up_to_one_minute(monkeypatch: pytest.MonkeyPatch) -> None:
    now = [100.0]
    monkeypatch.setattr(_bounded.time, 'monotonic', lambda: now[0])
    budget = _bounded.Budget(3)
    assert [budget.spend() for _ in range(4)] == [True, True, True, False]

    now[0] += 20
    assert [budget.spend() for _ in range(2)] == [True, False]

    now[0] += 3600
    assert [budget.spend() for _ in range(4)] == [True, True, True, False]
