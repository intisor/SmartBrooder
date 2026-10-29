# PoultryGuard V1 — Team Ebenezer (BUILD NIGERIA 2026)

## 1. Stream & Telemetry Contract (Intisor -> Oluwatunmise)
- **Live MJPEG Stream URL:** `http://<ESP32_IP>:81/stream`
- **Activity Payload (JSON):**
```json
{
  "activity_score": 0.18,
  "activity_status": "LOW_ACTIVITY",
  "timestamp": "2026-10-29T14:00:00"
}
```
- **Status Enum:** `NORMAL`, `LOW_ACTIVITY`, `HIGH_ACTIVITY_STAMPEDE`, `CAMERA_OFFLINE`

## 2. Hardware Pin Reservation (ESP32-S3 N16R8 CAM)
- **Camera Occupied:** GPIOs 4–13, 15–18
- **OPI PSRAM Reserved (DO NOT USE):** GPIOs 33–37
- **Assigned to Oluwatunmise's DS18B20 Sensor:** **GPIO 14** or **GPIO 21** (3.3V logic with 4.7kΩ pull-up resistor)
