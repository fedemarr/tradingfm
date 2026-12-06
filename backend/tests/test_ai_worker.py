from datetime import timedelta
from types import SimpleNamespace

import pytest

from app import ai, worker
from app.budget import status
from app.config import settings
from app.db import Budget, Lease, Session, add_record, now, records
from app.market import demo_summary
from app.schemas import AIRequest, PlanReview, Signal, SignalBatch


def configure(monkeypatch):
    for key, value in {
        "ai_enabled": True,
        "openai_api_key": "fake-test-only",
        "openai_model": "fake-test-model",
        "ai_input_per_million": 1,
        "ai_output_per_million": 2,
        "ai_rate_source": "https://openai.com/api/pricing/",
        "ai_rate_date": now().date().isoformat(),
    }.items():
        monkeypatch.setattr(settings, key, value)


class Usage:
    input_tokens = 100
    output_tokens = 100

    def model_dump(self, **kwargs):
        return {
            "input_tokens": 100,
            "output_tokens": 100,
            "input_tokens_details": {"cached_tokens": 10},
            "output_tokens_details": {"reasoning_tokens": 20},
        }


def fake_client(monkeypatch, parsed, calls):
    class Client:
        def __init__(self, **kwargs):
            assert kwargs["max_retries"] == 0
            self.responses = self

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def parse(self, **kwargs):
            calls.append(kwargs)
            with Session() as s:
                assert s.get(Budget, 1).reserved > 0  # reservation committed BEFORE SDK invocation
            return SimpleNamespace(output_parsed=parsed, usage=Usage(), id="fake-response")

    monkeypatch.setattr(ai, "OpenAI", Client)


def test_adapter_reserves_first_and_deduplicates(monkeypatch):
    configure(monkeypatch)
    calls = []
    fake_client(
        monkeypatch,
        PlanReview(explanation="Escenario educativo", alternatives=["Liquidez"], limitations=["Sin datos actuales de instrumentos"]),
        calls,
    )
    context = {"month": now().strftime("%Y-%m"), "scenario": {"contribution": "100"}}
    ai.run("personal", AIRequest(module="planning"), context)
    with Session() as s:
        assert status(s)["spent_usd"] == "0.0003"
        assert len(records(s, "personal", "review")) == 1
        assert status(s)["usage"][0]["detail"]["usage"]["output_tokens_details"]["reasoning_tokens"] == 20
    with pytest.raises(ValueError):
        ai.run("personal", AIRequest(module="planning"), context)
    assert len(calls) == 1


def test_bad_signal_charged_but_rejected(monkeypatch):
    configure(monkeypatch)
    m = demo_summary("BTCUSDT")
    signal = Signal(
        symbol="BTCUSDT",
        action="EXIT",
        as_of=m["as_of"],
        valid_until=now() + timedelta(minutes=1),
        timeframe="15m",
        entry_low=None,
        entry_high=None,
        stop_loss=None,
        take_profit=None,
        rationale="Salir",
        invalidation="Cambio",
        risk_flags=[],
    )
    signal.valid_until = signal.as_of + timedelta(minutes=15)
    calls = []
    fake_client(monkeypatch, SignalBatch(signals=[signal]), calls)
    with pytest.raises(ValueError):
        ai.run("personal", AIRequest(module="trading"), {"markets": [m]})
    with Session() as s:
        assert records(s, "personal", "signal") == []
        assert status(s)["spent_usd"] == "0.0003"
        assert records(s, "personal", "audit")[0].payload["action"] == "ai_rejected"


def test_blocked_budget_never_reaches_sdk(monkeypatch):
    configure(monkeypatch)
    calls = []
    fake_client(monkeypatch, None, calls)
    with Session.begin() as s:
        s.get(Budget, 1).spent = 4_500_000
    with pytest.raises(ValueError):
        ai.run("personal", AIRequest(module="planning"), {"month": "test"})
    assert calls == []


def test_worker_without_ai_and_singleton_lease(monkeypatch):
    monkeypatch.setattr(settings, "ai_enabled", False)
    monkeypatch.setattr(settings, "public_market_enabled", False)
    with Session.begin() as s:
        add_record(
            s,
            "personal",
            "trade",
            {
                "mode": "manual",
                "symbol": "BTCUSDT",
                "side": "buy",
                "quantity": "1",
                "price": "100",
                "fees": "0",
                "stop": "90",
                "target": "120",
                "at": now().isoformat(),
            },
        )
    assert worker.tick()
    assert not worker.tick()
    with Session() as s:
        assert s.get(Lease, "worker").expires > 0
        assert "sin precio" in records(s, "personal", "notification")[0].payload["message"]
        assert status(s)["spent_usd"] == "0"


def test_worker_marks_failed_market_unusable(monkeypatch):
    monkeypatch.setattr(settings, "public_market_enabled", True)

    def fail():
        raise TimeoutError()

    monkeypatch.setattr(worker, "live_quotes", fail)
    with Session.begin() as s:
        add_record(s, "personal", "market", demo_summary("BTCUSDT"), "BTCUSDT")
    worker.tick()
    with Session() as s:
        assert records(s, "personal", "market")[0].payload["fetched_at"].startswith("2000")
        assert records(s, "personal", "audit")[0].payload["action"] == "worker_failure"


def test_external_notifications_require_explicit_authorization(monkeypatch):
    from app.notifications import TelegramAdapter, deliver_pending

    monkeypatch.setattr(settings, "telegram_enabled", True)
    monkeypatch.setattr(settings, "telegram_external_authorized", False)

    def no_network(*args, **kwargs):
        raise AssertionError("No debería llegar a la red")

    monkeypatch.setattr("app.notifications.httpx.Client", no_network)
    with pytest.raises(ValueError):
        TelegramAdapter().send("Prueba no enviada")
    deliver_pending("personal")


def test_adapter_timeout_no_automatic_retry(monkeypatch):
    configure(monkeypatch)
    count = []

    class Client:
        def __init__(self, **kwargs):
            self.responses = self

        def __enter__(self):
            return self

        def __exit__(self, *args):
            pass

        def parse(self, **kwargs):
            count.append(1)
            raise TimeoutError()

    monkeypatch.setattr(ai, "OpenAI", Client)
    request = AIRequest(module="planning")
    for _ in range(2):
        with pytest.raises(ValueError):
            ai.run("personal", request, {"month": "timeout-test"})
    assert len(count) == 1
    with Session() as s:
        assert status(s)["blocked"] and status(s)["usage"][0]["status"] == "uncertain"


def test_candle_failure_cannot_erase_protective_alert(monkeypatch):
    monkeypatch.setattr(settings, "public_market_enabled", True)
    monkeypatch.setattr(worker, "live_quotes", lambda: {"BTCUSDT": {"price": "80", "at": now().isoformat()}})

    def fail(symbol):
        raise TimeoutError()

    monkeypatch.setattr(worker, "fetch_summary", fail)
    with Session.begin() as s:
        add_record(
            s,
            "personal",
            "trade",
            {
                "mode": "manual",
                "symbol": "BTCUSDT",
                "side": "buy",
                "quantity": "1",
                "price": "100",
                "fees": "0",
                "stop": "90",
                "target": "120",
                "at": now().isoformat(),
            },
        )
    worker.tick()
    with Session() as s:
        assert any("cruzó stop" in r.payload["message"] for r in records(s, "personal", "notification"))
        assert records(s, "personal", "audit")[0].payload["action"] == "worker_failure"
