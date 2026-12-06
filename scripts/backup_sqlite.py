"""Consistent online SQLite backup, including budget. Never restore automatically."""

import sqlite3
from datetime import datetime, timezone
from pathlib import Path

root = Path(__file__).resolve().parents[1]
source = root / "backend" / "pulse.db"
if not source.exists():
    raise SystemExit("No existe backend/pulse.db; no se creó una base vacía")
target = root / "backups" / f"pulse-{datetime.now(timezone.utc):%Y%m%d-%H%M%S}.db"
target.parent.mkdir(exist_ok=True)
with sqlite3.connect(f"file:{source.as_posix()}?mode=ro", uri=True) as src, sqlite3.connect(target) as dst:
    src.backup(dst)
print(target)
