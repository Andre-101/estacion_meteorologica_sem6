# Wokwi gratuito: alternativa con puente serial local

Si la conexión TLS del gateway público de Wokwi finaliza durante el handshake (HTTPClient -1, TLS -29312 / EOF), usa el puente serial documentado aquí. No desactives TLS ni transmitas las credenciales por HTTP público.

1. Mantén el stack Docker Compose local activo y cierra cloudflared (Ctrl+C), que ya no se necesita.
2. En el mismo proyecto ESP32 + DHT22 de Wokwi, reemplaza únicamente el contenido de sketch.ino por `wokwi/relay_serial/sketch.ino`. Conserva diagram.json y las bibliotecas DHT sensor library + Adafruit Unified Sensor.
3. Elimina de Wokwi secrets.h (no se usa ni se necesitan credenciales). Inicia la simulación. Ajusta temperatura y humedad en el DHT22 y copia una línea `WOKWI_JSON {...}` que aparezca en el monitor serial.
4. Desde la carpeta del repositorio ejecuta `py scripts/relay_wokwi.py`. Este programa se autentica en FastAPI local con la clave de .env y obtiene un JWT de ESP32-001; pega la línea del monitor del simulador en el prompt.
5. Confirma HTTP 201, ID de lectura y los valores devueltos. Actualiza React y consulta MySQL para comparar.
6. Toma una captura del monitor Wokwi y otra de la terminal del puente con el HTTP 201; no muestres .env ni el JWT.

Arquitectura alternativa: DHT22 simulado -> monitor serial Wokwi -> puente local (copia manual) -> FastAPI JWT -> MySQL -> React. Es una alternativa de demostración con intervención manual, **no equivale a una conexión de red autónoma ESP32-FastAPI**. Los valores provienen realmente de Wokwi y se registran por la API protegida; la conexión directa mediante HTTPS del firmware original sigue disponible para entornos donde TLS funcione.
