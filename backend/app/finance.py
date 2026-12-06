"""Append-only ledger. Decimal strings in JSON avoid binary money storage.

Average acquisition cost per account/instrument, net realized P&L. No aggregate
percentage return: dated flows require a separate TWR/XIRR methodology.
"""

from collections import defaultdict
from datetime import datetime
from decimal import Decimal as D

from .db import month_key, records


def active(session, workspace, kind):
    void = {r.payload["record_id"] for r in records(session, workspace, "correction")}
    return [r for r in records(session, workspace, kind) if r.id not in void]


def latest(session, workspace, kind, default):
    rows = records(session, workspace, kind)
    return rows[-1].payload if rows else default


def instruments(session, workspace):
    return {r.id: r.payload for r in records(session, workspace, "instrument")}


def ledger(session, workspace, movements=None):
    catalog = instruments(session, workspace)
    rows = movements if movements is not None else [r.payload for r in active(session, workspace, "movement")]
    cash, totals, holdings = defaultdict(D), defaultdict(D), {}
    for m in sorted(rows, key=lambda x: x["at"]):
        t, c, account = m["type"], m["currency"], m["account"]
        amount, qty, price, fees, taxes = [D(m[k]) for k in ("amount", "quantity", "price", "fees", "taxes")]
        cash_key = f"{account}|{c}"
        if t in ("buy", "sell", "subscription", "redemption", "split", "amortization"):
            instrument = catalog.get(m["instrument"])
            if not instrument or instrument["currency"] != c:
                raise ValueError("Instrumento inexistente o moneda incompatible")
            key = f"{account}|{m['instrument']}"
            h = holdings.setdefault(
                key, {"instrument": m["instrument"], "account": account, "quantity": D(0), "cost": D(0), "realized": D(0), "income": D(0)}
            )
            factor = D("0.01") if instrument["quote_basis"] == "per_100_nominal" else D(1)
            if t in ("buy", "subscription", "sell", "redemption") and instrument["quote_basis"] == "manual_only":
                # User explicitly reports total settlement amount for unknown bond conventions.
                if amount <= 0:
                    raise ValueError("Convención manual: informar importe total de liquidación")
                gross = amount
            else:
                gross = qty * price * factor
            if t in ("buy", "subscription"):
                h["quantity"] += qty
                h["cost"] += gross + fees + taxes
                cash[cash_key] -= gross + fees + taxes
            elif t in ("sell", "redemption"):
                if qty > h["quantity"]:
                    raise ValueError("Venta/rescate excede tenencia; no se permiten cortos")
                basis = h["cost"] * qty / h["quantity"]
                h["quantity"] -= qty
                h["cost"] -= basis
                h["realized"] += gross - fees - taxes - basis
                cash[cash_key] += gross - fees - taxes
            elif t == "split":
                if h["quantity"] <= 0:
                    raise ValueError("Split sin tenencia")
                h["quantity"] *= qty  # quantity = multiplier, cost remains unchanged
            elif t == "amortization":
                if qty > h["quantity"]:
                    raise ValueError("Amortización excede nominales")
                basis = h["cost"] * qty / h["quantity"] if h["quantity"] else D(0)
                h["quantity"] -= qty
                h["cost"] -= basis
                h["realized"] += amount - basis - fees - taxes
                cash[cash_key] += amount - fees - taxes
        elif t == "transfer":
            if m["instrument"]:
                inst = catalog.get(m["instrument"])
                if not inst or inst["currency"] != c or qty <= 0:
                    raise ValueError("Transferencia de instrumento inválida")
                source = holdings.get(f"{account}|{m['instrument']}")
                if not source or source["quantity"] < qty:
                    raise ValueError("Transferencia excede tenencia")
                destination_key = f"{m['destination']}|{m['instrument']}"
                dest = holdings.setdefault(
                    destination_key,
                    {"instrument": m["instrument"], "account": m["destination"], "quantity": D(0), "cost": D(0), "realized": D(0), "income": D(0)},
                )
                basis = source["cost"] * qty / source["quantity"]
                source["cost"] -= basis
                source["quantity"] -= qty
                dest["quantity"] += qty
                dest["cost"] += basis
                cash[cash_key] -= fees + taxes
            else:
                cash[cash_key] -= amount + fees + taxes
                cash[f"{m['destination']}|{c}"] += amount
        else:
            sign = -1 if t in ("expense", "withdrawal", "fee", "tax") else 1
            cash[cash_key] += sign * amount - fees - taxes
            totals[f"{t}|{c}"] += amount
    return cash, totals, holdings


def portfolio(session, workspace, reference="USD"):
    cash, totals, holdings = ledger(session, workspace)
    catalog = instruments(session, workspace)
    prices = sorted([r.payload for r in records(session, workspace, "price")], key=lambda p: p["at"])
    fx = sorted([r.payload for r in records(session, workspace, "fx")], key=lambda p: p["at"])
    ratios = sorted([r.payload for r in records(session, workspace, "ratio")], key=lambda p: p["at"])
    result, consolidated, missing, exposures = [], D(0), [], defaultdict(D)
    for key, h in holdings.items():
        inst = catalog[h["instrument"]]
        ps = [
            p
            for p in prices
            if p["instrument"] == h["instrument"]
            and p["currency"] == inst["currency"]
            and (not p.get("manual_total") or p.get("account") == h["account"])
        ]
        p = ps[-1] if ps else None
        value = None
        if p:
            if p["manual_total"]:
                value = D(p["value"])
            elif inst["quote_basis"] != "manual_only":
                value = h["quantity"] * D(p["value"]) * (D(".01") if inst["quote_basis"] == "per_100_nominal" else D(1))
        converted, fx_used = None, None
        if value is not None:
            if inst["currency"] == reference:
                converted = value
            else:
                matches = [x for x in fx if x["base"] == inst["currency"] and x["quote"] == reference]
                if matches:
                    fx_used = matches[-1]
                    converted = value * D(fx_used["rate"])
        if h["quantity"] > 0:
            if converted is None:
                missing.append(key)
            else:
                consolidated += converted
                for dim in ("issuer", "sector", "country", "currency", "type"):
                    exposures[f"{dim}: {inst.get(dim) or 'desconocido'}"] += converted
        ratio_rows = [r for r in ratios if r["instrument"] == h["instrument"]]
        result.append(
            {
                **h,
                "key": key,
                "metadata": inst,
                "value": value,
                "unrealized": value - h["cost"] if value is not None else None,
                "price": p,
                "fx": fx_used,
                "converted": converted,
                "ratio_history": ratio_rows,
            }
        )
    return {
        "holdings": result,
        "cash": dict(cash),
        "flows": dict(totals),
        "reference": reference,
        "known_value": consolidated,
        "incomplete": bool(missing),
        "missing": missing,
        "exposures": dict(exposures),
        "methodology": "Costo promedio por cuenta e instrumento; realizado neto de comisiones/impuestos informados. Sin porcentaje global. Valuación excluye efectivo. Precios manuales pueden estar atrasados. No se equiparan monedas ni referencias cambiarias. Exposiciones de ETFs pueden solaparse.",
    }


def scenario(s):
    available = s.income - s.expenses - s.commitments - s.reserve
    if s.contribution > max(D(0), available):
        raise ValueError("Aporte excede el disponible luego de compromisos y reserva")
    if s.allocations and (any(v < 0 for v in s.allocations.values()) or sum(s.allocations.values()) != 100):
        raise ValueError("Distribución debe sumar 100%, sin porcentajes negativos")
    monthly_rate = (D(1) + s.annual_return) ** (D(1) / D(12)) - D(1)
    value = D(0)
    points = []
    for month in range(1, s.months + 1):
        value = value * (D(1) + monthly_rate) + s.contribution
        points.append({"month": month, "contributions": s.contribution * month, "value": value.quantize(D(".01"))})
    return {
        "available": available,
        "unallocated": available - s.contribution,
        "points": points,
        "contributions": s.contribution * s.months,
        "hypothetical_return": value - s.contribution * s.months,
        "allocations": {k: s.contribution * v / 100 for k, v in s.allocations.items()},
        "warning": "Escenario educativo, aportes al fin de mes, tasa hipotética compuesta, sin pronóstico. Puede haber pérdidas; no incluye impuestos, inflación ni costos futuros.",
    }


def month_totals(session, workspace):
    month = month_key()
    result = defaultdict(D)
    for r in active(session, workspace, "movement"):
        m = r.payload
        if month_key(datetime.fromisoformat(m["at"])) == month and m["type"] in ("income", "expense", "contribution"):
            result[f"{m['type']}|{m['currency']}"] += D(m["amount"])
    return dict(result)
