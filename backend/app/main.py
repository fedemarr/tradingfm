import csv
import hashlib
import io
import json
import os
import secrets
import time
from collections import defaultdict, deque
from contextlib import asynccontextmanager
from datetime import datetime, timedelta
from decimal import Decimal as D
from typing import Annotated, Literal

from fastapi import Depends, FastAPI, HTTPException, Query, Request
from fastapi.security import HTTPBasic
from fastapi.encoders import jsonable_encoder
from fastapi.responses import JSONResponse, Response
from pydantic import ValidationError
from sqlalchemy import select, update
from sqlalchemy.exc import IntegrityError

from . import ai, budget
from .config import settings
from .db import Budget, Lease, Record, Session, add_record, audit, month_key, now, records
from .finance import active, instruments, latest, ledger, month_totals, portfolio, scenario
from .market import SYMBOLS, demo_summary, fetch_summary
from .schemas import AIRequest, CSVInput, Correction, FX, Goal, Instrument, Movement, Price, Profile, Ratio, Risk, Scenario, Trade
from .seed import seed
from .trading import monitor, positions, prepare_trade, size_proposal


@asynccontextmanager
async def lifespan(app):
    if settings.hosted_mode and (
        not settings.database_url.startswith(("postgresql", "postgres:"))
        or len(settings.api_token) < 32
        or len(settings.pulse_auth_password) < 20
        or not settings.pulse_auth_username
    ):
        raise RuntimeError("Hosting requiere PostgreSQL persistente, API_TOKEN estable y autenticación configurada")
    with Session.begin() as s:
        if not s.get(Budget, 1):
            raise RuntimeError("Ejecutar alembic upgrade head antes de iniciar")
        s.execute(update(Budget).where(Budget.id == 1).values(version=Budget.version + 1))
        seed(s)
    yield


app = FastAPI(title="Pulse · API local", version="1.0.0", lifespan=lifespan)
TOKEN = settings.api_token or secrets.token_urlsafe(32)
limits = defaultdict(deque)
basic_auth = HTTPBasic(auto_error=False)


@app.middleware("http")
async def local_security(request: Request, call_next):
    host = request.headers.get("host", "").split(":")[0]
    if settings.hosted_mode:
        try:
            credentials = await basic_auth(request)
        except HTTPException:
            credentials = None
        if (
            not credentials
            or not settings.pulse_auth_username
            or len(settings.pulse_auth_password) < 20
            or not (
                secrets.compare_digest(credentials.username.encode(), settings.pulse_auth_username.encode())
                and secrets.compare_digest(credentials.password.encode(), settings.pulse_auth_password.encode())
            )
        ):
            return JSONResponse(
                {"error": "Autenticación requerida"}, status_code=401, headers={"WWW-Authenticate": 'Basic realm="Pulse", charset="UTF-8"'}
            )
        allowed = {x.strip() for x in settings.pulse_allowed_hosts.split(",") if x.strip()}
        allowed.update(x for x in (os.getenv("VERCEL_URL"), os.getenv("VERCEL_PROJECT_PRODUCTION_URL")) if x)
    else:
        allowed = {"localhost", "127.0.0.1", "testserver", "backend"}
    if host not in allowed:
        return JSONResponse(
            {
                "success": False,
                "error": {"code": "LOCAL_ONLY", "message": "Solo uso local. Requiere autenticación y HTTPS antes de exponer por red."},
            },
            status_code=403,
        )
    if int(request.headers.get("content-length", "0")) > 150000:
        return JSONResponse({"error": "Solicitud demasiado grande"}, status_code=413)
    if request.method != "GET":
        origin = request.headers.get("origin")
        allowed_origins = {f"https://{h}" for h in allowed} if settings.hosted_mode else {"http://localhost:3000", "http://127.0.0.1:3000"}
        if origin and origin not in allowed_origins:
            return JSONResponse({"error": "Origen no permitido"}, status_code=403)
        if not secrets.compare_digest(request.headers.get("x-pulse-token", ""), TOKEN):
            return JSONResponse({"error": "Token local requerido; recargar aplicación"}, status_code=403)
        bucket = limits["local"]
        cutoff = time.monotonic() - 60
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= 100:
            return JSONResponse({"error": "Límite de solicitudes; esperar un minuto"}, status_code=429)
        bucket.append(time.monotonic())
    response = await call_next(request)
    response.headers.update(
        {"X-Content-Type-Options": "nosniff", "X-Frame-Options": "DENY", "Referrer-Policy": "no-referrer", "Cache-Control": "no-store"}
    )
    return response


@app.exception_handler(ValueError)
async def value_error(request, exc):
    return JSONResponse({"success": False, "error": {"code": "VALIDATION", "message": str(exc)}}, status_code=422)


@app.exception_handler(IntegrityError)
async def duplicate_error(request, exc):
    return JSONResponse({"success": False, "error": {"code": "CONFLICT", "message": "Registro duplicado o conflicto concurrente"}}, status_code=409)


def workspace(workspace: Literal["demo", "personal"] = "demo"):
    return workspace


WS = Annotated[str, Depends(workspace)]


def ok(data):
    # Explicit Decimal string encoding; FastAPI defaults can coerce Decimal to floats.
    return JSONResponse({"success": True, "data": json.loads(json.dumps(data, default=str))})


def serialize(r):
    return {"id": r.id, "created_at": r.created_at, **r.payload}


def lock_ledger(session):
    # Serializes replay+append transactions; prevents concurrent overselling/correction races.
    session.execute(update(Budget).where(Budget.id == 1).values(version=Budget.version + 1))


@app.get("/api/session")
def session_info():
    return ok({"token": TOKEN})


@app.get("/api/health")
def health():
    with Session() as s:
        lease = s.get(Lease, "worker")
        return ok(
            {
                "api": "ok",
                "database": s.get(Budget, 1) is not None,
                "worker": "activo" if lease and lease.expires > time.time() else "sin heartbeat reciente",
                "protection_seconds": settings.protection_seconds,
            }
        )


@app.get("/api/state")
def state(ws: WS, reference: Literal["ARS", "USD", "USDT"] = "USD"):
    with Session() as s:
        market = [serialize(r) for r in records(s, ws, "market")]
        current = now()
        for m in market:
            m["stale"] = current - datetime.fromisoformat(m["fetched_at"]) > timedelta(minutes=16)
        signals = [serialize(r) for r in records(s, ws, "signal")][-100:]
        for signal in signals:
            signal["expired"] = datetime.fromisoformat(signal["valid_until"]) <= current
        ps = positions(s, ws)
        for p in ps:
            m = next((x for x in market if x["symbol"] == p["symbol"] and not x["stale"]), None)
            p["unrealized"] = p["quantity"] * D(m["indicators"]["price"]) - p["cost"] if m else None
        kinds = ("instrument", "goal", "price", "ratio", "fx", "notification", "review", "audit")
        return ok(
            {
                "workspace": ws,
                "portfolio": portfolio(s, ws, reference),
                "monthly": month_totals(s, ws),
                "positions": ps,
                "markets": market,
                "signals": signals,
                "movements": [serialize(r) for r in active(s, ws, "movement")][-200:],
                "trades": [serialize(r) for r in active(s, ws, "trade")][-200:],
                "risk": latest(s, ws, "risk", Risk().model_dump(mode="json")),
                "profile": latest(s, ws, "profile", Profile().model_dump()),
                "scenario": latest(s, ws, "scenario", None),
                "budget": budget.status(s),
                **{k: [serialize(r) for r in records(s, ws, k)][-100:] for k in kinds},
                "integrations": {
                    "public_market_enabled": settings.public_market_enabled,
                    "ai_enabled": settings.ai_enabled,
                    "ai_model": settings.openai_model or "Sin configurar",
                    "rate_date": settings.ai_rate_date or "Sin verificar",
                    "telegram": "Habilitado y autorizado"
                    if settings.telegram_enabled and settings.telegram_external_authorized
                    else "Adaptador preparado, desactivado",
                    "broker": "Carga manual / CSV; sin conexión",
                    "reminder": settings.monthly_reminder,
                },
            }
        )


@app.get("/api/records/{kind}")
def get_records(
    kind: Literal["movement", "trade", "audit", "notification", "signal"], ws: WS, offset: int = Query(0, ge=0), limit: int = Query(100, ge=1, le=500)
):
    with Session() as s:
        rows = records(s, ws, kind)
        return ok({"items": [serialize(r) for r in rows[offset : offset + limit]], "total": len(rows), "offset": offset})


@app.post("/api/instruments")
def create_instrument(data: Instrument, ws: WS):
    with Session.begin() as s:
        lock_ledger(s)
        key = f"{data.market}:{data.type}:{data.ticker}:{data.currency}"
        r = add_record(s, ws, "instrument", data.model_dump(mode="json"), key)
        audit(s, ws, "instrument_created", {"id": r.id})
        return ok(serialize(r))


@app.post("/api/movements")
def create_movement(data: Movement, ws: WS):
    with Session.begin() as s:
        lock_ledger(s)
        payload = data.model_dump(mode="json")
        ledger(s, ws, [r.payload for r in active(s, ws, "movement")] + [payload])
        r = add_record(s, ws, "movement", payload)
        audit(s, ws, "movement_created", {"id": r.id})
        return ok(serialize(r))


@app.post("/api/trades")
def create_trade(data: Trade, ws: WS):
    with Session.begin() as s:
        lock_ledger(s)
        payload = prepare_trade(s, ws, data)
        r = add_record(s, ws, "trade", payload)
        audit(s, ws, "trade_execution_recorded", {"id": r.id, "mode": data.mode})
        return ok(serialize(r))


@app.post("/api/correct/{record_id}")
def correct(record_id: str, data: Correction, ws: WS):
    with Session.begin() as s:
        lock_ledger(s)
        r = s.get(Record, record_id)
        if not r or r.workspace != ws or r.kind not in ("movement", "trade") or r not in active(s, ws, r.kind):
            raise ValueError("Registro no corregible")
        payloads = [x.payload for x in active(s, ws, r.kind) if x.id != r.id]
        if r.kind == "movement":
            ledger(s, ws, payloads)
        else:
            positions(s, ws, payloads)
        add_record(s, ws, "correction", {"record_id": r.id, "reason": data.reason})
        audit(s, ws, "record_voided", {"id": r.id, "reason": data.reason, "original": r.payload})
        return ok({"voided": r.id})


def append(kind, data, ws):
    with Session.begin() as s:
        lock_ledger(s)
        p = data.model_dump(mode="json")
        if kind in ("price", "ratio"):
            inst = instruments(s, ws).get(p["instrument"])
            if not inst:
                raise ValueError("Instrumento inexistente en este espacio")
            if kind == "price" and p["currency"] != inst["currency"]:
                raise ValueError("Moneda de cotización incompatible")
            if kind == "ratio" and inst["type"] != "cedear":
                raise ValueError("Ratio solo para CEDEARs")
        if kind == "fx" and p["base"] == p["quote"]:
            raise ValueError("Monedas de cambio deben ser distintas")
        r = add_record(s, ws, kind, p)
        audit(s, ws, f"{kind}_saved", {"id": r.id})
        return ok(serialize(r))


@app.post("/api/prices")
def price(data: Price, ws: WS):
    return append("price", data, ws)


@app.post("/api/ratios")
def ratio(data: Ratio, ws: WS):
    return append("ratio", data, ws)


@app.post("/api/fx")
def fx(data: FX, ws: WS):
    return append("fx", data, ws)


@app.post("/api/goals")
def goal(data: Goal, ws: WS):
    return append("goal", data, ws)


@app.post("/api/profile")
def profile(data: Profile, ws: WS):
    return append("profile", data, ws)


@app.post("/api/risk")
def risk(data: Risk, ws: WS):
    return append("risk", data, ws)


@app.post("/api/scenario")
def save_scenario(data: Scenario, ws: WS):
    result = scenario(data)
    append("scenario", data, ws)
    return ok(result)


@app.post("/api/market/refresh")
def refresh_market(ws: WS):
    if ws == "personal" and not settings.public_market_enabled:
        raise ValueError("Datos públicos desactivados; habilitar PUBLIC_MARKET_ENABLED")
    try:
        summaries = [demo_summary(symbol) if ws == "demo" else fetch_summary(symbol) for symbol in SYMBOLS]
    except Exception:
        with Session.begin() as s:
            for row in records(s, ws, "market"):
                row.payload = {**row.payload, "fetched_at": "2000-01-01T00:00:00+00:00"}
            audit(s, ws, "market_refresh_failed", {"reason": "Fuente no disponible; datos anteriores bloqueados"})
        raise ValueError("Falla de fuente pública: nuevas señales bloqueadas; revisar conexión y posiciones manualmente") from None
    with Session.begin() as s:
        for summary in summaries:
            row = s.scalar(select(Record).where(Record.workspace == ws, Record.kind == "market", Record.key == summary["symbol"]))
            if row:
                row.payload = summary
            else:
                add_record(s, ws, "market", summary, summary["symbol"])
        monitor(s, ws, {x["symbol"]: {"price": x["indicators"]["price"], "at": x["fetched_at"]} for x in summaries})
    return ok(summaries)


@app.get("/api/trading/size")
def proposed_size(
    ws: WS, symbol: Literal["BTCUSDT", "ETHUSDT"], mode: Literal["simulation", "manual"], entry: D = Query(gt=0), stop: D = Query(gt=0)
):
    with Session() as s:
        summary = next((r.payload for r in records(s, ws, "market") if r.payload["symbol"] == symbol), None)
        if not summary or now() - datetime.fromisoformat(summary["fetched_at"]) > timedelta(minutes=16):
            raise ValueError("Se necesitan reglas y datos actuales")
        r = Risk.model_validate(latest(s, ws, "risk", Risk().model_dump(mode="json")))
        exposure = sum(p["cost"] for p in positions(s, ws) if p["mode"] == mode)
        return ok(
            {
                "quantity": size_proposal(entry, stop, r, summary["rules"], exposure),
                "warning": "Tamaño orientativo. Un stop no garantiza la pérdida máxima; posibles gaps y deslizamiento.",
            }
        )


def csv_rows(s, ws, content):
    reader = csv.DictReader(io.StringIO(content))
    parsed, errors, seen = [], [], set()
    existing = {hashlib.sha256(json.dumps(r.payload, sort_keys=True).encode()).hexdigest() for r in active(s, ws, "movement")}
    base = [r.payload for r in active(s, ws, "movement")]
    for i, row in enumerate(reader, 2):
        if i > 502:
            errors.append({"line": i, "error": "Máximo 500 filas"})
            break
        try:
            p = Movement.model_validate({k: v for k, v in row.items() if v != ""}).model_dump(mode="json")
            digest = hashlib.sha256(json.dumps(p, sort_keys=True).encode()).hexdigest()
            if digest in seen or digest in existing:
                raise ValueError("Duplicado exacto")
            ledger(s, ws, base + [x["payload"] for x in parsed] + [p])
            parsed.append({"line": i, "payload": p, "hash": digest})
            seen.add(digest)
        except (ValueError, ValidationError) as exc:
            errors.append({"line": i, "error": str(exc)[:300]})
    if not parsed and not errors:
        errors.append({"line": 1, "error": "CSV vacío o sin encabezados válidos"})
    return parsed, errors


@app.post("/api/import/{stage}")
def import_csv(stage: Literal["preview", "commit"], data: CSVInput, ws: WS):
    with Session.begin() as s:
        lock_ledger(s)
        parsed, errors = csv_rows(s, ws, data.content)
        if stage == "commit":
            if errors:
                raise ValueError("Importación rechazada; corregir errores en vista previa")
            for row in parsed:
                add_record(s, ws, "movement", row["payload"], row["hash"])
            audit(s, ws, "csv_imported", {"rows": len(parsed)})
        return ok({"rows": parsed, "errors": errors, "committed": stage == "commit"})


@app.get("/api/export/{kind}")
def export(kind: Literal["movements", "portfolio", "backup"], ws: WS):
    with Session() as s:
        if kind == "backup":
            data = [
                {"id": r.id, "kind": r.kind, "key": r.key, "created_at": r.created_at, "payload": r.payload}
                for r in s.scalars(select(Record).where(Record.workspace == ws))
            ]
            # Budget excluded from workspace exports; full DB backup must preserve global counter.
            return Response(
                json.dumps(data, ensure_ascii=False),
                media_type="application/json",
                headers={"Content-Disposition": f'attachment; filename="pulse-{ws}.json"'},
            )
        if kind == "movements":
            data = [r.payload for r in active(s, ws, "movement")]
            fields = list(Movement.model_fields)
        else:
            data = [
                {
                    "account": h["account"],
                    "instrument": h["instrument"],
                    "ticker": h["metadata"]["ticker"],
                    "currency": h["metadata"]["currency"],
                    "quantity": str(h["quantity"]),
                    "cost": str(h["cost"]),
                    "value": str(h["value"]),
                    "realized": str(h["realized"]),
                }
                for h in portfolio(s, ws)["holdings"]
            ]
            fields = ["account", "instrument", "ticker", "currency", "quantity", "cost", "value", "realized"]
        output = io.StringIO()
        writer = csv.DictWriter(output, fieldnames=fields)
        writer.writeheader()
        for row in data:
            # Prevent spreadsheet formula injection in exported user-entered labels.
            writer.writerow(
                {
                    k: "'" + str(v)
                    if isinstance(v, str)
                    and v.startswith(("=", "+", "-", "@"))
                    and k not in ("amount", "quantity", "price", "fees", "taxes", "cost", "value", "realized")
                    else v
                    for k, v in row.items()
                }
            )
        return Response(output.getvalue(), media_type="text/csv", headers={"Content-Disposition": f'attachment; filename="pulse-{ws}-{kind}.csv"'})


@app.post("/api/ai")
def request_ai(data: AIRequest, ws: WS):
    with Session() as s:
        if data.module == "planning":
            profile = latest(s, ws, "profile", {})
            missing = [k for k in Profile.model_fields if not profile.get(k)]
            if missing or not records(s, ws, "goal") or not records(s, ws, "scenario"):
                raise ValueError("Completar perfil, objetivos y escenario antes de revisión asistida: " + ", ".join(missing))
            month = month_key()
            if any(month_key(datetime.fromisoformat(r.payload["at"])) == month for r in records(s, ws, "review")):
                raise ValueError("Ya hay una revisión mensual guardada; no se hará otra llamada")
            # Selected financial context only: omit account/broker identifiers,
            # portfolio description, goal names and all movement notes.
            context = {
                "month": month,
                "profile_complete": True,
                "profile": {k: str(v)[:250] for k, v in profile.items() if k != "current_portfolio"},
                "known_exposures": {
                    k: str(v) for k, v in portfolio(s, ws)["exposures"].items() if k.startswith(("type:", "currency:", "sector:", "country:"))
                },
                "valuation_incomplete": portfolio(s, ws)["incomplete"],
                "scenario": latest(s, ws, "scenario", {}),
                "goals": [{k: r.payload[k] for k in ("currency", "target", "monthly", "horizon_months", "priority")} for r in records(s, ws, "goal")],
                "scope": "Solo categorías y escenarios educativos según objetivos y restricciones informadas. No recomendar instrumentos concretos ni afirmar conclusiones fiscales; faltan fuentes actuales verificadas.",
            }
        else:
            summaries = [r.payload for r in records(s, ws, "market")]
            if len(summaries) != 2 or any(now() - datetime.fromisoformat(x["fetched_at"]) > timedelta(minutes=16) for x in summaries):
                raise ValueError("Actualizar datos confiables de ambos activos")
            context = {
                "markets": [{k: v for k, v in x.items() if k != "series"} for x in summaries],
                "positions": jsonable_encoder([p for p in positions(s, ws) if p["mode"] == data.mode], custom_encoder={D: str}),
                "risk": latest(s, ws, "risk", Risk().model_dump(mode="json")),
            }
    return ok(ai.run(ws, data, context))


@app.exception_handler(Exception)
async def internal_error(request, exc):
    # No request body, credentials or traceback in HTTP output.
    return JSONResponse(
        {"success": False, "error": {"code": "INTERNAL", "message": "Falla de servicio. Revisar conexión de datos y diagnóstico local."}},
        status_code=503,
    )
