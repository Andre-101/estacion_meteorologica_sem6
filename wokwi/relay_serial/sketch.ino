// Wokwi free: real DHT22 readings over the simulated serial monitor.
// The local Python relay performs authenticated HTTP requests to FastAPI.
#include <DHT.h>
DHT dht(15, DHT22);

void setup() {
  Serial.begin(115200);
  dht.begin();
  Serial.println("Wokwi relay serial | ESP32-001");
}

void loop() {
  float t = dht.readTemperature();
  float h = dht.readHumidity();
  if (isnan(t) || isnan(h)) {
    Serial.println("Error DHT22");
  } else {
    Serial.printf("WOKWI_JSON {\"sensor_id\":\"ESP32-001\",\"temperatura\":%.1f,\"humedad\":%.1f}\n", t, h);
  }
  delay(5000);
}
