"""Explicit demo reset, never touches personal data or global AI budget."""

import sys

from sqlalchemy import delete

from .db import Record, Session
from .seed import seed

if __name__ == "__main__":
    if sys.argv[1:] != ["--confirm-demo"]:
        raise SystemExit("Usar --confirm-demo para reemplazar SOLO registros del espacio demo")
    with Session.begin() as s:
        s.execute(delete(Record).where(Record.workspace == "demo"))
        seed(s)
    print("Demo reiniciada. Datos personales y presupuesto global conservados.")
