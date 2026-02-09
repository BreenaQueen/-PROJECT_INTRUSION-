#include <ESP8266WiFi.h>
#include <ESP8266WebServer.h>
#include <ESP8266HTTPClient.h>

const char* ssid = "wifi name";
const char* password = "wifi password";

#define BUZZER_PIN D2
const char* esp32cam_ip = "xxx.xxx.xxx.xxx"; // ESP32-CAM IP

ESP8266WebServer server(80);

// Buzzer state
bool buzzerOn = false;
unsigned long buzzerStartTime = 0;
const unsigned long BUZZER_DURATION = 3000; // 3 seconds

void handleTrigger() {
  Serial.println("Triggered by Python!");

  // ✅ Turn on buzzer
  digitalWrite(BUZZER_PIN, HIGH);
  buzzerOn = true;
  buzzerStartTime = millis();

  // ✅ Trigger ESP32-CAM /capture endpoint
  if (WiFi.status() == WL_CONNECTED) {
    WiFiClient client;
    HTTPClient http;

    // ✅ FIXED URL
    String url = String("http://") + esp32cam_ip + "/capture";

    http.begin(client, url);
    int httpResponse = http.GET();

    if (httpResponse == 200) {
      Serial.println("✅ ESP32-CAM Capture Triggered!");
    } else {
      Serial.println("❌ Failed to trigger ESP32-CAM");
      Serial.print("HTTP Response: ");
      Serial.println(httpResponse);
    }

    http.end();
  }

  server.send(200, "text/plain", "Triggered");
}

void setup() {
  Serial.begin(115200);
  pinMode(BUZZER_PIN, OUTPUT);
  digitalWrite(BUZZER_PIN, LOW);

  WiFi.begin(ssid, password);
  Serial.print("Connecting to WiFi");
  while (WiFi.status() != WL_CONNECTED) {
    delay(500);
    Serial.print(".");
  }

  Serial.println("\n✅ NodeMCU WiFi connected!");
  Serial.print("IP Address: ");
  Serial.println(WiFi.localIP());

  server.on("/trigger", handleTrigger);
  server.begin();
  Serial.println("✅ NodeMCU HTTP Server started on port 80");
}

void loop() {
  server.handleClient();

  // Non-blocking buzzer timer
  if (buzzerOn && (millis() - buzzerStartTime >= BUZZER_DURATION)) {
    digitalWrite(BUZZER_PIN, LOW);
    buzzerOn = false;
  }
}
