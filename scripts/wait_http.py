"""Read-only readiness check using GET, with bounded retry and no dependencies."""

import sys
import time
import urllib.request

for attempt in range(60):
    try:
        with urllib.request.urlopen(sys.argv[1], timeout=1) as response:
            if response.status == 200:
                raise SystemExit(0)
    except (OSError, TimeoutError):
        time.sleep(0.5)
raise SystemExit("El servicio no respondió a GET dentro del plazo")
