// Projet 2 — Serre DHT22 + pompe → ThingsBoard (MQTT + RPC)
// Format serie : #humidite, temperature  (ex. #55, 28.0)

#define MQTT_MAX_PACKET_SIZE 512

#include <WiFi.h>
#include <PubSubClient.h>
#include <DHTesp.h>
#include <ArduinoJson.h>

#if __has_include("secrets.h")
#include "secrets.h"
#else
#define TB_HOST "eu.thingsboard.cloud"
#define TB_PORT 1883
#define TB_ACCESS_TOKEN "REMPLACER_PAR_VOTRE_TOKEN"
#endif

#ifndef DEVICE_LATITUDE
#define DEVICE_LATITUDE 14.6928f
#endif
#ifndef DEVICE_LONGITUDE
#define DEVICE_LONGITUDE -17.4467f
#endif

const char* WIFI_SSID = "Wokwi-GUEST";
const char* WIFI_PASS = "";

const int DHT_PIN = 18;
const int PUMP_PIN = 26;
const unsigned long TELEMETRY_INTERVAL_MS = 10000;

DHTesp dhtSensor;
WiFiClient wifiClient;
PubSubClient mqttClient(wifiClient);

bool pumpOn = false;
bool manualMode = false;
unsigned long lastTelemetry = 0;

void connectWiFi() {
  Serial.print("Wi-Fi");
  WiFi.mode(WIFI_STA);
  WiFi.setSleep(false);
  WiFi.disconnect(true);
  delay(100);
  WiFi.begin(WIFI_SSID, WIFI_PASS);

  int attempts = 0;
  while (WiFi.status() != WL_CONNECTED && attempts < 40) {
    delay(250);
    Serial.print(".");
    attempts++;
  }

  if (WiFi.status() == WL_CONNECTED) {
    Serial.println(" OK");
    return;
  }

  Serial.println(" ECHEC — relancez la simulation Wokwi");
}

bool connectMQTT() {
  if (!WiFi.isConnected()) {
    return false;
  }

  mqttClient.setServer(TB_HOST, TB_PORT);
  mqttClient.setBufferSize(512);

  Serial.print("MQTT");
  if (mqttClient.connect("esp32-serre", TB_ACCESS_TOKEN, nullptr)) {
    mqttClient.subscribe("v1/devices/me/rpc/request/+");
    Serial.println(" OK");
    return true;
  }

  Serial.printf(" rc=%d\n", mqttClient.state());
  return false;
}

void setPump(bool on) {
  pumpOn = on;
  digitalWrite(PUMP_PIN, on ? HIGH : LOW);
  Serial.printf("Pompe %s\n", on ? "ON" : "OFF");
}

void sendRpcResponse(const char* requestId, JsonDocument& response) {
  char buffer[128];
  size_t len = serializeJson(response, buffer);
  char topic[64];
  snprintf(topic, sizeof(topic), "v1/devices/me/rpc/response/%s", requestId);
  mqttClient.publish(topic, buffer, len);
}

void processRpc(const char* requestId, JsonDocument& doc) {
  const char* method = doc["method"] | "";
  JsonVariant params = doc["params"];
  StaticJsonDocument<128> response;

  if (strcmp(method, "setPumpState") == 0) {
    manualMode = true;
    setPump(params.as<bool>());
    response["pumpState"] = pumpOn;
    response["manualMode"] = true;
  } else if (strcmp(method, "applyAutoState") == 0) {
    if (!manualMode) {
      setPump(params.as<bool>());
    }
    response["pumpState"] = pumpOn;
    response["manualMode"] = manualMode;
  } else if (strcmp(method, "getPumpState") == 0) {
    response["pumpState"] = pumpOn;
    response["manualMode"] = manualMode;
  } else if (strcmp(method, "setAutoMode") == 0) {
    manualMode = false;
    response["manualMode"] = false;
  } else if (strcmp(method, "setAgentAuto") == 0) {
    manualMode = !params.as<bool>();
    response["manualMode"] = manualMode;
    response["pumpState"] = pumpOn;
  } else {
    response["error"] = "methode inconnue";
  }
  sendRpcResponse(requestId, response);
}

void mqttCallback(char* topic, byte* payload, unsigned int length) {
  const char* prefix = "v1/devices/me/rpc/request/";
  size_t prefixLen = strlen(prefix);
  if (strncmp(topic, prefix, prefixLen) != 0) {
    return;
  }

  const char* requestId = topic + prefixLen;
  StaticJsonDocument<256> doc;
  if (deserializeJson(doc, payload, length)) {
    return;
  }
  processRpc(requestId, doc);
}

void publishTelemetry(float humidity, float temperature) {
  StaticJsonDocument<256> doc;
  doc["temperature"] = temperature;
  doc["humidity"] = humidity;
  doc["pumpState"] = pumpOn;
  doc["manualMode"] = manualMode;
  doc["latitude"] = DEVICE_LATITUDE;
  doc["longitude"] = DEVICE_LONGITUDE;
  char buffer[256];
  size_t len = serializeJson(doc, buffer);
  mqttClient.publish("v1/devices/me/telemetry", buffer, len);
  Serial.printf("#%.0f, %.1f\n", humidity, temperature);
}

void setup() {
  Serial.begin(115200);
  delay(100);

  pinMode(PUMP_PIN, OUTPUT);
  setPump(false);

  connectWiFi();
  dhtSensor.setup(DHT_PIN, DHTesp::DHT22);

  mqttClient.setCallback(mqttCallback);
  connectMQTT();
}

void loop() {
  if (WiFi.status() != WL_CONNECTED) {
    connectWiFi();
  }

  if (!mqttClient.connected()) {
    mqttClient.setCallback(mqttCallback);
    connectMQTT();
    delay(2000);
    return;
  }

  mqttClient.loop();

  unsigned long now = millis();
  if (now - lastTelemetry < TELEMETRY_INTERVAL_MS) {
    return;
  }
  lastTelemetry = now;

  TempAndHumidity data = dhtSensor.getTempAndHumidity();
  if (isnan(data.temperature) || isnan(data.humidity)) {
    Serial.println("DHT22: erreur lecture");
    return;
  }
  publishTelemetry(data.humidity, data.temperature);
}
