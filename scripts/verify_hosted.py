"""Verify a private deployment without printing auth secrets or session tokens."""

import base64
import json
import shutil
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.parse import urlparse

root = Path(__file__).resolve().parents[1]
url = sys.argv[1]
if urlparse(url).scheme != "https" or not (urlparse(url).hostname or "").endswith(".vercel.app"):
    raise SystemExit("Usar la URL HTTPS del despliegue Vercel")
credentials = json.loads((root / ".local/hosted-credentials.json").read_text(encoding="utf-8"))
auth = base64.b64encode((credentials["username"] + ":" + credentials["password"]).encode()).decode()
command = shutil.which("vercel.cmd") or shutil.which("vercel")
config = root / ".local/verify-curl.conf"


def fetch(path, authenticated=True, body=None, token=""):
    lines = ["silent", "show-error", 'write-out = "\\n%{http_code}"']
    if authenticated:
        lines.append("header = " + json.dumps("Authorization: Basic " + auth))
    if body is not None:
        lines += [
            'request = "POST"',
            'header = "Content-Type: application/json"',
            "header = " + json.dumps("X-Pulse-Token: " + token),
            "data = " + json.dumps(json.dumps(body)),
        ]
    config.write_text("\n".join(lines), encoding="utf-8")
    try:
        result = subprocess.run(
            [command, "curl", path, "--deployment", url, "--scope", "fmcodes-projects", "--", "--config", str(config)],
            cwd=root,
            capture_output=True,
            text=True,
            encoding="utf-8",
        )
        if result.returncode:
            raise RuntimeError("La verificación HTTP no pudo completarse (CLI curl)")
        content, code = result.stdout.rsplit("\n", 1)
        return int(code.strip()), content
    finally:
        config.unlink(missing_ok=True)


if __name__ == "__main__":
    code, _ = fetch("/api/session", authenticated=False)
    assert code == 401, f"Lectura sin autenticación: {code}"
    code, _ = fetch("/")
    assert code == 200, f"Interfaz autenticada: {code}"
    code, body = fetch("/api/health")
    assert code == 200, f"Health API: {code} {body[:160]}"
    print("health:", json.loads(body)["data"])
    for ws in ("demo", "personal"):
        code, body = fetch("/api/state?workspace=" + ws)
        assert code == 200, f"Estado de {ws}: {code}"
        state = json.loads(body)["data"]
        assert not state["integrations"]["ai_enabled"]
        assert state["budget"]["spent_usd"] == "0"
        print(ws, {"movements": len(state["movements"]), "positions": len(state["positions"]), "spent_usd": state["budget"]["spent_usd"]})
    if "--write-demo" in sys.argv:
        code, body = fetch("/api/session")
        assert code == 200
        token = json.loads(body)["data"]["token"]
        payload = {
            "type": "income",
            "account": "DEMO verificación de despliegue",
            "currency": "ARS",
            "amount": "1",
            "at": datetime.now(timezone.utc).isoformat(),
            "note": "DEMO · verificación temporal de persistencia remota",
        }
        code, body = fetch("/api/movements?workspace=demo", body=payload, token=token)
        assert code == 200, f"Escritura demo: {code}"
        record_id = json.loads(body)["data"]["id"]
        code, body = fetch("/api/state?workspace=demo")
        assert code == 200 and any(r["id"] == record_id for r in json.loads(body)["data"]["movements"])
        code, _ = fetch(
            "/api/correct/" + record_id + "?workspace=demo",
            body={"reason": "Prueba remota completada; conservar solo trazabilidad de verificación"},
            token=token,
        )
        assert code == 200, f"Corrección demo: {code}"
        code, body = fetch("/api/state?workspace=demo")
        assert code == 200 and all(r["id"] != record_id for r in json.loads(body)["data"]["movements"])
        print("Escritura y lectura PostgreSQL verificadas; movimiento demo anulado con auditoría. Espacio personal intacto.")
    print("Autenticación, interfaz y API remotas verificadas; sin llamadas pagas ni mensajes externos.")
