"""Reproducible deterministic baseline, never attributed to AI.

Signals use only prior closed bars; fills at next open. Stop-first when both stop
and target touch; gap exits use worse open. Includes commission/slippage both sides.
Development 60%, fixed rules evaluated on remaining 40%, no optimization.
"""

import json
from datetime import datetime, timezone

from .market import demo_rows, indicators


def run(rows, start, end, fee=0.001, slip=0.0005):
    cash, quantity, cost, stop, target = 1000.0, 0.0, 0.0, 0.0, 0.0
    trades, curve = [], []
    for i in range(max(200, start), end):
        # Current bar is never included in decision metrics.
        history = rows[:i]
        metric = indicators(history[-200:])
        groups = [history[j : j + 4] for j in range(0, len(history) - 3, 4)]
        hourly = [
            [g[0][0], g[0][1], max(float(b[2]) for b in g), min(float(b[3]) for b in g), g[-1][4], sum(float(b[5]) for b in g), g[-1][6]]
            for g in groups
        ]
        trend = indicators(hourly[-100:])
        op, high, low, close = map(float, rows[i][1:5])
        if quantity:
            exit_price = min(op, stop) if low <= stop else max(op, target) if high >= target else op if metric["ema20"] < metric["ema50"] else None
            if exit_price is not None:
                net = quantity * exit_price * (1 - slip) * (1 - fee)
                cash += net
                trades.append({"bar": i, "pnl": round(net - cost, 6)})
                quantity = 0
        elif (
            metric["ema20"] > metric["ema50"] and trend["ema20"] > trend["ema50"] and 45 <= metric["rsi14"] <= 68 and metric["relative_volume"] >= 1.1
        ):
            fill = op * (1 + slip)
            stop, target = fill - 2 * metric["atr14"], fill + 3 * metric["atr14"]
            quantity = min(cash * 0.01 / (fill - stop + fill * (fee + slip) * 2), cash * 0.25 / fill)
            cost = quantity * fill * (1 + fee)
            cash -= cost
            # Entry bar can also hit protection; conservatively stop-first.
            if low <= stop or high >= target:
                exit_price = min(op, stop) if low <= stop else target
                net = quantity * exit_price * (1 - slip) * (1 - fee)
                cash += net
                trades.append({"bar": i, "pnl": round(net - cost, 6)})
                quantity = 0
        curve.append(round(cash + quantity * close * (1 - slip) * (1 - fee), 6))
    final = curve[-1] if curve else 1000
    peak, drawdown = 1000.0, 0.0
    for value in curve:
        peak = max(peak, value)
        drawdown = max(drawdown, 1 - value / peak)
    return {
        "initial": 1000,
        "final_marked_net_exit_costs": final,
        "closed_trades": len(trades),
        "max_drawdown": drawdown,
        "trades": trades,
        "bars": len(curve),
    }


def report():
    rows = demo_rows("BTCUSDT", count=1200, current=datetime(2026, 1, 1, tzinfo=timezone.utc))
    split = int(len(rows) * 0.6)
    return {
        "data": "DEMO sintética; no evidencia de rendimiento real ni de IA",
        "development": run(rows, 200, split),
        "out_of_sample": run(rows, split, len(rows)),
        "rules": "trend-v1; sin optimización; señal cierre previo, ejecución próxima apertura; stop primero; costos 10 bps + deslizamiento 5 bps por lado",
    }


if __name__ == "__main__":
    print(json.dumps(report(), indent=2))
