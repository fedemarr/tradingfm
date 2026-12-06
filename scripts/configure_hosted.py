"""Generate dedicated credentials and configure Vercel without printing secrets.

Does not provision databases, change billing or enable AI/external messages.
"""

import json
import secrets
import shutil
import subprocess
from pathlib import Path


root = Path(__file__).resolve().parents[1]
private = root / ".local" / "hosted-credentials.json"
private.parent.mkdir(exist_ok=True)
if private.exists():
    credentials = json.loads(private.read_text(encoding="utf-8"))
else:
    credentials = {"username": "pulse", "password": secrets.token_urlsafe(32), "api_token": secrets.token_urlsafe(48)}
    private.write_text(json.dumps(credentials, indent=2), encoding="utf-8")
command = shutil.which("vercel.cmd") or shutil.which("vercel")
if not command:
    raise SystemExit("Instalar Vercel CLI primero")
variables = {
    "HOSTED_MODE": "true",
    "PULSE_AUTH_USERNAME": credentials["username"],
    "PULSE_AUTH_PASSWORD": credentials["password"],
    "API_TOKEN": credentials["api_token"],
    "AI_ENABLED": "false",
    "PUBLIC_MARKET_ENABLED": "false",
    "TELEGRAM_ENABLED": "false",
    "TELEGRAM_EXTERNAL_AUTHORIZED": "false",
    "PULSE_ALLOWED_HOSTS": "tradingfm.vercel.app,tradingfm-fmcodes-projects.vercel.app",
}
for name, value in variables.items():
    result = subprocess.run(
        [
            command,
            "env",
            "add",
            name,
            "production,preview",
            "--sensitive" if name in ("PULSE_AUTH_USERNAME", "PULSE_AUTH_PASSWORD", "API_TOKEN") else "--no-sensitive",
            "--force",
            "--yes",
            "--scope",
            "fmcodes-projects",
        ],
        input=value,
        encoding="utf-8",
        capture_output=True,
        cwd=root,
    )
    if result.returncode:
        (private.parent / "hosted-config-error.log").write_text(result.stdout + result.stderr, encoding="utf-8")
        raise SystemExit(f"No se pudo configurar {name}; revisar Vercel sin exponer valores")
    print(f"{name}: configurada")
print(f"Credenciales guardadas solo en {private}; no incluidas en Git ni despliegue.")
