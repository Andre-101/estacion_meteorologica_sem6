"""Local authenticated relay for readings copied from Wokwi's serial monitor."""
import json
import math
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError

BASE = "http://127.0.0.1:8000/api"
ROOT = Path(__file__).resolve().parents[1]
SENSOR = "ESP32-001"


def key():
    env = ROOT / ".env"
    if not env.is_file():
        raise SystemExit("Falta .env. Ejecuta arrancar.ps1 primero.")
    for line in env.read_text(encoding="utf-8-sig").splitlines():
        if line.startswith("SENSOR_1_KEY="):
            return line.split("=", 1)[1].strip()
    raise SystemExit("SENSOR_1_KEY no está configurada.")


def post(path, payload, token=None):
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    request = Request(BASE + path, method="POST",
                      data=json.dumps(payload).encode(), headers=headers)
    with urlopen(request, timeout=10) as response:
        return response.status, json.load(response)


def auth():
    status, body = post("/auth/token", {"sensor_id": SENSOR, "clave": key()})
    print(f"POST /api/auth/token -> {status} (JWT recibido)")
    return body["access_token"]


def parse(line):
    prefix = "WOKWI_JSON "
    if line.startswith(prefix):
        line = line[len(prefix):]
    obj = json.loads(line)
    if not isinstance(obj, dict) or obj.get("sensor_id") != SENSOR:
        raise ValueError("La lectura debe corresponder a ESP32-001.")
    result = {"sensor_id": SENSOR}
    for field, lo, hi in [("temperatura", -40, 80), ("humedad", 0, 100)]:
        n = obj[field]
        if isinstance(n, bool) or not isinstance(n, (int, float)) or not math.isfinite(n) or not lo <= n <= hi:
            raise ValueError("Valor inválido: " + field)
        result[field] = n
    return result


def main():
    try:
        token = auth()
    except (HTTPError, URLError) as exc:
        raise SystemExit(f"No se pudo autenticar en FastAPI local: {exc}")
    print("Copia una línea WOKWI_JSON del monitor serial y pégala aquí.")
    print("La lectura se registra por JWT. Escribe q para salir.")
    while True:
        try:
            line = input("Wokwi > ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if line.lower() == "q":
            break
        if not line:
            continue
        try:
            obj = parse(line)
            try:
                status, saved = post("/lecturas", obj, token)
            except HTTPError as exc:
                if exc.code != 401:
                    raise
                token = auth()
                status, saved = post("/lecturas", obj, token)
            print(f"POST /api/lecturas -> {status}")
            print(json.dumps(saved, ensure_ascii=False, indent=2))
        except (ValueError, KeyError, TypeError, HTTPError, URLError) as exc:
            print(f"No se registró la lectura: {exc}")


if __name__ == "__main__":
    main()
