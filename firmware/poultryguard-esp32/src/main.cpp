#include <Arduino.h>
#include "esp_camera.h"
#include <WiFi.h>
#include <WiFiUdp.h>
#include <HTTPClient.h>

// Camera definitions and pin mappings
#include "board_config.h"

// ===========================================================================
// Configuration: Wi-Fi Credentials & Flask Dashboard Target
// ===========================================================================
const char *ssid = "inti";
const char *password = "intisor5";
const char *dashboard_url = "http://10.52.132.53:5000/api/temperature";
const uint16_t udp_port = 5005;

WiFiUDP udp;
bool cameraServerStarted = false;

// ===========================================================================
// DS18B20 1-Wire Pin Assignment: GPIO 2
// Dedicated GPIO pin - zero camera bus conflict
// ===========================================================================
#define DS_PIN 2

void startCameraServer();
void setupLedFlash();

// ---------------------------------------------------------------------------
// Low-Level DS18B20 1-Wire Driver
// ---------------------------------------------------------------------------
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
    bool ok = (digitalRead(DS_PIN) == LOW);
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

bool readTemp(float &outTempC) {
    if (!dsReset()) return false;
    dsWriteByte(0xCC); // Skip ROM
    dsWriteByte(0x44); // Convert temperature
    delay(750);        // 12-bit conversion delay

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

    if (crc != sp[8]) return false;

    int16_t raw = (sp[1] << 8) | sp[0];
    outTempC = (float)raw / 16.0f;
    return (outTempC > -40.0f && outTempC < 125.0f && outTempC != 85.0f);
}

// ---------------------------------------------------------------------------
// Hardware Initialization
// ---------------------------------------------------------------------------
void setup() {
    Serial.begin(115200);
    Serial.setDebugOutput(true);
    Serial.println("\n=============================================");
    Serial.println(" PoultryGuard PlatformIO ESP32-S3 Unified Node");
    Serial.println("=============================================");

    busRelease();

    camera_config_t config;
    config.ledc_channel = LEDC_CHANNEL_0;
    config.ledc_timer = LEDC_TIMER_0;
    config.pin_d0 = Y2_GPIO_NUM;
    config.pin_d1 = Y3_GPIO_NUM;
    config.pin_d2 = Y4_GPIO_NUM;
    config.pin_d3 = Y5_GPIO_NUM;
    config.pin_d4 = Y6_GPIO_NUM;
    config.pin_d5 = Y7_GPIO_NUM;
    config.pin_d6 = Y8_GPIO_NUM;
    config.pin_d7 = Y9_GPIO_NUM;
    config.pin_xclk = XCLK_GPIO_NUM;
    config.pin_pclk = PCLK_GPIO_NUM;
    config.pin_vsync = VSYNC_GPIO_NUM;
    config.pin_href = HREF_GPIO_NUM;
    config.pin_sccb_sda = SIOD_GPIO_NUM;
    config.pin_sccb_scl = SIOC_GPIO_NUM;
    config.pin_pwdn = PWDN_GPIO_NUM;
    config.pin_reset = RESET_GPIO_NUM;
    config.xclk_freq_hz = 20000000;
    config.frame_size = FRAMESIZE_VGA;     // 640x480 for real-time high-speed streaming
    config.pixel_format = PIXFORMAT_JPEG;  // for streaming
    config.grab_mode = CAMERA_GRAB_WHEN_EMPTY;
    config.fb_location = CAMERA_FB_IN_PSRAM;
    config.jpeg_quality = 12;
    config.fb_count = 1;

    if (config.pixel_format == PIXFORMAT_JPEG) {
        if (psramFound()) {
            config.jpeg_quality = 10;
            config.fb_count = 2;
            config.grab_mode = CAMERA_GRAB_LATEST;
        } else {
            config.frame_size = FRAMESIZE_SVGA;
            config.fb_location = CAMERA_FB_IN_DRAM;
        }
    }

#if defined(CAMERA_MODEL_ESP_EYE)
    pinMode(13, INPUT_PULLUP);
    pinMode(14, INPUT_PULLUP);
#endif

    // Camera initialization
    esp_err_t err = esp_camera_init(&config);
    if (err != ESP_OK) {
        Serial.printf("Camera init failed with error 0x%x\n", err);
        return;
    }

    sensor_t *s = esp_camera_sensor_get();
    if (s->id.PID == OV3660_PID) {
        s->set_vflip(s, 1);
        s->set_brightness(s, 1);
        s->set_saturation(s, -2);
    }
    if (config.pixel_format == PIXFORMAT_JPEG) {
        s->set_framesize(s, FRAMESIZE_VGA);
    }

#if defined(CAMERA_MODEL_ESP32S3_EYE)
    s->set_vflip(s, 1);
#endif

#if defined(LED_GPIO_NUM)
    setupLedFlash();
#endif

    WiFi.begin(ssid, password);
    WiFi.setSleep(false);

    Serial.print("WiFi connecting");
    int attempts = 0;
    while (WiFi.status() != WL_CONNECTED && attempts < 30) {
        delay(500);
        Serial.print(".");
        attempts++;
    }

    if (WiFi.status() == WL_CONNECTED) {
        Serial.println("\nWiFi connected!");
        startCameraServer();
        cameraServerStarted = true;
        Serial.print("Camera Stream Ready: http://");
        Serial.print(WiFi.localIP());
        Serial.println(":81/stream");
    } else {
        Serial.println("\n[WARN] WiFi 'inti' not found on 2.4GHz! Switch phone hotspot from 5GHz to 2.4GHz band.");
    }
    Serial.println("Starting real-time DS18B20 temperature loop on GPIO 2...\n");
}

// ---------------------------------------------------------------------------
// Telemetry Loop: Concurrently reads DS18B20 and POSTs/Broadcasts to Flask
// ---------------------------------------------------------------------------
void loop() {
    if (WiFi.status() == WL_CONNECTED && !cameraServerStarted) {
        Serial.println("\nWiFi connected!");
        startCameraServer();
        cameraServerStarted = true;
        Serial.print("Camera Stream Ready: http://");
        Serial.print(WiFi.localIP());
        Serial.println(":81/stream");
    }

    float tempC = 0.0f;
    if (readTemp(tempC)) {
        Serial.printf(">> [GPIO 2] REAL TEMP: %.2f °C", tempC);
        if (WiFi.status() == WL_CONNECTED) {
            String streamUrl = "http://" + WiFi.localIP().toString() + ":81/stream";
            String payload = "{\"temperature_c\":" + String(tempC, 2) + ",\"source\":\"sensor\",\"stream_url\":\"" + streamUrl + "\"}";

            // Zero-config UDP broadcast (discovers Flask regardless of laptop IP changes)
            udp.beginPacket(WiFi.broadcastIP(), udp_port);
            udp.print(payload);
            udp.endPacket();
            Serial.printf(" | UDP -> %s:%u", WiFi.broadcastIP().toString().c_str(), udp_port);

            WiFiClient client;
            HTTPClient http;
            if (http.begin(client, dashboard_url)) {
                http.setConnectTimeout(1500);
                http.setTimeout(1500);
                http.addHeader("Content-Type", "application/json");
                int code = http.POST(payload);
                Serial.printf(" | HTTP %d", code);
                http.end();
            }
        } else {
            Serial.print(" | WiFi disconnected (2.4GHz needed)");
        }
        Serial.println();
    } else {
        Serial.println("[WARN] DS18B20 sensor read failed on GPIO 2. Check wiring & 4.7k resistor.");
    }

    delay(2000); // 2-second telemetry interval
}
