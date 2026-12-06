import time
from datetime import datetime, timedelta

from sqlalchemy import select, update

from .config import settings
from .db import Lease, Record, Session, add_record, audit, month_key, now
from .market import SYMBOLS, demo_summary, fetch_summary, live_quotes
from .trading import monitor, notify, positions


def tick():
    duration = max(300, settings.protection_seconds * 3)
    with Session.begin() as s:
        acquired = s.execute(
            update(Lease).where(Lease.id == "worker", Lease.expires < int(time.time())).values(expires=int(time.time()) + duration)
        ).rowcount
        if not acquired:
            return False
    try:
        for ws in ("demo", "personal"):
            try:
                if ws == "personal" and not settings.public_market_enabled:
                    summaries, quotes = [], {}
                elif ws == "demo":
                    summaries = [demo_summary(symbol) for symbol in SYMBOLS]
                    quotes = {x["symbol"]: {"price": x["indicators"]["price"], "at": x["fetched_at"]} for x in summaries}
                else:
                    # Faster independent ticker checks, regardless of AI/candidate pause.
                    quotes = live_quotes()
                    # Persist protective alerts BEFORE slower candle analysis. A failure
                    # in klines/context must never roll back a stop already observed.
                    with Session.begin() as s:
                        monitor(s, ws, quotes)
                    summaries = []
                    with Session() as s:
                        previous = list(s.scalars(select(Record).where(Record.workspace == ws, Record.kind == "market")))
                    candle = int(time.time()) // 900 * 900
                    if len(previous) != 2 or any(datetime.fromisoformat(r.payload["as_of"]).timestamp() < candle for r in previous):
                        summaries = [fetch_summary(symbol) for symbol in SYMBOLS]
                with Session.begin() as s:
                    monitor(s, ws, quotes)
                    for summary in summaries:
                        row = s.scalar(select(Record).where(Record.workspace == ws, Record.kind == "market", Record.key == summary["symbol"]))
                        if row:
                            row.payload = summary
                        else:
                            add_record(s, ws, "market", summary, summary["symbol"])
                        if summary["candidate"]:
                            notify(
                                s,
                                ws,
                                f"candidate:{summary['symbol']}:{summary['as_of']}",
                                f"{summary['symbol']}: candidato determinista, pendiente revisión. No es señal de IA.",
                                symbol=summary["symbol"],
                                valid_until=(datetime.fromisoformat(summary["as_of"]) + timedelta(minutes=15)).isoformat(),
                            )
                        for p in positions(s, ws):
                            if (
                                p["symbol"] == summary["symbol"]
                                and p["quantity"] > 0
                                and summary["indicators"]["ema20"] < summary["indicators"]["ema50"]
                            ):
                                notify(
                                    s,
                                    ws,
                                    f"invalidation:{p['mode']}:{p['symbol']}:{summary['as_of']}",
                                    f"{p['symbol']}: tendencia invalidada (EMA20 < EMA50). Revisar posición; sin ejecución automática.",
                                    mode=p["mode"],
                                )
                    from .db import records

                    for signal in records(s, ws, "signal"):
                        if datetime.fromisoformat(signal.payload["valid_until"]) <= now():
                            notify(s, ws, f"expired:{signal.id}", f"Señal {signal.payload['symbol']} vencida; no utilizar")
                    if settings.monthly_reminder:
                        notify(
                            s,
                            ws,
                            f"monthly:{month_key()}",
                            "Recordatorio mensual: revisar aportes y objetivos. Revisión de IA solo bajo solicitud.",
                        )
                    from .budget import status

                    if status(s)["warning"]:
                        notify(s, ws, "budget-warning", "Presupuesto IA cercano al umbral; registros y alertas continúan sin IA.")
            except Exception as exc:
                with Session.begin() as s:
                    # Failure must never let old prices remain actionable.
                    for row in s.scalars(select(Record).where(Record.workspace == ws, Record.kind == "market")):
                        row.payload = {**row.payload, "fetched_at": "2000-01-01T00:00:00+00:00"}
                    notify(
                        s,
                        ws,
                        f"market-failure:{now().strftime('%Y-%m-%dT%H')}",
                        "Falla/atraso de datos: nuevas señales bloqueadas; verificar posiciones manualmente.",
                        error_type=type(exc).__name__,
                    )
                    audit(s, ws, "worker_failure", {"error_type": type(exc).__name__})
        if settings.telegram_enabled and settings.telegram_external_authorized:
            from .notifications import deliver_pending

            # Cap each cycle; no demo messages sent externally automatically.
            deliver_pending("personal")
    finally:
        with Session.begin() as s:
            # Heartbeat remains valid until next cycle. A second worker cannot acquire.
            s.execute(update(Lease).where(Lease.id == "worker").values(expires=int(time.time()) + max(5, settings.protection_seconds - 1)))
    return True


if __name__ == "__main__":
    while True:
        try:
            tick()
        except Exception as exc:
            print(f"worker: {type(exc).__name__}", flush=True)
        time.sleep(max(5, settings.protection_seconds))
