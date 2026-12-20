"""Ejecutar con Python 3, sin dependencias. Datos de prueba sinteticos por API real."""
import argparse
import json
import math
import os
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
COT = timezone(timedelta(hours=-5))
BASE = "http://localhost:8000/api"
ENV = {}
for line in (ROOT / ".env").read_text().splitlines():
    if line and not line.startswith("#") and "=" in line:
        k, v = line.split("=", 1)
        ENV[k] = v
REPORT = []


def call(path, method="GET", body=None, token=None, query=None):
    url = BASE + path + ("?" + urlencode(query) if query else "")
    headers = {"Content-Type": "application/json"}
    if token:
        headers["Authorization"] = "Bearer " + token
    req = Request(url, data=None if body is None else json.dumps(body).encode(),
                  headers=headers, method=method)
    try:
        with urlopen(req, timeout=10) as response:
            return response.status, json.loads(response.read())
    except HTTPError as exc:
        return exc.code, json.loads(exc.read())


def check(name, condition, details=None):
    REPORT.append({"prueba": name, "estado": "PASS" if condition else "FAIL", "detalle": details})
    print(("PASS" if condition else "FAIL") + " | " + name)


def auth(sid, env):
    status, body = call("/auth/token", "POST", {"sensor_id": sid, "clave": ENV[env]})
    check(f"Autenticacion {sid}", status == 200 and bool(body.get("access_token")), status)
    if status != 200:
        raise RuntimeError("No fue posible autenticar el dispositivo")
    return body["access_token"]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--seed", action="store_true", help="Genera lecturas HISTORICAS sinteticas mediante JWT")
    args = parser.parse_args()
    for n in range(30):
        try:
            if call("/sensores")[0] == 200:
                break
        except (URLError, TimeoutError):
            pass
        time.sleep(2)
    else:
        raise SystemExit("La API no responde. Revise docker compose logs backend")
    sid, sid2 = "ESP32-001", "ESP32-002"
    token = auth(sid, "SENSOR_1_KEY")
    token2 = auth(sid2, "SENSOR_2_KEY")
    now = datetime.now(COT)
    current = {"sensor_id": sid, "temperatura": 26.7, "humedad": 63.4}
    status, body = call("/lecturas", "POST", current)
    check("POST sin JWT rechazado", status == 401, status)
    status, body = call("/lecturas", "POST", {**current, "sensor_id": sid2}, token)
    check("JWT de otro dispositivo rechazado", status == 403, status)
    if args.seed:
        # Evita colocar datos generados en el futuro y mantiene fechas alrededor de hoy.
        for device, key in [(sid, token), (sid2, token2)]:
            for i in range(36 if device == sid else 12):
                t = now - timedelta(hours=2 * (i + 1))
                payload = {"sensor_id": device, "fecha": t.isoformat(),
                           "temperatura": round(25 + 3*math.sin(i/5) + (1 if device == sid2 else 0), 1),
                           "humedad": round(63 + 9*math.cos(i/6), 1)}
                status, _ = call("/lecturas", "POST", payload, key)
                if status != 201:
                    raise RuntimeError(f"Seed sintetico fallo: HTTP {status}")
        print("48 lecturas de prueba sinteticas enviadas por API; no representan mediciones fisicas.")
    status, inserted = call("/lecturas", "POST", current, token)
    check("POST con JWT crea lectura", status == 201, inserted)
    if status != 201:
        raise RuntimeError("No fue posible insertar")
    rid = inserted["id"]
    status, body = call(f"/lecturas/{rid}", "PUT", {"temperatura": 26.8, "humedad": 63.5})
    check("PUT sin JWT rechazado", status == 401, status)
    status, updated = call(f"/lecturas/{rid}", "PUT", {"temperatura": 26.8, "humedad": 63.5}, token)
    check("PUT con JWT permitido", status == 200 and updated.get("temperatura") == 26.8, updated)
    status, latest = call("/lecturas/ultima", query={"sensor_id": sid})
    check("GET ultima sin JWT visible y coherente", status == 200 and latest is not None and latest["sensor_id"] == sid, latest)
    filt = {"sensor_id": sid, "fecha_inicio": (now.date()-timedelta(days=6)).isoformat(),
            "fecha_fin": now.date().isoformat(), "page": 1, "page_size": 10}
    status, hist = call("/lecturas", query=filt)
    check("GET historial sin JWT, filtros y paginacion", status == 200 and len(hist.get("items", [])) <= 10
          and all(x["sensor_id"] == sid for x in hist.get("items", [])), hist)
    if hist.get("total", 0) > 10:
        status, p2 = call("/lecturas", query={**filt, "page": 2})
        check("Segunda pagina sin IDs repetidos", status == 200 and bool(p2["items"])
              and not ({r["id"] for r in hist["items"]} & {r["id"] for r in p2["items"]}))
    status, avg = call("/lecturas/promedios", query={k:v for k,v in filt.items() if k not in ("page","page_size")})
    check("GET promedios diarios sin JWT", status == 200 and isinstance(avg, list) and bool(avg), avg)
    status, other = call("/lecturas", query={**filt, "sensor_id": sid2})
    check("Filtro de dispositivo", status == 200 and all(r["sensor_id"] == sid2 for r in other["items"]), other)
    status, empty = call("/lecturas", query={**filt, "fecha_inicio":"2000-01-01","fecha_fin":"2000-01-02"})
    check("Periodo sin mediciones", status == 200 and empty["total"] == 0, empty)
    status, bad = call("/lecturas", query={**filt, "fecha_inicio":"2000-01-02","fecha_fin":"2000-01-01"})
    check("Rango invertido rechazado", status == 422, status)
    target = ROOT / "evidencias"; target.mkdir(exist_ok=True)
    path = target / "resultado_api.json"
    path.write_text(json.dumps(REPORT, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"Resultado: {sum(row['estado']=='PASS' for row in REPORT)}/{len(REPORT)} pruebas. Archivo: {path}")
    if any(row["estado"] == "FAIL" for row in REPORT):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
