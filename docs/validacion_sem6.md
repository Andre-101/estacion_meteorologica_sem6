# Validación de entrega SEM6 — 20 de diciembre de 2026

Proyecto Wokwi: https://wokwi.com/projects/483962472810873857

## Correspondencia con los requisitos

| Requisito | Evidencia o implementación |
|---|---|
| Plantilla React, licencia y atribución | CoreUI MIT, frontend/LICENSE-CoreUI.txt, componentes App/CurrentCards/Charts/HistoryTable |
| GET públicos y variable de entorno | /api/lecturas/ultima, /api/lecturas, /api/lecturas/promedios; VITE_API_URL; fetch sin Authorization |
| Tarjetas, selección, gráficos y tabla | Temperatura, humedad, última lectura y dispositivo; 2 series cronológicas y promedios diarios; tabla con ID y paginación |
| Filtros y estados | Rango común a gráficos e historial, limpieza, actualización manual/30 s, carga, vacío, error y móvil |
| JWT | POST y PUT sin JWT 401; otro dispositivo 403; creación 201 y actualización autorizadas |
| Persistencia y flujo | ESP32/DHT22 en Wokwi → HTTPS/JWT → FastAPI → MySQL → React |
| Configuración sin secretos | .env.example y wokwi/secrets.example.h; las configuraciones reales se excluyen de Git |

## Pruebas iniciales reproducibles

14/14 pruebas API aprobadas; 6/6 solicitudes y aserciones de Postman mediante Newman aprobadas, 0 fallos. MySQL 8.4.11, datos sintéticos, React compilado y comprobado en Chromium (390 px móvil, filtros, paginación, periodo vacío y error HTTP simulado). La colección se encuentra en docs/SEM6.postman_collection.json.

Respuesta real de Newman a GET /api/lecturas/ultima?sensor_id=ESP32-001 (HTTP 200):
```json
{"id":49,"sensor_id":"ESP32-001","fecha":"2026-12-20T19:06:40.892523Z","temperatura":26.8,"humedad":63.5}
```
El registro coincide con la consulta SQL y las tarjetas y tabla React (14:06:40 COT). Esta muestra es sintética.

## Prueba de integración Wokwi

Se verificaron diez registros nuevos (ID 50–59), en dos sesiones de simulación. GET raíz 200, autenticación POST 200, creación POST 201. Se usó localhost.run, TLS con validación de CA, y JWT; MySQL del estudiante versión 8.4.13.

Última respuesta serial, transcrita de la captura:
```json
{"id":59,"sensor_id":"ESP32-001","fecha":"2026-12-20T21:03:52.759478Z","temperatura":24.0,"humedad":50.0}
```

| Fuente | ID | Temperatura | Humedad | Hora |
|---|---:|---:|---:|---|
| Wokwi / respuesta API | 59 | 24 °C | 50 % | 21:03:52 UTC |
| MySQL | 59 | 24 °C | 50 % | 21:03:52 UTC |
| React | Última lectura | 24 °C | 50 % | 16:03:52 COT |

Los valores provienen de un sensor simulado, no de una medición ambiental física. Se comprobó un reintento exitoso y se observó limitación temporal del túnel gratuito. El túnel debe cerrarse al terminar. El enlace de Wokwi es reproducible con una configuración local nueva; no se garantiza acceso remoto permanente al backend.

No se incluyen claves, JWT ni URL del túnel utilizado.
