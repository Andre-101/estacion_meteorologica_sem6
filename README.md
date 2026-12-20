# CSE6011 · Estación meteorológica — SEM6

Dashboard de consulta pública de temperatura y humedad; ESP32/DHT22 → FastAPI → MySQL → React. API de escritura protegida por JWT de dispositivo. Es una aplicación académica para ejecución local.

## 1. Iniciar en Windows (Docker Desktop activo)

```powershell
git clone https://github.com/Andre-101/estacion_meteorologica_sem6.git
cd estacion_meteorologica_sem6
powershell -ExecutionPolicy Bypass -File .\arrancar.ps1
docker compose ps
```

El script genera claves aleatorias en `.env` y un `wokwi/secrets.h` local. No se publican estos archivos. En otro sistema, copie `.env.example` a `.env`, sustituya todos los marcadores por claves aleatorias (JWT mínimo 32 caracteres; sensores mínimo 16) y ejecute `docker compose up -d --build`.

- Dashboard: http://localhost:5173
- API / Swagger: http://localhost:8000/docs
- Seleccione ESP32-001 o ESP32-002. Se muestran registros almacenados, no valores incrustados.

Para poblar los gráficos y verificar los endpoints antes de la prueba física:

```powershell
py scripts/pruebas.py --seed
```

El script crea 48 **lecturas de prueba sintéticas** por la API autenticada, además de una prueba de escritura/actualización. No deben presentarse como mediciones físicas ni de Wokwi. Si ya hay datos, ejecute sin `--seed`. Los resultados quedan en `evidencias/resultado_api.json`, excluido de Git. Actualice el dashboard.

## 2. ESP32 / Wokwi

**Proyecto Wokwi:** https://wokwi.com/projects/483962472810873857. El enlace contiene el circuito y el firmware; para ejecutarlo contra una instalación propia, configure una URL HTTPS temporal y la clave de su sensor en una copia de trabajo privada/no publicada. La URL del túnel de la demostración expirará y no es un despliegue permanente. Nunca guarde una clave funcional en el proyecto público.

Firmware, diagrama y librerías en `wokwi/`. ESP32 DevKit + DHT22: VCC 3,3 V, GND, DATA GPIO15. Si se usa DHT22 sin módulo, agregue una resistencia pull-up de 4,7–10 kΩ de DATA a VCC.

**Wokwi gratuito (ruta HTTPS validada el 20/12/2026)**: con Docker Compose activo, abra otra terminal PowerShell:

```powershell
ssh -o ServerAliveInterval=30 -o ExitOnForwardFailure=yes -R 80:127.0.0.1:8000 nokey@localhost.run
```

Compruebe la huella SSH oficial antes de aceptar la primera conexión: [localhost.run / Security](https://localhost.run/docs/security). Copie la URL HTTPS temporal `https://....app.lhr.life` que imprime la terminal (sin barra final) a `API_URL` en su `secrets.h` local. Compruebe que la URL raíz responde antes de simular. Copie `sketch.ino`, `diagram.json`, `libraries.txt`, `certs.h` y `secrets.h` al proyecto Wokwi **sin compartirlo públicamente**. El ESP32 sincroniza NTP y verifica el certificado TLS con las CA públicas, incluyendo Amazon Root CA 1 y Starfield Services Root CA G2. No desactive la verificación TLS.

Inicie la simulación y observe el GET 200, autenticación POST 200 y lecturas POST 201. Cambie los valores del DHT22 si desea observar cambios. Mantenga la terminal abierta solo durante la prueba; cierre el túnel después. La URL rota y el plan gratuito puede limitar el tráfico. Toda persona que conozca la URL puede consultar las lecturas públicas; las escrituras requieren JWT. Use solo datos académicos y claves de prueba. Consulte la [documentación oficial](https://localhost.run/docs/).

**Wokwi Private IoT Gateway**: copie los archivos a un proyecto ESP32 en el navegador, incluyendo `certs.h` y `secrets.h` generado localmente; mantenga el proyecto privado. Active el gateway privado y use `http://host.wokwi.internal:8000`. La opción está disponible en planes de pago de Wokwi: [documentación](https://docs.wokwi.com/guides/esp32-wifi#the-private-gateway). No publique los secretos. Inicie la simulación, cambie temperatura/humedad y observe los POST HTTP 201 y el ID devuelto.

**Alternativa física**: conecte el sensor y el ESP32 a una red de confianza. Ejecute `powershell -ExecutionPolicy Bypass -File .\arrancar.ps1 -Lan`. En `wokwi/secrets.h` reemplace WIFI_SSID, WIFI_PASSWORD y API_URL (por ejemplo `http://IP-LAN-DEL-PC:8000`). En Arduino IDE cree un sketch con `sketch.ino`, `certs.h` y `secrets.h`, instale las bibliotecas indicadas y cargue a la placa. Permita el puerto 8000 solo en su red privada si el firewall lo solicita. No exponga este entorno HTTP a Internet: en producción se requieren TLS, gestión de secretos y controles adicionales.

Cada 10 segundos se toma una lectura. El dispositivo obtiene un JWT de 3600 s, lo renueva antes de caducar y agrega Authorization a cada POST. El backend asigna la fecha UTC cuando el firmware no suministra una fecha. Las tarjetas del dashboard se actualizan cada 30 segundos o al pulsar Actualizar.

**Diagnóstico de TLS:** en la prueba, Cloudflare Quick Tunnel y www.cloudflare.com fallaron desde Wokwi con TLS -29312 / EOF, mientras Google respondió 204. Cambiar QUIC por HTTP/2 en cloudflared no resolvió esa conexión del cliente. localhost.run inicialmente falló con X.509 -9984; se añadieron las CA Amazon Root CA 1 y Starfield G2 al conjunto de confianza. Después se verificó HTTP 200 y HTTP 201 con persistencia MySQL (identificadores 50–59) y visualización React (registro 59). No se confirmó la causa interna del fallo de Cloudflare. Si el servicio temporal limita las solicitudes, detenga la simulación y conserve los registros locales. Como alternativa manual no equivalente a la conexión directa, existe el [puente serial local](docs/wokwi_relay.md).

## 3. Contrato de la API

Las consultas de lectura no envían JWT ni apikey. Solo exponen lecturas e identificadores descriptivos.

| Método y ruta | Parámetros / cuerpo | Autorización |
|---|---|---|
| GET /api/sensores | — | Pública |
| GET /api/lecturas/ultima | sensor_id | Pública; null si no hay datos |
| GET /api/lecturas | sensor_id, fecha_inicio, fecha_fin, page, page_size, orden | Pública |
| GET /api/lecturas/promedios | sensor_id, fecha_inicio, fecha_fin | Pública |
| POST /api/auth/token | sensor_id, clave | Clave del dispositivo |
| POST /api/lecturas | sensor_id, temperatura, humedad; fecha ISO 8601 opcional con zona | JWT, permiso lecturas:crear |
| PUT /api/lecturas/{id} | temperatura, humedad | JWT, permiso lecturas:actualizar y propiedad del registro |

Rango de fechas opcional YYYY-MM-DD, inclusivo en ambos extremos, día de Colombia (UTC-5). El historial devuelve `{items,total,page,page_size}`; page empieza en 1, page_size 1–500 (10 predeterminado), orden asc o desc (desc por defecto). Promedios con día, temperatura, humedad y cantidad. MySQL almacena UTC y las interfaces presentan hora COT. Los gráficos consultan todas las páginas del periodo en orden cronológico; la tabla muestra una página de 10 registros. Las tarjetas se mantienen en la última medición sin filtrar por fechas.

## 4. Evidencias rápidas

La [validación de entrega y resultados](docs/validacion_sem6.md) resume las pruebas de API, Newman, React y Wokwi realizadas el 20 de diciembre de 2026. Las capturas se incluyen en el informe de entrega.

1. Importe `docs/SEM6.postman_collection.json` en Postman. Ejecute las tres lecturas GET sin JWT y las escrituras sin JWT (deben responder 401). Compare con el dashboard.
2. Capture el dashboard tras cargar lecturas: tarjetas, gráficos y tabla; capture los filtros ESP32-002 y un periodo sin registros.
3. En PowerShell obtenga la evidencia MySQL (muestra últimos 10 registros):

```powershell
docker compose exec -T mysql sh -c 'MYSQL_PWD="$MYSQL_PASSWORD" mysql -u"$MYSQL_USER" "$MYSQL_DATABASE" -e "SELECT id,sensor_id,fecha,temperatura,humedad FROM datos_sensores ORDER BY fecha DESC,id DESC LIMIT 10;"'
```

4. Envíe al menos una medición **real de Wokwi o ESP32** y capture el monitor serial con HTTP 201; compare el ID y valores en MySQL, Postman y React.
5. Detenga temporalmente el backend: `docker compose stop backend`. Pulse Actualizar en React (mensaje de error); reinicie con `docker compose start backend`.
6. En Chrome, F12 → herramientas de dispositivo → ancho 390 px. Capture la vista móvil. No es necesario desplegar en la nube.

## 5. Estructura y atribución

- `backend/main.py`: API FastAPI, SQL parametrizado, verificación de JWT con permisos de BD, contraseñas de dispositivos con PBKDF2 y sal, CORS.
- `frontend/src`: layout, tarjetas, gráficas Chart.js y tabla CoreUI, cliente fetch, filtros, estados, refresco.
- `wokwi/`: firmware y circuito.
- `docs/`: colección Postman, consultas MySQL y documentación.

Referencia de arquitectura: [Backend_API_EstacionMet del profesor](https://github.com/czambranouteq2026/Backend_API_EstacionMet). Se implementó de forma independiente el acceso MySQL y JWT de dispositivos, sustituyendo el acceso Supabase y la autenticación de usuarios de la referencia. No se redistribuye su código sin una licencia explícita.

Plantilla: [CoreUI Free React Admin Template](https://github.com/coreui/coreui-free-react-admin-template), licencia MIT. Se adaptó la composición de DefaultLayout, Dashboard y WidgetsDropdown (navegación, tarjetas, grilla y tabla), reemplazando contenido por mediciones y retirando las pantallas de autenticación. Véase `frontend/LICENSE-CoreUI.txt`.

Proyecto local de práctica. Conserve `.env` y el volumen MySQL entre ejecuciones. `docker compose down` detiene servicios sin borrar lecturas; **down -v elimina los datos**, úselo únicamente si desea reiniciar la BD.
