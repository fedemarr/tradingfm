from decimal import Decimal as D, ROUND_DOWN

from .db import records
from .finance import active, latest
from .schemas import Risk


def positions(session, workspace, trades=None):
    rows = trades if trades is not None else [r.payload for r in active(session, workspace, "trade")]
    result = {}
    for t in sorted(rows, key=lambda x: x["at"]):
        key = f"{t['mode']}|{t['symbol']}"
        p = result.setdefault(
            key, {"mode": t["mode"], "symbol": t["symbol"], "quantity": D(0), "cost": D(0), "realized": D(0), "stop": D(0), "target": D(0)}
        )
        q, price, fees = D(t["quantity"]), D(t["price"]), D(t["fees"])
        if t["side"] == "buy":
            p["quantity"] += q
            p["cost"] += q * price + fees
            p["stop"], p["target"] = D(t["stop"]), D(t["target"])
        else:
            if q > p["quantity"]:
                raise ValueError("Salida excede posición existente")
            basis = p["cost"] * q / p["quantity"]
            p["quantity"] -= q
            p["cost"] -= basis
            p["realized"] += q * price - fees - basis
    return list(result.values())


def prepare_trade(session, workspace, trade):
    data = trade.model_dump(mode="json")
    risk = Risk.model_validate(latest(session, workspace, "risk", Risk().model_dump(mode="json")))
    if trade.mode == "simulation":
        direction = D(1) if trade.side == "buy" else D(-1)
        data["price"] = str(trade.price * (1 + direction * risk.slippage_bps / 10000))
        data["fees"] = str(trade.quantity * D(data["price"]) * risk.fee_bps / 10000)
    price = D(data["price"])
    if trade.side == "buy":
        if not (0 < trade.stop < price < trade.target):
            raise ValueError("Requiere stop < precio < objetivo para long")
        if trade.mode == "simulation":
            current = sum(p["cost"] for p in positions(session, workspace) if p["mode"] == "simulation")
            if current + trade.quantity * price + D(data["fees"]) > risk.capital:
                raise ValueError("Capital simulado insuficiente")
    positions(session, workspace, [r.payload for r in active(session, workspace, "trade")] + [data])
    return data


def size_proposal(price, stop, risk, rules, exposure=D(0)):
    if not 0 < stop < price:
        raise ValueError("Stop inválido")
    fee = risk.fee_bps / 10000
    slip = risk.slippage_bps / 10000
    risk_unit = price - stop + (price + stop) * (fee + slip)
    qty = min(
        risk.capital * risk.risk_pct / 100 / risk_unit, max(D(0), risk.capital * risk.max_exposure_pct / 100 - exposure) / (price * (1 + fee + slip))
    )
    step = D(rules["stepSize"])
    qty = (qty / step).to_integral_value(rounding=ROUND_DOWN) * step
    if qty < D(rules["minQty"]) or qty * price < D(rules["minNotional"]):
        return D(0)
    return qty


def notify(session, workspace, key, message, **detail):
    from .db import add_record

    if not any(r.key == key for r in records(session, workspace, "notification")):
        add_record(session, workspace, "notification", {"message": message, "demo": workspace == "demo", **detail}, key)


def monitor(session, workspace, quotes):
    """Alerts only. Never auto-close manual positions, even when AI is paused."""
    for p in positions(session, workspace):
        if p["quantity"] <= 0:
            continue
        quote = quotes.get(p["symbol"])
        if not quote:
            notify(
                session,
                workspace,
                f"missing:{p['mode']}:{p['symbol']}",
                "Protección sin precio actual: revisar manualmente",
                **{k: p[k] for k in ("mode", "symbol")},
            )
            continue
        price = D(quote["price"])
        reason = "stop" if price <= p["stop"] else "objetivo" if price >= p["target"] > 0 else None
        if reason:
            # Distinct position revisions permit new alerts after a new execution.
            revision = len(active(session, workspace, "trade"))
            notify(
                session,
                workspace,
                f"protection:{p['mode']}:{p['symbol']}:{reason}:{revision}",
                f"{p['symbol']} cruzó {reason}. Registrar ejecución; no se envió ninguna orden.",
                symbol=p["symbol"],
                mode=p["mode"],
                observed=str(price),
                at=quote["at"],
            )
