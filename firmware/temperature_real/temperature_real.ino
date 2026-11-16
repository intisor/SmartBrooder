#include <Arduino.h>
#include <WiFi.h>
#include <HTTPClient.h>

// Use standard Serial for ESP32-S3 USB CDC (Serial0 is undefined on S3 USB variants)
#define LOG Serial
#define DS_PIN 2

const char* WIFI_NAME = "inti";
const char* WIFI_PASS = "intisor5";
const char* URL = "http://10.166.254.53:5000/api/temperature";

// Robust 1-Wire low-level routines:
// Pull low: switch to OUTPUT and write LOW
// Release high: switch to INPUT_PULLUP so external 4.7k pull-up resistor pulls the bus high
inline void busLow() {
    pinMode(DS_PIN, OUTPUT);
    digitalWrite(DS_PIN, LOW);
}

inline void busRelease() {
    pinMode(DS_PIN, INPUT_PULLUP);
}

bool dsReset() {
    busLow();
    delayMicroseconds(480);
    busRelease();
    delayMicroseconds(70);
    bool ok = (digitalRead(DS_PIN) == LOW); // Sensor presence pulse pulls line low
    delayMicroseconds(410);
    return ok;
}

void dsWriteByte(uint8_t d) {
    for (int i = 0; i < 8; i++) {
        noInterrupts();
        busLow();
        if ((d >> i) & 1) {
            delayMicroseconds(6);
            busRelease();
            interrupts();
            delayMicroseconds(64);
        } else {
            delayMicroseconds(60);
            busRelease();
            interrupts();
            delayMicroseconds(10);
        }
    }
}

uint8_t dsReadByte() {
    uint8_t d = 0;
    for (int i = 0; i < 8; i++) {
        noInterrupts();
        busLow();
        delayMicroseconds(3);
        busRelease();
        delayMicroseconds(9);
        if (digitalRead(DS_PIN)) {
            d |= (1 << i);
        }
        interrupts();
        delayMicroseconds(53);
    }
    return d;
}

bool readTemp(float& outTempC) {
    if (!dsReset()) return false;
    dsWriteByte(0xCC); // Skip ROM
    dsWriteByte(0x44); // Start temperature conversion
    delay(750);        // Wait 750ms for 12-bit conversion

    if (!dsReset()) return false;
    dsWriteByte(0xCC); // Skip ROM
    dsWriteByte(0xBE); // Read Scratchpad

    uint8_t sp[9], crc = 0;
    for (int i = 0; i < 9; i++) {
        sp[i] = dsReadByte();
        if (i < 8) {
            uint8_t b = sp[i];
            for (int j = 0; j < 8; j++) {
                uint8_t m = (crc ^ b) & 1;
                crc >>= 1;
                if (m) crc ^= 0x8C;
                b >>= 1;
            }
        }
    }

    // Verify Dallas 1-Wire 8-bit CRC
    if (crc != sp[8]) return false;

    // Convert raw 16-bit to Celsius
    int16_t raw = (sp[1] << 8) | sp[0];
    outTempC = (float)raw / 16.0f;

    // Validate sane brooding temperature range (filter out default power-on 85C value)
    return (outTempC > -40.0f && outTempC < 125.0f && outTempC != 85.0f);
}

void setup() {
    LOG.begin(115200);
    delay(1500);
    busRelease();

    LOG.println("\n=== PoultryGuard Live Sensor Node (GPIO 2) ===");
    WiFi.mode(WIFI_STA);
    WiFi.begin(WIFI_NAME, WIFI_PASS);
    LOG.print("Connecting to Wi-Fi 'inti'...");
    for (int i = 0; i < 20 && WiFi.status() != WL_CONNECTED; i++) {
        delay(500);
        LOG.print(".");
    }
    if (WiFi.status() == WL_CONNECTED) {
        LOG.println("\n[Wi-Fi Connected!] Local IP: " + WiFi.localIP().toString());
    } else {
        LOG.println("\n[Wi-Fi Offline] Running in local serial output mode.");
    }
}

void loop() {
    float tempC = 0.0f;
    if (readTemp(tempC)) {
        LOG.printf(">> [GPIO 2] REAL TEMP: %.2f °C", tempC);
        if (WiFi.status() == WL_CONNECTED) {
            WiFiClient c;
            HTTPClient h;
            if (h.begin(c, URL)) {
                h.setConnectTimeout(4000);
                h.addHeader("Content-Type", "application/json");
                int code = h.POST("{\"temperature_c\":" + String(tempC, 2) + ",\"source\":\"sensor\"}");
                LOG.printf(" | Flask POST -> HTTP %d", code);
                h.end();
            }
        }
        LOG.println();
    } else {
        LOG.println("[WARN] Sensor read failed on GPIO 2 - check breadboard resistor & wire contact.");
    }
    delay(1500); // 1.5s loop
}
