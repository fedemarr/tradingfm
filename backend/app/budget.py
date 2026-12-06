"""USD in integer microdollars. Reservations never auto-expire after uncertain calls.

Atomic conditional UPDATE is portable to PostgreSQL and SQLite; concurrent requests
cannot oversubscribe. One global in-flight call. No automatic retry or refill.
"""

from decimal import Decimal, ROUND_CEILING

from sqlalchemy import select, update

from .db import Budget, Usage

TOTAL = 5_000_000
THRESHOLD = 4_500_000


def micros(value):
    return int((Decimal(value) * 1_000_000).to_integral_value(rounding=ROUND_CEILING))


def reserve(session, key, module, maximum, detail):
    if maximum <= 0 or maximum > THRESHOLD:
        raise ValueError("Reserva inválida")
    if session.get(Usage, key):
        raise ValueError("Consulta duplicada o ya intentada; revisar historial")
    change = session.execute(
        update(Budget)
        .where(Budget.id == 1, Budget.blocked == 0, Budget.reserved == 0, Budget.spent + Budget.reserved + maximum <= THRESHOLD)
        .values(reserved=Budget.reserved + maximum, version=Budget.version + 1)
    )
    if change.rowcount != 1:
        raise ValueError("Presupuesto bloqueado, insuficiente o solicitud en curso")
    session.add(Usage(id=key, module=module, reserved=maximum, detail=detail))
    session.flush()


def settle(session, key, cost, detail, uncertain=False):
    usage = session.get(Usage, key)
    if not usage or usage.status != "reserved":
        raise ValueError("Reserva inexistente o ya conciliada")
    if cost < 0:
        raise ValueError("Costo inválido")
    # Timeout: charge the full reserve, keep a permanent block pending invoice review.
    charged = usage.reserved if uncertain else cost
    usage.cost, usage.status = charged, "uncertain" if uncertain else "settled"
    usage.detail = {**usage.detail, **detail}
    session.execute(
        update(Budget)
        .where(Budget.id == 1)
        .values(
            spent=Budget.spent + charged,
            reserved=Budget.reserved - usage.reserved,
            blocked=1 if uncertain or cost > usage.reserved else Budget.blocked,
            version=Budget.version + 1,
        )
    )


def status(session):
    b = session.get(Budget, 1)
    usages = list(session.scalars(select(Usage).order_by(Usage.created_at.desc())))
    return {
        "total_usd": "5.00",
        "threshold_usd": "4.50",
        "spent_usd": str(Decimal(b.spent) / 1_000_000),
        "reserved_usd": str(Decimal(b.reserved) / 1_000_000),
        "remaining_usd": str(Decimal(max(0, TOTAL - b.spent - b.reserved)) / 1_000_000),
        "blocked": bool(b.blocked or b.spent + b.reserved >= THRESHOLD),
        "warning": b.spent + b.reserved >= 3_500_000,
        "modules": {m: str(Decimal(sum(u.cost for u in usages if u.module == m)) / 1_000_000) for m in ("trading", "planning")},
        "usage": [
            {
                "id": u.id,
                "module": u.module,
                "status": u.status,
                "cost_micro_usd": u.cost,
                "reserved_micro_usd": u.reserved,
                "detail": u.detail,
                "at": u.created_at,
            }
            for u in usages[:100]
        ],
        "limitation": "Estimación interna, contrastar con factura del proveedor. Sin renovación ni reintentos automáticos. Una llamada incierta bloquea nuevas solicitudes.",
    }
