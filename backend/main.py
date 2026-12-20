"""SEM6: public read-only API and per-device authenticated writes."""
import hashlib
import hmac
import os
import secrets
from contextlib import asynccontextmanager, contextmanager
from datetime import date, datetime, time, timedelta, timezone
from typing import Annotated, Literal

import jwt
import pymysql
from fastapi import APIRouter, Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator
from pymysql.cursors import DictCursor

UTC = timezone.utc
CALI = timezone(timedelta(hours=-5))
JWT_SECRET = os.environ["JWT_SECRET"]
if len(JWT_SECRET) < 32 or "REEMPLAZAR" in JWT_SECRET:
    raise RuntimeError("Configure JWT_SECRET con al menos 32 caracteres aleatorios")
PERMISSIONS = "lecturas:crear,lecturas:leer,lecturas:actualizar"
SensorID = Annotated[str, Field(min_length=1, max_length=48, pattern=r"^[A-Za-z0-9_-]+$")]
Temp = Annotated[float, Field(ge=-40, le=80, allow_inf_nan=False)]
Humidity = Annotated[float, Field(ge=0, le=100, allow_inf_nan=False)]


@contextmanager
def db():
    conn = pymysql.connect(
        host=os.getenv("MYSQL_HOST", "localhost"),
        port=int(os.getenv("MYSQL_PORT", "3306")),
        user=os.getenv("MYSQL_USER", "meteorologia"),
        password=os.environ["MYSQL_PASSWORD"],
        database=os.getenv("MYSQL_DATABASE", "meteorologia"),
        charset="utf8mb4", cursorclass=DictCursor,
        connect_timeout=5, read_timeout=10, write_timeout=10,
    )
    try:
        with conn.cursor() as cursor:
            yield cursor
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def utc_naive(value: datetime):
    if value.tzinfo is None:
        raise ValueError("La fecha de medición debe incluir zona horaria")
    return value.astimezone(UTC).replace(tzinfo=None)


def utc_iso(value: datetime):
    return value.replace(tzinfo=UTC).isoformat()


def hash_key(key: str, salt=None):
    salt = salt or secrets.token_hex(16)
    digest = hashlib.pbkdf2_hmac("sha256", key.encode(), bytes.fromhex(salt), 600_000).hex()
    return salt + ":" + digest


def verify_key(key: str, stored: str):
    return hmac.compare_digest(hash_key(key, stored.split(":")[0]), stored)


def init_db():
    with db() as c:
        c.execute("""CREATE TABLE IF NOT EXISTS sensores (
            sensor_id VARCHAR(48) COLLATE utf8mb4_bin PRIMARY KEY,
            nombre VARCHAR(100) NOT NULL,
            clave_hash VARCHAR(100) NOT NULL,
            activo BOOLEAN NOT NULL DEFAULT TRUE,
            permisos VARCHAR(255) NOT NULL
        ) ENGINE=InnoDB""")
        c.execute("""CREATE TABLE IF NOT EXISTS datos_sensores (
            id BIGINT UNSIGNED AUTO_INCREMENT PRIMARY KEY,
            sensor_id VARCHAR(48) COLLATE utf8mb4_bin NOT NULL,
            fecha DATETIME(6) NOT NULL,
            temperatura DOUBLE NOT NULL,
            humedad DOUBLE NOT NULL,
            FOREIGN KEY (sensor_id) REFERENCES sensores(sensor_id),
            INDEX ix_sensor_fecha (sensor_id, fecha, id)
        ) ENGINE=InnoDB""")
        for sid, name, var in [
            ("ESP32-001", "Estación 1", "SENSOR_1_KEY"),
            ("ESP32-002", "Estación 2 (pruebas)", "SENSOR_2_KEY"),
        ]:
            key = os.environ[var]
            if len(key) < 16 or "REEMPLAZAR" in key:
                raise RuntimeError(f"Configure {var} con una clave aleatoria de al menos 16 caracteres")
            c.execute("SELECT sensor_id FROM sensores WHERE sensor_id=%s", (sid,))
            if not c.fetchone():
                c.execute("INSERT INTO sensores VALUES (%s,%s,%s,TRUE,%s)",
                          (sid, name, hash_key(key), PERMISSIONS))


@asynccontextmanager
async def lifespan(app):
    init_db()
    yield


app = FastAPI(title="BIU | Estación meteorológica", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[x.strip() for x in os.getenv(
        "CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(",") if x.strip()],
    allow_methods=["GET", "POST", "PUT", "PATCH", "OPTIONS"],
    allow_headers=["Content-Type", "Authorization"],
    allow_credentials=False,
)
router = APIRouter(prefix="/api", tags=["Estación meteorológica"])
bearer = HTTPBearer(auto_error=False)


@app.exception_handler(pymysql.MySQLError)
async def database_error(request, exc):
    from fastapi.responses import JSONResponse
    return JSONResponse(status_code=503, content={"detail": "Base de datos no disponible"})


class Credenciales(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sensor_id: SensorID
    clave: SecretStr = Field(min_length=1, max_length=256)


class LecturaIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    sensor_id: SensorID
    temperatura: Temp
    humedad: Humidity
    fecha: datetime | None = None

    @model_validator(mode="after")
    def validate_zone(self):
        if self.fecha is not None:
            utc_naive(self.fecha)
        return self


class LecturaUpdate(BaseModel):
    model_config = ConfigDict(extra="forbid")
    temperatura: Temp
    humedad: Humidity


class LecturaOut(BaseModel):
    id: int
    sensor_id: str
    fecha: datetime
    temperatura: float
    humedad: float


def public_row(row):
    if not row:
        return None
    return {**row, "fecha": utc_iso(row["fecha"])}


def scope_required(permission):
    def verify_token(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)):
        unauthorized = HTTPException(401, "JWT inválido o ausente",
                                     headers={"WWW-Authenticate": "Bearer"})
        if credentials is None:
            raise unauthorized
        try:
            claims = jwt.decode(credentials.credentials, JWT_SECRET, algorithms=["HS256"],
                                issuer="estacion-sem6",
                                options={"require": ["sub", "exp", "iat", "iss", "permisos"]})
            if not isinstance(claims.get("permisos"), list):
                raise unauthorized
        except jwt.PyJWTError:
            raise unauthorized
        with db() as c:
            c.execute("SELECT sensor_id,activo,permisos FROM sensores WHERE sensor_id=%s",
                      (claims["sub"],))
            sensor = c.fetchone()
        if not sensor or not sensor["activo"]:
            raise unauthorized
        if permission not in claims["permisos"] or permission not in sensor["permisos"].split(","):
            raise HTTPException(403, "Permiso insuficiente")
        return sensor["sensor_id"]
    return verify_token


@app.get("/")
def estado():
    return {"estado": "API iniciada", "docs": "/docs"}


@router.get("/sensores")
def listar_sensores():
    with db() as c:
        c.execute("SELECT sensor_id,nombre FROM sensores WHERE activo=TRUE ORDER BY sensor_id")
        return c.fetchall()


@router.post("/auth/token")
def token(body: Credenciales):
    with db() as c:
        c.execute("SELECT sensor_id,activo,clave_hash,permisos FROM sensores WHERE sensor_id=%s",
                  (body.sensor_id,))
        sensor = c.fetchone()
    if not sensor or not sensor["activo"] or not verify_key(body.clave.get_secret_value(), sensor["clave_hash"]):
        raise HTTPException(401, "Credenciales inválidas")
    now = datetime.now(UTC)
    expires_in = 3600
    access_token = jwt.encode(
        {"sub": sensor["sensor_id"], "iat": now, "exp": now + timedelta(seconds=expires_in),
         "iss": "estacion-sem6", "permisos": sensor["permisos"].split(",")},
        JWT_SECRET, algorithm="HS256")
    return {"access_token": access_token, "token_type": "bearer", "expires_in": expires_in}


@router.get("/lecturas/ultima", response_model=LecturaOut | None)
def ultima(sensor_id: SensorID):
    with db() as c:
        c.execute("""SELECT id,sensor_id,fecha,temperatura,humedad FROM datos_sensores
                  WHERE sensor_id=%s ORDER BY fecha DESC,id DESC LIMIT 1""", (sensor_id,))
        return public_row(c.fetchone())


def rango(sensor_id, fecha_inicio, fecha_fin):
    if fecha_inicio and fecha_fin and fecha_inicio > fecha_fin:
        raise HTTPException(422, "fecha_inicio debe ser anterior o igual a fecha_fin")
    predicates = ["sensor_id=%s"]
    values = [sensor_id]
    if fecha_inicio:
        predicates.append("fecha >= %s")
        values.append(utc_naive(datetime.combine(fecha_inicio, time.min, CALI)))
    if fecha_fin:
        if fecha_fin == date.max:
            raise HTTPException(422, "fecha_fin fuera de rango")
        predicates.append("fecha < %s")
        values.append(utc_naive(datetime.combine(fecha_fin + timedelta(days=1), time.min, CALI)))
    return " AND ".join(predicates), values


@router.get("/lecturas")
def historial(sensor_id: SensorID, fecha_inicio: date | None = None, fecha_fin: date | None = None,
              page: int = Query(1, ge=1, le=1_000_000), page_size: int = Query(10, ge=1, le=500),
              orden: Literal["asc", "desc"] = "desc"):
    where, values = rango(sensor_id, fecha_inicio, fecha_fin)
    with db() as c:
        c.execute("SELECT COUNT(*) AS total FROM datos_sensores WHERE " + where, values)
        total = c.fetchone()["total"]
        order = "ASC" if orden == "asc" else "DESC"
        c.execute("SELECT id,sensor_id,fecha,temperatura,humedad FROM datos_sensores WHERE " +
                  where + f" ORDER BY fecha {order},id {order} LIMIT %s OFFSET %s",
                  [*values, page_size, (page-1)*page_size])
        return {"items": [public_row(row) for row in c.fetchall()], "total": total,
                "page": page, "page_size": page_size}


@router.get("/lecturas/promedios")
def promedios(sensor_id: SensorID, fecha_inicio: date | None = None, fecha_fin: date | None = None):
    where, values = rango(sensor_id, fecha_inicio, fecha_fin)
    with db() as c:
        c.execute("""SELECT DATE(DATE_SUB(fecha, INTERVAL 5 HOUR)) AS dia,
            AVG(temperatura) AS temperatura, AVG(humedad) AS humedad, COUNT(*) AS cantidad
            FROM datos_sensores WHERE """ + where + " GROUP BY dia ORDER BY dia ASC", values)
        return c.fetchall()


@router.post("/lecturas", response_model=LecturaOut, status_code=201)
def crear(body: LecturaIn, sid=Depends(scope_required("lecturas:crear"))):
    if body.sensor_id != sid:
        raise HTTPException(403, "El JWT solo autoriza el dispositivo titular")
    fecha = utc_naive(body.fecha or datetime.now(UTC))
    with db() as c:
        c.execute("INSERT INTO datos_sensores (sensor_id,fecha,temperatura,humedad) VALUES (%s,%s,%s,%s)",
                  (sid, fecha, body.temperatura, body.humedad))
        return public_row({"id": c.lastrowid, "sensor_id": sid, "fecha": fecha,
                           "temperatura": body.temperatura, "humedad": body.humedad})


@router.put("/lecturas/{id}", response_model=LecturaOut)
def actualizar(id: int, body: LecturaUpdate, sid=Depends(scope_required("lecturas:actualizar"))):
    with db() as c:
        c.execute("SELECT id,sensor_id,fecha,temperatura,humedad FROM datos_sensores "
                  "WHERE id=%s AND sensor_id=%s FOR UPDATE", (id, sid))
        row = c.fetchone()
        if not row:
            raise HTTPException(404, "Lectura no encontrada para este dispositivo")
        c.execute("UPDATE datos_sensores SET temperatura=%s,humedad=%s WHERE id=%s AND sensor_id=%s",
                  (body.temperatura, body.humedad, id, sid))
        row.update(temperatura=body.temperatura, humedad=body.humedad)
        return public_row(row)


app.include_router(router)
