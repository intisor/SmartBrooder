#include <Arduino.h>
#include <WiFi.h>
#include <HTTPClient.h>
#include <>

// Wi-Fi credentials
const char* WIFI_NAME = "inti";
const char* WIFI_PASSWORD = "intisor5";

// Flask server endpoint (Your Laptop's IP)
const char* SERVER_URL = "http://10.166.254.53:5000/api/temperature";

// DS18B20 connected to GPIO 4
const int ONE_WIRE_PIN = 2;

// 1-Wire Low-Level Bit-Bang Routines (No external libraries required!)
void oneWireReset() {
    pinMode(ONE_WIRE_PIN, OUTPUT);
    digitalWrite(ONE_WIRE_PIN, LOW);
    delayMicroseconds(480);
    pinMode(ONE_WIRE_PIN, INPUT_PULLUP);
    delayMicroseconds(70);
    // read presence
    delayMicroseconds(410);
}

void oneWireWriteByte(uint8_t byte) {
    for (int i = 0; i < 8; i++) {
        pinMode(ONE_WIRE_PIN, OUTPUT);
        digitalWrite(ONE_WIRE_PIN, LOW);
        if (byte & (1 << i)) {
            delayMicroseconds(6);
            pinMode(ONE_WIRE_PIN, INPUT_PULLUP);
            delayMicroseconds(64);
        } else {
            delayMicroseconds(60);
            pinMode(ONE_WIRE_PIN, INPUT_PULLUP);
            delayMicroseconds(10);
        }
    }
}

uint8_t oneWireReadByte() {
    uint8_t result = 0;
    for (int i = 0; i < 8; i++) {
        pinMode(ONE_WIRE_PIN, OUTPUT);
        digitalWrite(ONE_WIRE_PIN, LOW);
        delayMicroseconds(6);
        pinMode(ONE_WIRE_PIN, INPUT_PULLUP);
        delayMicroseconds(9);
        if (digitalRead(ONE_WIRE_PIN)) {
            result |= (1 << i);
        }
        delayMicroseconds(55);
    }
    return result;
}

float readDS18B20() {
    oneWireReset();
    oneWireWriteByte(0xCC); // Skip ROM
    oneWireWriteByte(0x44); // Convert Temperature
    delay(750);             // 12-bit conversion delay

    oneWireReset();
    oneWireWriteByte(0xCC); // Skip ROM
    oneWireWriteByte(0xBE); // Read Scratchpad

    uint8_t tempLSB = oneWireReadByte();
    uint8_t tempMSB = oneWireReadByte();

    // Reconstruct raw 16-bit temperature
    int16_t raw = (tempMSB << 8) | tempLSB;
    if (raw == -1 || raw == 0xFFFF) {
        return -127.0; // Disconnected or pull-up missing
    }
    return (float)raw / 16.0;
}

void setup() {
    Serial.begin(115200);
    delay(1000);
    Serial.println("\n[PoultryGuard] Real DS18B20 Temperature Node starting...");

    pinMode(ONE_WIRE_PIN, INPUT_PULLUP);

    WiFi.mode(WIFI_STA);
    WiFi.begin(WIFI_NAME, WIFI_PASSWORD);
    WiFi.setAutoReconnect(true);

    Serial.print("Connecting to Wi-Fi 'inti'...");
    while (WiFi.status() != WL_CONNECTED) {
        delay(500);
        Serial.print(".");
    }
    Serial.println("\nConnected! IP Address: " + WiFi.localIP().toString());
}

void loop() {
    if (WiFi.status() != WL_CONNECTED) {
        Serial.println("Waiting for Wi-Fi reconnect...");
        delay(2000);
        return;
    }

    float tempC = readDS18B20();

    if (tempC <= -100.0) {
        Serial.println("WARNING: DS18B20 sensor not detected on GPIO 4. Check pull-up resistor and wiring.");
    } else {
        Serial.printf(">> REAL TEMPERATURE: %.2f °C\n", tempC);
    }

    // Send to Flask dashboard
    WiFiClient client;
    HTTPClient http;

    if (http.begin(client, SERVER_URL)) {
        http.setConnectTimeout(5000);
        http.setTimeout(5000);
        http.addHeader("Content-Type", "application/json");

        String payload;
        if (tempC > -100.0) {
            payload = "{\"temperature_c\":" + String(tempC, 2) + ",\"source\":\"ds18b20\"}";
        } else {
            // Fallback if sensor pin is loose
            payload = "{\"temperature_c\":34.5,\"source\":\"simulated_fallback\"}";
        }

        int httpCode = http.POST(payload);
        Serial.printf("POST to Dashboard -> HTTP Code: %d\n", httpCode);
        http.end();
    }

    delay(3000); // Send reading every 3 seconds
}
