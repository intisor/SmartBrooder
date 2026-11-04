#include <Arduino.h>
#include <WiFi.h>
#include <HTTPClient.h>

const char* WIFI_NAME = "WIFI_OR_ROUTER_NAME";
const char* WIFI_PASSWORD = "YOUR_PASSWORD";

const char* SERVER_URL =
    "http://10.222.26.132:5000/api/temperature";

void setup() {
    Serial.begin(115200);
    delay(1000);

    WiFi.mode(WIFI_STA);
    WiFi.begin(WIFI_NAME, WIFI_PASSWORD);
    WiFi.setAutoReconnect(true);
}

void loop() {
    if (WiFi.status() != WL_CONNECTED) {
        Serial.println("Waiting for Wi-Fi...");
        delay(2000);
        return;
    }

    WiFiClient client;
    HTTPClient http;

    if (http.begin(client, SERVER_URL)) {
        http.setConnectTimeout(5000);
        http.setTimeout(5000);
        http.addHeader("Content-Type", "application/json");

        // Test value only: no temperature sensor is connected.
        int responseCode = http.POST(
            "{\"temperature_c\":34.5,\"source\":\"simulated\"}"
        );

        Serial.print("HTTP result: ");
        Serial.println(responseCode);

        if (responseCode > 0) {
            Serial.println(http.getString());
        } else {
            Serial.println(HTTPClient::errorToString(responseCode));
        }

        http.end();
    }

    delay(5000);
}
