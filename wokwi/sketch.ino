#include <WiFi.h>
#include <HTTPClient.h>
#include <WiFiClientSecure.h>
#include <time.h>
#include "certs.h"
#include <ArduinoJson.h>
#include <DHT.h>
#include "secrets.h"

static constexpr uint8_t DHT_PIN = 15;
static constexpr unsigned long SEND_INTERVAL_MS = 10000;
DHT dht(DHT_PIN, DHT22);
String token;
unsigned long tokenAt = 0;
unsigned long tokenValidityMs = 0;

bool beginRequest(HTTPClient &http, WiFiClient &plain, WiFiClientSecure &secure, const char *path) {
  String url = String(API_URL) + path;
  if (url.startsWith("https://")) {
    if (time(nullptr) < 1700000000) {
      configTime(0, 0, "pool.ntp.org", "time.google.com");
      unsigned long start = millis();
      while (time(nullptr) < 1700000000 && millis() - start < 20000) delay(250);
      if (time(nullptr) < 1700000000) {
        Serial.println("NTP no disponible; no se enviaran credenciales sin verificar TLS");
        return false;
      }
    }
    secure.setCACert(ROOT_CAS);
    return http.begin(secure, url);
  }
  // Solo para gateway privado o una LAN de confianza.
  return http.begin(plain, url);
}

void connectWiFi() {
  if (WiFi.status() == WL_CONNECTED) return;
  if (WiFi.status() != WL_CONNECTED) WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  unsigned long started = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - started < 15000) {
    delay(400);
    Serial.print(".");
  }
  Serial.println(WiFi.status() == WL_CONNECTED ? "\nWiFi conectado" : "\nWiFi no disponible");
}

bool authenticate() {
  WiFiClient transport;
  WiFiClientSecure secure;
  HTTPClient http;
  http.setTimeout(12000);
  http.setConnectTimeout(12000);
  if (!beginRequest(http, transport, secure, "/api/auth/token")) return false;
  http.addHeader("Content-Type", "application/json");
  JsonDocument json;
  json["sensor_id"] = SENSOR_ID;
  json["clave"] = SENSOR_KEY;
  String payload;
  serializeJson(json, payload);
  int status = http.POST(payload);
  bool ok = false;
  if (status == 200) {
    JsonDocument result;
    if (!deserializeJson(result, http.getString())) {
      token = result["access_token"].as<String>();
      const unsigned long expires = result["expires_in"] | 3600UL;
      tokenValidityMs = (expires > 60 ? expires - 60 : expires) * 1000UL;
      tokenAt = millis();
      ok = token.length() > 0;
    }
  }
  Serial.printf("POST /api/auth/token -> %d\n", status);
  http.end();
  return ok;
}

void sendReading(float t, float h) {
  if (token.isEmpty() || millis() - tokenAt >= tokenValidityMs) {
    token = "";
    if (!authenticate()) return;
  }
  WiFiClient transport;
  WiFiClientSecure secure;
  HTTPClient http;
  http.setTimeout(12000);
  http.setConnectTimeout(12000);
  if (!beginRequest(http, transport, secure, "/api/lecturas")) return;
  http.addHeader("Content-Type", "application/json");
  http.addHeader("Authorization", "Bearer " + token);
  JsonDocument json;
  json["sensor_id"] = SENSOR_ID;
  json["temperatura"] = t;
  json["humedad"] = h;
  String payload;
  serializeJson(json, payload);
  int status = http.POST(payload);
  Serial.printf("T=%.1f C | H=%.1f %% | POST /api/lecturas -> %d\n", t, h, status);
  if (status == 201) Serial.println(http.getString());
  if (status == 401) token = "";
  http.end();
}

void setup() {
  Serial.begin(115200);
  dht.begin();
  WiFi.mode(WIFI_STA);
  connectWiFi();
}

void loop() {
  connectWiFi();
  if (WiFi.status() == WL_CONNECTED) {
    float t = dht.readTemperature();
    float h = dht.readHumidity();
    if (isnan(t) || isnan(h)) Serial.println("Error de lectura DHT22");
    else sendReading(t, h);
  }
  delay(SEND_INTERVAL_MS);
}
