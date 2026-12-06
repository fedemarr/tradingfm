from concurrent.futures import ThreadPoolExecutor
from decimal import Decimal

import pytest
from sqlalchemy.orm import sessionmaker

from app.budget import micros, reserve, settle, status
from app.db import Budget, Session


def test_shared_budget_and_persistence(database):
    with Session.begin() as s:
        reserve(s, "one", "trading", 2_000_000, {})
    with Session.begin() as s:
        settle(s, "one", 1_900_000, {"tokens": 123})
    with Session.begin() as s:
        reserve(s, "two", "planning", 2_600_000, {})
        settle(s, "two", 2_600_000, {})
    fresh = sessionmaker(database)
    with fresh() as s:
        assert status(s)["spent_usd"] == "4.5"
        assert status(s)["modules"] == {"trading": "1.9", "planning": "2.6"}
    with pytest.raises(ValueError), Session.begin() as s:
        reserve(s, "three", "trading", 1, {})


def test_atomic_concurrent_reservations():
    def attempt(i):
        try:
            with Session.begin() as s:
                reserve(s, str(i), "planning", 1_000_000, {})
            return True
        except ValueError:
            return False

    with ThreadPoolExecutor(max_workers=8) as pool:
        results = list(pool.map(attempt, range(8)))
    assert sum(results) == 1
    with Session() as s:
        assert s.get(Budget, 1).reserved == 1_000_000


def test_timeout_keeps_cost_blocks_retries():
    with Session.begin() as s:
        reserve(s, "timeout", "trading", 100_000, {})
        settle(s, "timeout", 0, {}, uncertain=True)
    with Session() as s:
        assert status(s)["blocked"]
        assert status(s)["spent_usd"] == "0.1"
    with pytest.raises(ValueError), Session.begin() as s:
        reserve(s, "retry", "planning", 1, {})


def test_overrun_and_dedup():
    with Session.begin() as s:
        reserve(s, "key", "planning", 100, {})
        settle(s, "key", 200, {})
    with Session() as s:
        assert status(s)["blocked"]
        assert s.get(Budget, 1).spent == 200
    with pytest.raises(ValueError), Session.begin() as s:
        reserve(s, "key", "planning", 1, {})
    assert micros(Decimal(".0000001")) == 1
