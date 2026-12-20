#include <WiFi.h>
#include <HTTPClient.h>
#include <WiFiClientSecure.h>
#include <ArduinoJson.h>
#include <DHT.h>
#include <time.h>
#include "certs.h"
#include "secrets.h"

// SEM6 - Direct HTTPS transport. TLS identity verification stays enabled.
static constexpr uint8_t DHT_PIN = 15;
static constexpr unsigned long SEND_INTERVAL_MS = 10000;
static constexpr int CONNECT_TIMEOUT_MS = 35000;
static constexpr int HTTP_TIMEOUT_MS = 25000;
static constexpr unsigned long TLS_TIMEOUT_S = 60;
DHT dht(DHT_PIN, DHT22);
String token;
unsigned long tokenAt = 0;
unsigned long tokenValidityMs = 0;

bool connectWiFi() {
  if (WiFi.status() == WL_CONNECTED) return true;
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  WiFi.begin(WIFI_SSID, WIFI_PASSWORD);
  unsigned long start = millis();
  while (WiFi.status() != WL_CONNECTED && millis() - start < 25000) {
    delay(400);
    Serial.print(".");
  }
  if (WiFi.status() != WL_CONNECTED) {
    Serial.println("\nWiFi no disponible");
    return false;
  }
  Serial.printf("\nWiFi conectado | IP=%s | heap=%u\n",
                WiFi.localIP().toString().c_str(), ESP.getFreeHeap());
  return true;
}

bool syncClock() {
  if (time(nullptr) >= 1700000000) return true;
  configTime(0, 0, "pool.ntp.org", "time.google.com");
  unsigned long start = millis();
  Serial.print("NTP");
  while (time(nullptr) < 1700000000 && millis() - start < 45000) {
    delay(500);
    Serial.print(".");
  }
  Serial.println();
  if (time(nullptr) < 1700000000) {
    Serial.println("NTP no disponible; TLS requiere una hora valida.");
    return false;
  }
  time_t now = time(nullptr);
  struct tm utc;
  gmtime_r(&now, &utc);
  char date[32];
  strftime(date, sizeof(date), "%Y-%m-%d %H:%M:%S UTC", &utc);
  Serial.printf("NTP sincronizado: %s\n", date);
  return true;
}

String hostOf(const String& url) {
  int start = url.indexOf("://");
  if (start < 0) return "";
  start += 3;
  int end = url.indexOf('/', start);
  String host = end < 0 ? url.substring(start) : url.substring(start, end);
  int colon = host.indexOf(':');
  if (colon >= 0) host = host.substring(0, colon);
  return host;
}

void diagnose(HTTPClient& http, WiFiClientSecure& secure, int code,
              bool https, unsigned long elapsed) {
  if (code >= 0) return;
  Serial.printf("HTTP %d: %s | %lu ms | heap=%u\n", code,
                http.errorToString(code).c_str(), elapsed, ESP.getFreeHeap());
  if (https) {
    char detail[256] = {};
    int tls = secure.lastError(detail, sizeof(detail));
    Serial.printf("TLS %d: %s\n", tls, detail);
  }
}

int request(const String& url, const char* method, const String& body,
            const String& bearerToken, String& response) {
  bool https = url.startsWith("https://");
  if (https && !syncClock()) return -100;
  String host = hostOf(url);
  IPAddress ip;
  if (host.isEmpty() || !WiFi.hostByName(host.c_str(), ip)) {
    Serial.printf("DNS fallo: %s\n", host.c_str());
    return -101;
  }
  Serial.printf("DNS %s -> %s\n", host.c_str(), ip.toString().c_str());

  WiFiClient plain;
  WiFiClientSecure secure;
  HTTPClient http;
  http.setConnectTimeout(CONNECT_TIMEOUT_MS);
  http.setTimeout(HTTP_TIMEOUT_MS);
  http.setReuse(false);
  bool started;
  if (https) {
    secure.setCACert(ROOT_CAS);
    secure.setHandshakeTimeout(TLS_TIMEOUT_S);
    // Connect by hostname, not the resolved IP: required for SNI/hostname checking.
    started = http.begin(secure, url);
  } else {
    // Only for trusted local networks or a private gateway.
    started = http.begin(plain, url);
  }
  if (!started) return -102;
  if (String(method) == "POST") http.addHeader("Content-Type", "application/json");
  if (!bearerToken.isEmpty()) http.addHeader("Authorization", "Bearer " + bearerToken);
  unsigned long start = millis();
  int status = String(method) == "GET" ? http.GET() : http.POST(body);
  unsigned long elapsed = millis() - start;
  if (status > 0) response = http.getString();
  else diagnose(http, secure, status, https, elapsed);
  Serial.printf("%s %s -> %d (%lu ms)\n", method, host.c_str(), status, elapsed);
  http.end();
  secure.stop();
  return status;
}

int postWithRetry(const char* path, const String& body, const String& auth, String& result) {
  int status = -1;
  for (int attempt=1; attempt<=3; ++attempt) {
    Serial.printf("Solicitud %s, intento %d/3\n", path, attempt);
    result = "";
    status = request(String(API_URL) + path, "POST", body, auth, result);
    // HTTPClient -1 is a connection-open failure, before sending the request.
    // Do not automatically retry other negative errors that could hide a saved POST.
    if (status != -1 || attempt == 3) break;
    delay((unsigned long)attempt * 2500);
  }
  return status;
}

bool authenticate() {
  JsonDocument doc;
  doc["sensor_id"] = SENSOR_ID;
  doc["clave"] = SENSOR_KEY;
  String payload, response;
  serializeJson(doc, payload);
  int code = postWithRetry("/api/auth/token", payload, "", response);
  Serial.printf("POST /api/auth/token -> %d\n", code);
  if (code != 200) return false;
  JsonDocument result;
  if (deserializeJson(result, response)) return false;
  token = result["access_token"].as<String>();
  unsigned long expires = result["expires_in"] | 3600UL;
  tokenValidityMs = (expires > 60 ? expires - 60 : expires) * 1000UL;
  tokenAt = millis();
  return !token.isEmpty();
}

void sendReading(float t, float h) {
  if (token.isEmpty() || millis() - tokenAt >= tokenValidityMs) {
    token = "";
    if (!authenticate()) return;
  }
  JsonDocument doc;
  doc["sensor_id"] = SENSOR_ID;
  doc["temperatura"] = t;
  doc["humedad"] = h;
  String payload, response;
  serializeJson(doc, payload);
  int code = postWithRetry("/api/lecturas", payload, token, response);
  Serial.printf("T=%.1f C | H=%.1f %% | POST /api/lecturas -> %d\n", t, h, code);
  if (code == 201) Serial.println(response);
  if (code == 401) token = "";
}

// As in SEM4, allocate a separate 16 KiB stack for network/TLS work.
void networkTask(void*) {
  bool probed = false;
  for (;;) {
    if (connectWiFi()) {
      if (!probed) {
        probed = true;
        String response;
        Serial.println("Prueba GET / sin credenciales:");
        int code = request(String(API_URL) + "/", "GET", "", "", response);
        if (code >= 200 && code < 300) Serial.println("Backend HTTPS alcanzable");
        else if (String(API_URL).startsWith("https://")) {
          Serial.println("Control TLS publico Google, sin secretos:");
          String ignored;
          request("https://www.google.com/generate_204", "GET", "", "", ignored);
        }
      }
      float t = dht.readTemperature();
      float h = dht.readHumidity();
      if (isnan(t) || isnan(h)) Serial.println("Error DHT22");
      else sendReading(t, h);
    }
    delay(SEND_INTERVAL_MS);
  }
}

void setup() {
  Serial.begin(115200);
  Serial.println("SEM6 TLS v2 | verificacion CA activa");
  dht.begin();
  delay(2000);
  if (xTaskCreate(networkTask, "tls_network", 16384, nullptr, 1, nullptr) != pdPASS) {
    Serial.println("No se pudo crear la tarea TLS");
  }
}

void loop() { delay(1000); }
