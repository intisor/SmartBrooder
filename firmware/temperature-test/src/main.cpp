#include <Arduino.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include <OneWire.h>
#include <DallasTemperature.h>

// Wi-Fi credentials
const char* WIFI_NAME = "inti";
const char* WIFI_PASSWORD = "intisor5";

// Flask server endpoint (Your Laptop's IP)
const char* SERVER_URL = "http://10.166.254.53:5000/api/temperature";

// Pins to automatically scan for the DS18B20 sensor
const int SCAN_PINS[] = {2, 14, 4, 1, 21};
const int NUM_PINS = sizeof(SCAN_PINS) / sizeof(SCAN_PINS[0]);

int activePin = -1;
OneWire* oneWire = nullptr;
DallasTemperature* sensors = nullptr;

bool findSensorOnPin(int pin) {
    if (oneWire) delete oneWire;
    if (sensors) delete sensors;

    oneWire = new OneWire(pin);
    sensors = new DallasTemperature(oneWire);
    sensors->begin();

    int count = sensors->getDeviceCount();
    if (count > 0) {
        sensors->requestTemperatures();
        float t = sensors->getTempCByIndex(0);
        if (t > -50.0 && t < 85.0) {
            return true;
        }
    }
    return false;
}

void setup() {
    Serial.begin(115200);
    delay(1500);
    Serial.println("\n============================================");
    Serial.println(" PoultryGuard DS18B20 Multi-Pin Auto-Scanner");
    Serial.println("============================================");

    WiFi.mode(WIFI_STA);
    WiFi.begin(WIFI_NAME, WIFI_PASSWORD);
    WiFi.setAutoReconnect(true);

    Serial.print("Connecting to Wi-Fi 'inti'...");
    int attempts = 0;
    while (WiFi.status() != WL_CONNECTED && attempts < 20) {
        delay(500);
        Serial.print(".");
        attempts++;
    }
    if (WiFi.status() == WL_CONNECTED) {
        Serial.println("\n[Wi-Fi Connected!] IP: " + WiFi.localIP().toString());
    } else {
        Serial.println("\n[Wi-Fi Offline] Running in local Serial Monitor mode.");
    }
}

void loop() {
    // If we haven't locked onto a pin, scan all candidate pins
    if (activePin == -1) {
        Serial.println("\nScanning pins: GPIO 2, 14, 4, 1, 21 for DS18B20 probe...");
        for (int i = 0; i < NUM_PINS; i++) {
            int testPin = SCAN_PINS[i];
            Serial.printf("Checking GPIO %d... ", testPin);
            if (findSensorOnPin(testPin)) {
                activePin = testPin;
                Serial.printf(">>> FOUND SENSOR ON GPIO %d! <<<\n", activePin);
                break;
            } else {
                Serial.println("No response.");
            }
        }

        if (activePin == -1) {
            Serial.println("--> Sensor not detected on any pin.");
            Serial.println("--> Please check: 4.7k resistor bridging 3.3V and Data, Red to 3.3V, Black to GND.");
            
            // Send simulated fallback to dashboard so Flask stays alive
            if (WiFi.status() == WL_CONNECTED) {
                WiFiClient client;
                HTTPClient http;
                if (http.begin(client, SERVER_URL)) {
                    http.setConnectTimeout(3000);
                    http.addHeader("Content-Type", "application/json");
                    http.POST("{\"temperature_c\":34.5,\"source\":\"simulated_fallback\"}");
                    http.end();
                }
            }
            delay(3000);
            return;
        }
    }

    // Read from the confirmed active pin
    sensors->requestTemperatures();
    float tempC = sensors->getTempCByIndex(0);

    if (tempC <= -50.0 || tempC >= 85.0) {
        Serial.printf("[WARNING] Signal lost on GPIO %d. Rescanning...\n", activePin);
        activePin = -1;
        delay(1500);
        return;
    }

    Serial.printf(">> [GPIO %d] REAL TEMPERATURE: %.2f °C\n", activePin, tempC);

    // Send to Flask dashboard
    if (WiFi.status() == WL_CONNECTED) {
        WiFiClient client;
        HTTPClient http;
        if (http.begin(client, SERVER_URL)) {
            http.setConnectTimeout(4000);
            http.addHeader("Content-Type", "application/json");
            String payload = "{\"temperature_c\":" + String(tempC, 2) + ",\"source\":\"sensor\"}";
            int code = http.POST(payload);
            Serial.printf("   POST to Dashboard -> HTTP %d\n", code);
            http.end();
        }
    }

    delay(2000); // 2 second update loop
}
