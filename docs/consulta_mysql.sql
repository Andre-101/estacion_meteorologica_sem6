SELECT id, sensor_id, fecha AS fecha_utc, temperatura, humedad
FROM datos_sensores
ORDER BY fecha DESC, id DESC
LIMIT 10;

SELECT sensor_id, DATE(DATE_SUB(fecha, INTERVAL 5 HOUR)) AS dia_cot,
       ROUND(AVG(temperatura), 2) AS temperatura_media,
       ROUND(AVG(humedad), 2) AS humedad_media, COUNT(*) AS cantidad
FROM datos_sensores
GROUP BY sensor_id, dia_cot
ORDER BY dia_cot;
