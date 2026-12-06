from datetime import timedelta

from .db import add_record, now, records
from .market import SYMBOLS, demo_summary
from .schemas import Instrument, Movement, Trade


def seed(session):
    if records(session, "demo", "seed"):
        return
    at = (now() - timedelta(days=1)).isoformat()
    inst = Instrument(
        name="Certificado de ejemplo · Apple",
        ticker="AAPL",
        market="BYMA",
        currency="ARS",
        type="cedear",
        issuer="Apple",
        sector="Tecnología",
        country="Estados Unidos",
        underlying="AAPL NASDAQ",
    )
    r = add_record(session, "demo", "instrument", inst.model_dump(mode="json"))
    add_record(
        session,
        "demo",
        "ratio",
        {"instrument": r.id, "certificates_per_underlying": "20", "source": "DEMO · ratio ficticio, no usar como dato vigente", "at": at},
    )
    examples = [
        dict(type="income", account="Banco", amount="1800000"),
        dict(type="expense", account="Banco", amount="950000"),
        dict(type="transfer", account="Banco", destination="Broker demo", amount="400000"),
        dict(type="contribution", account="Broker demo", amount="100000"),
        dict(type="buy", account="Broker demo", instrument=r.id, quantity="10", price="18000", fees="900"),
    ]
    for data in examples:
        m = Movement(at=at, currency="ARS", **data)
        add_record(session, "demo", "movement", m.model_dump(mode="json"))
    add_record(
        session,
        "demo",
        "price",
        {"instrument": r.id, "value": "19000", "currency": "ARS", "source": "DEMO · precio sintético", "at": at, "manual_total": False},
    )
    add_record(
        session,
        "demo",
        "fx",
        {"base": "ARS", "quote": "USD", "rate": "0.0008", "source": "DEMO · cambio ficticio", "method": "Escenario educativo", "at": at},
    )
    add_record(
        session,
        "demo",
        "goal",
        {"name": "Fondo de emergencia", "currency": "ARS", "target": "6000000", "monthly": "200000", "horizon_months": 24, "priority": "alta"},
    )
    add_record(
        session,
        "demo",
        "trade",
        Trade(
            at=at,
            mode="simulation",
            symbol="ETHUSDT",
            side="buy",
            quantity=".1",
            price="2700",
            fees=".27",
            stop="2500",
            target="3000",
            note="DEMO · posición ficticia",
        ).model_dump(mode="json"),
    )
    for symbol in SYMBOLS:
        add_record(session, "demo", "market", demo_summary(symbol), symbol)
    add_record(session, "demo", "seed", {"version": 1}, "v1")
