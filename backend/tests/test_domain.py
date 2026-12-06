from datetime import timedelta
from decimal import Decimal as D

import pytest

from app.db import Session, add_record, now, records
from app.finance import ledger, portfolio, scenario
from app.market import candles_valid, demo_rows, demo_summary, indicators, validate_signal
from app.schemas import Instrument, Movement, Scenario, Signal, Trade
from app.trading import monitor, positions, prepare_trade, size_proposal
from app.schemas import Risk


def movement(**kwargs):
    return Movement(at=now(), currency="ARS", account="Broker", **kwargs).model_dump(mode="json")


def test_closed_stale_duplicate_and_indicators():
    rows = demo_rows("BTCUSDT")
    candles_valid(rows, 15)
    assert 0 <= indicators(rows)["rsi14"] <= 100
    assert indicators(rows)["atr14"] > 0
    for broken in (rows[:-4], rows[:-1] + [rows[-2]], rows[:-2] + [rows[-1]]):
        with pytest.raises(ValueError):
            candles_valid(broken, 15)
    with pytest.raises(ValueError):
        candles_valid(rows, 15, now() - timedelta(hours=1))
    # Closed form flat prices: EMA=100, RSI=50, ATR=2, RVOL=1.
    flat = [[r[0], "100", "101", "99", "100", "10", r[6]] for r in rows]
    i = indicators(flat)
    assert i["ema20"] == 100 and i["ema50"] == 100 and i["rsi14"] == 50 and i["atr14"] == 2 and i["relative_volume"] == 1


def test_signal_validation():
    summary = demo_summary("BTCUSDT")
    asof = summary["as_of"]
    s = Signal(
        symbol="BTCUSDT",
        action="WAIT",
        as_of=asof,
        valid_until=now() + timedelta(minutes=1),
        timeframe="15m",
        entry_low=None,
        entry_high=None,
        stop_loss=None,
        take_profit=None,
        rationale="Esperar",
        invalidation="Próxima vela",
        risk_flags=[],
    )
    # Near end of candle use exact valid boundary.
    s.valid_until = s.as_of + timedelta(minutes=15)
    validate_signal(s, summary, False)
    s.action = "EXIT"
    with pytest.raises(ValueError):
        validate_signal(s, summary, False)
    s.action = "WAIT"
    s.valid_until = now() - timedelta(seconds=1)
    with pytest.raises(ValueError):
        validate_signal(s, summary, False)
    s.action = "ENTER_LONG"
    s.valid_until = s.as_of + timedelta(minutes=15)
    with pytest.raises(ValueError):
        validate_signal(s, summary, False)


def test_partial_manual_and_simulation_protections_without_ai():
    with Session.begin() as s:
        buy = Trade(at=now(), mode="manual", symbol="BTCUSDT", side="buy", quantity="2", price="100", fees="2", stop="90", target="120")
        add_record(s, "personal", "trade", prepare_trade(s, "personal", buy))
        sell = buy.model_copy(update={"side": "sell", "quantity": D(".5"), "price": D("110"), "fees": D("1")})
        add_record(s, "personal", "trade", prepare_trade(s, "personal", sell))
        p = positions(s, "personal")[0]
        assert p["quantity"] == D("1.5") and p["realized"] == D("3.5")
        for _ in range(2):
            monitor(s, "personal", {"BTCUSDT": {"price": "80", "at": now().isoformat()}})
        assert len(records(s, "personal", "notification")) == 1
        assert positions(s, "personal")[0]["quantity"] == D("1.5")
        sim = buy.model_copy(update={"mode": "simulation", "quantity": D(".1")})
        result = prepare_trade(s, "personal", sim)
        assert D(result["price"]) > 100 and D(result["fees"]) > 0
        assert positions(s, "demo") == []
        with pytest.raises(ValueError):
            prepare_trade(s, "personal", sell.model_copy(update={"quantity": D("10")}))


def test_ledger_transfers_dividends_splits_ratios_bonds_fx():
    with Session.begin() as s:
        cedear = add_record(
            s, "personal", "instrument", Instrument(name="Demo", ticker="ABC", market="BYMA", currency="ARS", type="cedear").model_dump(mode="json")
        )
        bond = add_record(
            s,
            "personal",
            "instrument",
            Instrument(name="Bono", ticker="ABC", market="BYMA", currency="USD", type="bond", quote_basis="per_100_nominal").model_dump(mode="json"),
        )
        events = [
            movement(type="contribution", amount="10000"),
            movement(type="buy", instrument=cedear.id, quantity="10", price="100", fees="10"),
            movement(type="split", instrument=cedear.id, quantity="2"),
            movement(type="sell", instrument=cedear.id, quantity="5", price="60", fees="5"),
            movement(type="dividend", amount="30"),
            movement(type="transfer", destination="Banco", amount="100"),
            movement(type="withdrawal", amount="50"),
            movement(type="fee", amount="10"),
        ]
        for e in events:
            add_record(s, "personal", "movement", e)
        cash, totals, h = ledger(s, "personal")
        assert h[f"Broker|{cedear.id}"]["quantity"] == 15
        assert h[f"Broker|{cedear.id}"]["realized"] == D("42.5")
        assert totals["contribution|ARS"] == 10000 and "income|ARS" not in totals
        assert cash["Banco|ARS"] == 100
        add_record(
            s,
            "personal",
            "movement",
            Movement(at=now(), currency="USD", account="Broker", type="buy", instrument=bond.id, quantity="100", price="80").model_dump(mode="json"),
        )
        p = portfolio(s, "personal")
        assert p["incomplete"] and p["known_value"] == 0
        for ratio in ("10", "20"):
            add_record(
                s, "personal", "ratio", {"instrument": cedear.id, "at": now().isoformat(), "source": "manual", "certificates_per_underlying": ratio}
            )
        add_record(
            s,
            "personal",
            "price",
            {"instrument": cedear.id, "at": now().isoformat(), "source": "manual", "currency": "ARS", "value": "60", "manual_total": False},
        )
        add_record(
            s,
            "personal",
            "price",
            {"instrument": bond.id, "at": now().isoformat(), "source": "manual", "currency": "USD", "value": "90", "manual_total": False},
        )
        add_record(s, "personal", "fx", {"base": "ARS", "quote": "USD", "rate": ".001", "source": "manual", "method": "MEP", "at": now().isoformat()})
        p = portfolio(s, "personal")
        assert not p["incomplete"] and p["known_value"] == D("90.9")
        ch = next(x for x in p["holdings"] if x["instrument"] == cedear.id)
        assert len(ch["ratio_history"]) == 2 and ch["quantity"] == 15
        bh = next(x for x in p["holdings"] if x["instrument"] == bond.id)
        assert bh["cost"] == 80 and bh["value"] == 90


def test_scenario_losses_and_no_implicit_allocation():
    s = Scenario(currency="ARS", income="1000", expenses="500", commitments="100", reserve="100", contribution="200", months=12, annual_return="-.2")
    result = scenario(s)
    assert result["available"] == 300 and result["contributions"] == 2400 and result["hypothetical_return"] < 0 and result["allocations"] == {}
    with pytest.raises(ValueError):
        scenario(s.model_copy(update={"contribution": D("400")}))
    assert size_proposal(D("100"), D("90"), Risk(), {"stepSize": ".01", "minQty": ".01", "minNotional": "5"}) > 0


def test_asset_transfer_keeps_cost_and_no_duplicated_manual_valuation():
    with Session.begin() as s:
        inst = add_record(
            s,
            "personal",
            "instrument",
            Instrument(name="ON manual", ticker="ONX", market="BYMA", currency="USD", type="on", quote_basis="manual_only").model_dump(mode="json"),
        )
        for params in [dict(type="buy", quantity="100", price="1", amount="80"), dict(type="transfer", quantity="40", destination="Otro broker")]:
            m = Movement(at=now(), currency="USD", account="Broker", instrument=inst.id, **params)
            add_record(s, "personal", "movement", m.model_dump(mode="json"))
        _, _, holdings = ledger(s, "personal")
        assert holdings[f"Broker|{inst.id}"]["cost"] == 48
        assert holdings[f"Otro broker|{inst.id}"]["cost"] == 32
        add_record(
            s,
            "personal",
            "price",
            {
                "instrument": inst.id,
                "value": "60",
                "currency": "USD",
                "source": "Manual",
                "at": now().isoformat(),
                "manual_total": True,
                "account": "Broker",
            },
        )
        p = portfolio(s, "personal")
        assert p["known_value"] == 60 and p["incomplete"]


def test_backtest_no_future_data():
    from app.backtest import run

    rows = demo_rows("BTCUSDT", count=420)
    first = run(rows, 200, 350)
    changed = [r[:] for r in rows]
    for row in changed[350:]:
        row[4] = "999999"
    assert run(changed, 200, 350) == first


def test_month_boundaries_use_buenos_aires():
    from datetime import datetime, timezone
    from app.db import month_key

    assert month_key(datetime(2026, 12, 1, 1, tzinfo=timezone.utc)) == "2026-11"
    assert month_key(datetime(2026, 12, 1, 3, tzinfo=timezone.utc)) == "2026-12"
