#include <Arduino.h>
#include "esp_camera.h"
#include <WiFi.h>
#include <WiFiMulti.h>
#include <WiFiUdp.h>
#include <HTTPClient.h>
#include <WebSocketsClient.h>

// Camera definitions and pin mappings
#include "board_config.h"

// ===========================================================================
// Configuration: Wi-Fi Credentials & Cloud WebSocket Target
// ===========================================================================
const char *ssid = "inti";
const char *password = "intisor5";

// Cloudflare Tunnel WebSocket target (works from anywhere on the internet)
const char *ws_host = "poultry.intitech.dev";
const uint16_t ws_port = 443;
const char *ws_path = "/ws/esp32?token=poultryguard-token-2026";

const uint16_t udp_port = 5005;

WiFiMulti wifiMulti;
WiFiUDP udp;
WebSocketsClient webSocket;
bool wsConnected = false;
bool cameraReady = false;
bool cameraServerStarted = false;

// Shared thread-safe temperature state between Core 0 and Core 1
SemaphoreHandle_t tempMutex = NULL;
volatile float sharedTempC = 0.0f;
volatile bool sharedTempConnected = false;
TaskHandle_t tempTaskHandle = NULL;

// ===========================================================================
// DS18B20 1-Wire Pin Assignment: GPIO 2
// Dedicated GPIO pin - zero camera bus conflict
// ===========================================================================
#define DS_PIN 2

void startCameraServer();
void setupLedFlash();

// ---------------------------------------------------------------------------
// Low-Level DS18B20 1-Wire Driver (Hardware Open-Drain + Auto-Scan)
// ---------------------------------------------------------------------------
int dsPin = DS_PIN;
const int SCAN_PINS[] = {2, 14, 1, 21, 47, 48};
const int NUM_SCAN_PINS = sizeof(SCAN_PINS) / sizeof(SCAN_PINS[0]);

inline void initBusPin(int pin) {
    dsPin = pin;
    pinMode(dsPin, OUTPUT_OPEN_DRAIN);
    digitalWrite(dsPin, HIGH);
}

inline void busLow() {
    digitalWrite(dsPin, LOW);
}

inline void busRelease() {
    digitalWrite(dsPin, HIGH);
}

bool dsReset() {
    busLow();
    delayMicroseconds(480);
    busRelease();
    delayMicroseconds(70);
    bool ok = (digitalRead(dsPin) == LOW);
    delayMicroseconds(410);
    return ok;
}

void dsWriteByte(uint8_t d) {
    for (int i = 0; i < 8; i++) {
        noInterrupts();
        busLow();
        if ((d >> i) & 1) {
            delayMicroseconds(3);
            busRelease();
            interrupts();
            delayMicroseconds(60);
        } else {
            delayMicroseconds(60);
            busRelease();
            interrupts();
            delayMicroseconds(5);
        }
    }
}

uint8_t dsReadByte() {
    uint8_t d = 0;
    for (int i = 0; i < 8; i++) {
        noInterrupts();
        busLow();
        delayMicroseconds(2);
        busRelease();
        delayMicroseconds(10);
        if (digitalRead(dsPin)) {
            d |= (1 << i);
        }
        interrupts();
        delayMicroseconds(50);
    }
    return d;
}

bool readTempOnCurrentPin(float &outTempC) {
    if (!dsReset()) return false;
    dsWriteByte(0xCC); // Skip ROM
    dsWriteByte(0x44); // Convert temperature
    delay(750);        // 12-bit conversion delay (runs on Core 0 background task)

    if (!dsReset()) return false;
    dsWriteByte(0xCC); // Skip ROM
    dsWriteByte(0xBE); // Read Scratchpad

    uint8_t sp[9], crc = 0;
    bool all00 = true, allFF = true;
    for (int i = 0; i < 9; i++) {
        sp[i] = dsReadByte();
        if (sp[i] != 0x00) all00 = false;
        if (sp[i] != 0xFF) allFF = false;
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

    if (all00 || allFF || crc != sp[8]) return false;

    int16_t raw = (sp[1] << 8) | sp[0];
    outTempC = (float)raw / 16.0f;
    return (outTempC > -40.0f && outTempC < 125.0f && outTempC != 85.0f);
}

bool readTemp(float &outTempC) {
    if (readTempOnCurrentPin(outTempC)) return true;
    for (int i = 0; i < NUM_SCAN_PINS; i++) {
        initBusPin(SCAN_PINS[i]);
        if (dsReset() && readTempOnCurrentPin(outTempC)) {
            Serial.printf("[DS18B20] Locked onto GPIO %d\n", dsPin);
            return true;
        }
    }
    initBusPin(DS_PIN);
    return false;
}

// ---------------------------------------------------------------------------
// Core 0 Background Task: Dedicated DS18B20 Telemetry Reader
// Runs independently without ever blocking camera frame capture on Core 1
// ---------------------------------------------------------------------------
void tempSensorTask(void *pvParameters) {
    Serial.println("[FreeRTOS] DS18B20 sensor task running on Core 0");
    for (;;) {
        float t = 0.0f;
        bool ok = readTemp(t);
        if (tempMutex != NULL && xSemaphoreTake(tempMutex, pdMS_TO_TICKS(100)) == pdTRUE) {
            sharedTempConnected = ok;
            if (ok) {
                sharedTempC = t;
            }
            xSemaphoreGive(tempMutex);
        }
        vTaskDelay(pdMS_TO_TICKS(1500)); // Sample every ~2.2s (including 750ms conversion)
    }
}

// ---------------------------------------------------------------------------
// WebSocket Event Callback
// ---------------------------------------------------------------------------
void webSocketEvent(WStype_t type, uint8_t * payload, size_t length) {
    switch (type) {
        case WStype_DISCONNECTED:
            wsConnected = false;
            Serial.println("[WS] Disconnected from PoultryGuard Cloud. Auto-reconnecting...");
            break;
        case WStype_CONNECTED:
            wsConnected = true;
            Serial.printf("[WS] CONNECTED to wss://%s:%u%s\n", ws_host, ws_port, ws_path);
            break;
        case WStype_TEXT:
            Serial.printf("[WS] Server message: %s\n", payload);
            break;
        case WStype_ERROR:
            Serial.printf("[WS] Error: %s\n", payload);
            break;
        default:
            break;
    }
}

// ---------------------------------------------------------------------------
// Hardware Initialization
// ---------------------------------------------------------------------------
void setup() {
    Serial.begin(115200);
    Serial.setDebugOutput(true);
    Serial.println("\n=============================================");
    Serial.println(" PoultryGuard PlatformIO ESP32-S3 Unified Node");
    Serial.println(" WebSocket Push to Cloudflare Tunnel (5 FPS)");
    Serial.println("=============================================");

    initBusPin(DS_PIN);

    // Initialize FreeRTOS mutex for thread-safe temperature sharing
    tempMutex = xSemaphoreCreateMutex();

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
    config.frame_size = FRAMESIZE_QVGA;     // 320x240 for ultra-low latency & cellular efficiency
    config.pixel_format = PIXFORMAT_JPEG;  // for streaming
    config.grab_mode = CAMERA_GRAB_LATEST; // Always fetch the newest frame (eliminates buffer lag)
    config.fb_location = CAMERA_FB_IN_PSRAM;
    config.jpeg_quality = 18;
    config.fb_count = 2;

    if (config.pixel_format == PIXFORMAT_JPEG) {
        if (psramFound()) {
            config.jpeg_quality = 18;
            config.fb_count = 2;
            config.grab_mode = CAMERA_GRAB_LATEST;
        } else {
            config.frame_size = FRAMESIZE_QVGA;
            config.fb_location = CAMERA_FB_IN_DRAM;
            config.fb_count = 2;
            config.grab_mode = CAMERA_GRAB_LATEST;
        }
    }

#if defined(CAMERA_MODEL_ESP_EYE)
    pinMode(13, INPUT_PULLUP);
    pinMode(14, INPUT_PULLUP);
#endif

    // Camera initialization
    esp_err_t err = esp_camera_init(&config);
    if (err != ESP_OK) {
        Serial.printf("[WARN] Camera init failed (0x%x). Continuing without camera...\n", err);
        cameraReady = false;
    } else {
        cameraReady = true;
        sensor_t *s = esp_camera_sensor_get();
        if (s != NULL) {
            s->set_framesize(s, FRAMESIZE_QVGA);
            if (s->id.PID == OV3660_PID) {
                s->set_vflip(s, 1);
                s->set_brightness(s, 1);
                s->set_saturation(s, -2);
            }
#if defined(CAMERA_MODEL_ESP32S3_EYE)
            s->set_vflip(s, 1);
#endif
#if defined(LED_GPIO_NUM)
            setupLedFlash();
#endif
        }
    }

    // Launch DS18B20 task on Core 0 so 1-Wire timings never stall Core 1 video loop
    xTaskCreatePinnedToCore(
        tempSensorTask,
        "tempTask",
        4096,
        NULL,
        1,
        &tempTaskHandle,
        0 // Pin to Core 0
    );

    WiFi.mode(WIFI_STA);
    wifiMulti.addAP("inti", "intisor5");
    wifiMulti.addAP("Oluwatunmise's A15", "Ademideeee");
    WiFi.setSleep(false);

    Serial.print("WiFi connecting");
    int attempts = 0;
    while (wifiMulti.run() != WL_CONNECTED && attempts < 30) {
        delay(500);
        Serial.print(".");
        attempts++;
    }

    if (WiFi.status() == WL_CONNECTED) {
        Serial.println("\nWiFi connected! IP: " + WiFi.localIP().toString());
        if (cameraReady && !cameraServerStarted) {
            startCameraServer();
            cameraServerStarted = true;
            Serial.printf("Local Camera Stream Ready: http://%s:81/stream\n", WiFi.localIP().toString().c_str());
        }

        // Configure Outbound WebSocket over SSL (Port 443 via Cloudflare Tunnel)
        webSocket.beginSSL(ws_host, ws_port, ws_path);
        webSocket.onEvent(webSocketEvent);
        webSocket.setReconnectInterval(2500);
        webSocket.enableHeartbeat(15000, 3000, 2);
    } else {
        Serial.println("\n[WARN] WiFi 'inti' not found on 2.4GHz! Switch hotspot to 2.4GHz.");
    }
}

// ---------------------------------------------------------------------------
// Core 1 Main Loop: Services WebSocket & Streams Frames at 5 FPS
// ---------------------------------------------------------------------------
unsigned long lastFrameTime = 0;
unsigned long lastTelemetryTime = 0;
const unsigned long FRAME_INTERVAL_MS = 85; // ~12 FPS for smooth low-latency streaming

void loop() {
    webSocket.loop();

    unsigned long now = millis();

    // Reconnect Wi-Fi if dropped
    if (wifiMulti.run() != WL_CONNECTED) {
        if (now - lastTelemetryTime >= 3000) {
            lastTelemetryTime = now;
            Serial.println("[WiFi] Reconnecting...");
        }
        return;
    }

    // Start local camera server once Wi-Fi connects if not already started
    if (cameraReady && !cameraServerStarted) {
        startCameraServer();
        cameraServerStarted = true;
        Serial.printf("Local Camera Stream Ready: http://%s:81/stream\n", WiFi.localIP().toString().c_str());
    }

    // 1. Frame Streaming @ 5 FPS (~200ms) over WebSocket
    if (cameraReady && wsConnected && (now - lastFrameTime >= FRAME_INTERVAL_MS)) {
        lastFrameTime = now;
        camera_fb_t *fb = esp_camera_fb_get();
        if (fb) {
            webSocket.sendBIN((const uint8_t*)fb->buf, fb->len);
            esp_camera_fb_return(fb);
        }
    }

    // 2. Telemetry Dispatch @ 2-second interval
    if (now - lastTelemetryTime >= 2000) {
        lastTelemetryTime = now;

        float tempC = 0.0f;
        bool tempConnected = false;
        if (tempMutex != NULL && xSemaphoreTake(tempMutex, pdMS_TO_TICKS(50)) == pdTRUE) {
            tempConnected = sharedTempConnected;
            tempC = sharedTempC;
            xSemaphoreGive(tempMutex);
        }
        bool camConnected = cameraReady;

        Serial.printf("[HW] Temp: %s (%.2f C) | Cam: %s | WS: %s\n",
                      tempConnected ? "OK" : "DISC", tempC,
                      camConnected ? "OK" : "ERR",
                      wsConnected ? "CONNECTED" : "DISC");

        String payload = String("{\"temp_sensor_connected\":") + (tempConnected ? "true" : "false")
                       + ",\"camera_connected\":" + (camConnected ? "true" : "false")
                       + ",\"source\":\"sensor\"";
        if (tempConnected) {
            payload += ",\"temperature_c\":" + String(tempC, 2);
        }
        if (wsConnected) {
            payload += ",\"stream_url\":\"wss://poultry.intitech.dev/ws/esp32\"";
        } else {
            payload += ",\"stream_url\":\"http://" + WiFi.localIP().toString() + ":81/stream\"";
        }
        payload += "}";

        // Push JSON via WebSocket to server
        if (wsConnected) {
            webSocket.sendTXT(payload);
        }

        // Also broadcast over local UDP as zero-config backup
        udp.beginPacket(WiFi.broadcastIP(), udp_port);
        udp.print(payload);
        udp.endPacket();
    }
}
