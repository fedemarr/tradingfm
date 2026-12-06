"""Public read-only Binance adapter; no order endpoints or private keys."""

import math
from datetime import datetime, timedelta, timezone
from decimal import Decimal as D

import httpx
import pandas as pd

from .db import now

BASE = "https://data-api.binance.vision"
SYMBOLS = ("BTCUSDT", "ETHUSDT")
RULE_VERSION = "trend-v1"


def candles_valid(rows, interval, current=None):
    current = current or now()
    ms = int(current.timestamp() * 1000)
    step = interval * 60 * 1000
    if len(rows) < 60:
        raise ValueError("Historial insuficiente")
    for i, r in enumerate(rows):
        if int(r[0]) % step or int(r[6]) != int(r[0]) + step - 1 or int(r[6]) >= ms:
            raise ValueError("Vela abierta o timestamp inválido")
        if i and int(r[0]) - int(rows[i - 1][0]) != step:
            raise ValueError("Velas faltantes, desordenadas o duplicadas")
        o, h, low, close, volume = map(float, r[1:6])
        if (
            not all(math.isfinite(x) for x in (o, h, low, close, volume))
            or min(o, low, close) <= 0
            or h < max(o, close, low)
            or low > min(o, close)
            or volume < 0
        ):
            raise ValueError("OHLCV inválido")
    if ms - int(rows[-1][6]) > step + 60_000:
        raise ValueError("Datos atrasados")


def indicators(rows):
    df = pd.DataFrame([{"open": float(r[1]), "high": float(r[2]), "low": float(r[3]), "close": float(r[4]), "volume": float(r[5])} for r in rows])
    close = df.close
    ema20 = close.ewm(span=20, adjust=False).mean()
    ema50 = close.ewm(span=50, adjust=False).mean()
    delta = close.diff()

    # Wilder smoothing seeded by SMA of the first 14 deltas/TR values.
    def wilder(series):
        seed = series.iloc[:14].mean()
        result = [seed]
        for value in series.iloc[14:]:
            result.append((result[-1] * 13 + value) / 14)
        return result[-1]

    gain, loss = wilder(delta.iloc[1:].clip(lower=0)), wilder((-delta.iloc[1:]).clip(lower=0))
    rsi = 100 if loss == 0 and gain > 0 else 50 if loss == 0 else 100 - 100 / (1 + gain / loss)
    tr = pd.concat([df.high - df.low, (df.high - close.shift()).abs(), (df.low - close.shift()).abs()], axis=1).max(axis=1)
    atr = wilder(tr)
    vol_base = df.volume.iloc[-21:-1].mean()
    return {
        "price": str(close.iloc[-1]),
        "ema20": float(ema20.iloc[-1]),
        "ema50": float(ema50.iloc[-1]),
        "rsi14": rsi,
        "atr14": atr,
        "relative_volume": float(df.volume.iloc[-1] / vol_base) if vol_base else 0,
    }


def candidate(summary):
    i, context = summary["indicators"], summary["context"]
    return bool(i["ema20"] > i["ema50"] and context["ema20"] > context["ema50"] and 45 <= i["rsi14"] <= 68 and i["relative_volume"] >= 1.1)


def demo_rows(symbol, interval=15, count=180, current=None):
    current = current or now()
    step = interval * 60_000
    end = int(current.timestamp() * 1000) // step * step
    base = 62000 if symbol == "BTCUSDT" else 2600
    result = []
    for i in range(count):
        start = end - (count - i) * step
        close = base * (1 + 0.0002 * i + 0.009 * math.sin(i / 7))
        op = close * (1 + 0.001 * math.sin(i))
        result.append(
            [
                start,
                str(op),
                str(max(op, close) * 1.003),
                str(min(op, close) * 0.997),
                str(close),
                str(100 + 40 * (1 + math.sin(i / 5))),
                start + step - 1,
            ]
        )
    return result


def build_summary(symbol, rows, hourly, rules, demo=False, current=None):
    candles_valid(rows, 15, current)
    candles_valid(hourly, 60, current)
    result = {
        "symbol": symbol,
        "as_of": datetime.fromtimestamp((int(rows[-1][6]) + 1) / 1000, timezone.utc).isoformat(),
        "fetched_at": (current or now()).isoformat(),
        "indicators": indicators(rows),
        "context": indicators(hourly),
        "rules": rules,
        "rule_version": RULE_VERSION,
        "demo": demo,
        "source": "Datos sintéticos reproducibles" if demo else BASE,
        "series": [{"at": r[0], "close": r[4]} for r in rows[-60:]],
    }
    result["candidate"] = candidate(result)
    return result


def demo_summary(symbol):
    # Synthetic filters explicitly belong only to demo, never used for live sizing.
    return build_summary(
        symbol,
        demo_rows(symbol),
        demo_rows(symbol, 60),
        {"stepSize": ".00001", "minQty": ".00001", "minNotional": "5", "tickSize": ".01", "demo": True},
        True,
    )


def fetch_summary(symbol):
    if symbol not in SYMBOLS:
        raise ValueError("Símbolo no permitido")
    with httpx.Client(base_url=BASE, timeout=12) as client:

        def get(path, params):
            r = client.get(path, params=params)
            r.raise_for_status()  # no silent retries on 429/418, connection errors or bans
            return r.json()

        server = get("/api/v3/time", {})
        current = datetime.fromtimestamp(server["serverTime"] / 1000, timezone.utc)
        if abs((current - now()).total_seconds()) > 60:
            raise ValueError("Reloj local desincronizado")
        info = get("/api/v3/exchangeInfo", {"symbol": symbol})["symbols"][0]
        if info["status"] != "TRADING" or not info.get("isSpotTradingAllowed"):
            raise ValueError("Par Spot no disponible")
        filters = {f["filterType"]: f for f in info["filters"]}
        rules = {
            **{k: filters["LOT_SIZE"][k] for k in ("stepSize", "minQty")},
            "tickSize": filters["PRICE_FILTER"]["tickSize"],
            "minNotional": (filters.get("NOTIONAL") or filters.get("MIN_NOTIONAL"))["minNotional"],
        }

        def klines(interval):
            raw = get("/api/v3/klines", {"symbol": symbol, "interval": interval, "limit": 201})
            return [r for r in raw if r[6] < server["serverTime"]][-200:]

        return build_summary(symbol, klines("15m"), klines("1h"), rules, current=current)


def live_quotes():
    result = {}
    with httpx.Client(base_url=BASE, timeout=10) as client:
        for symbol in SYMBOLS:
            response = client.get("/api/v3/ticker/price", params={"symbol": symbol})
            response.raise_for_status()
            price = D(response.json()["price"])
            if price <= 0:
                raise ValueError("Precio inválido")
            result[symbol] = {"price": str(price), "at": now().isoformat()}
    return result


def validate_signal(signal, summary, has_position, paused=False, current=None):
    current = current or now()
    if summary["symbol"] != signal.symbol or signal.as_of.tzinfo is None or signal.valid_until.tzinfo is None:
        raise ValueError("Símbolo o zona horaria inválida")
    candle = datetime.fromisoformat(summary["as_of"])
    if signal.as_of != candle or signal.as_of > current or not current < signal.valid_until <= candle + timedelta(minutes=15):
        raise ValueError("Señal vencida, futura o fuera de la vela")
    if current - datetime.fromisoformat(summary["fetched_at"]) > timedelta(minutes=16):
        raise ValueError("Datos atrasados")
    if signal.action in ("EXIT", "HOLD") and not has_position:
        raise ValueError("HOLD/EXIT requieren posición")
    if signal.action == "ENTER_LONG":
        if paused or not summary["candidate"]:
            raise ValueError("Nuevas señales pausadas o filtro determinista no satisfecho")
        if any(x is None for x in (signal.entry_low, signal.entry_high, signal.stop_loss, signal.take_profit)):
            raise ValueError("Precios incompletos")
        low, high, stop, target = signal.entry_low, signal.entry_high, signal.stop_loss, signal.take_profit
        price = D(summary["indicators"]["price"])
        if not 0 < stop < low <= high < target or abs(low / price - 1) > D(".02") or abs(high / price - 1) > D(".02"):
            raise ValueError("Precios incoherentes o alejados del mercado")
        if target - high <= high * D(".003"):
            raise ValueError("Objetivo insuficiente frente a costos mínimos conservadores")
        tick = D(summary["rules"]["tickSize"])
        if any(v % tick != 0 for v in (low, high, stop, target)):
            raise ValueError("Precios fuera de incremento oficial")
    return signal
