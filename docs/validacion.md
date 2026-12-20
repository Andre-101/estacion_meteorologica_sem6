# Validación inicial de SEM6

Datos exclusivamente sintéticos enviados por el script de prueba al backend FastAPI con MySQL Community Server 8.4.11 real. No corresponden a Wokwi ni a un sensor físico.

## Backend y base de datos

Resultado: **14/14 pruebas correctas**.

| Prueba | Resultado |
|---|---|
| Autenticacion ESP32-001 | PASS |
| Autenticacion ESP32-002 | PASS |
| POST sin JWT rechazado | PASS |
| JWT de otro dispositivo rechazado | PASS |
| POST con JWT crea lectura | PASS |
| PUT sin JWT rechazado | PASS |
| PUT con JWT permitido | PASS |
| GET ultima sin JWT visible y coherente | PASS |
| GET historial sin JWT, filtros y paginacion | PASS |
| Segunda pagina sin IDs repetidos | PASS |
| GET promedios diarios sin JWT | PASS |
| Filtro de dispositivo | PASS |
| Periodo sin mediciones | PASS |
| Rango invertido rechazado | PASS |

Se verificó también una consulta SQL directa, con últimos diez registros y promedios diarios. Consulte `evidencias/mysql_sintetico.json` y `evidencias/resultado_api_sintetico.json`.

## Frontend

`npm run build`: compilación Vite exitosa. La verificación de interacción y capturas en navegador está pendiente de finalizar.

## Pendiente de evidencia final

- Envío desde Wokwi a la API mediante JWT; la simulación no se ha ejecutado aquí.
- Comparación en Postman y captura de la simulación; la colección ya está incluida.
- Capturas finales y descripción de las contribuciones.
