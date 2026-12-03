# PoultryGuard V1 — Team Ebenezer (BUILD NIGERIA 2026)

**Team Ebenezer · BUILD NIGERIA 2026 · 26 October – 6 December 2026**  
**Subsystem:** Camera Streaming, Flock Activity Detection & Telemetry Dashboard  
**Team Members:**  
- **Intisor:** Camera Hardware (ESP32-S3 CAM), Computer Vision (Python/OpenCV), Electrical Safety.  
- **Oluwatunmise:** Temperature Sensing (DS18B20), Web Dashboard (Flask), Alert Logic.

---

## 1. Stream & Telemetry Contract (Intisor -> Oluwatunmise)

- **Live MJPEG Stream URL:** `http://<ESP32_IP>:81/stream`
- **Telemetry Protocol:** HTTP POST / WebSocket to Oluwatunmise's Flask backend
- **Activity Payload (JSON):**
```json
{
  "activity_score": 0.18,
  "activity_status": "LOW_ACTIVITY",
  "timestamp": "2026-10-31T12:00:00"
}
```
- **Status Enum:**
  - `NORMAL`: Standard flock movement and healthy dispersed activity.
  - `LOW_ACTIVITY`: Sustained abnormal inactivity or lethargy (possible underheating / illness).
  - `HIGH_ACTIVITY_STAMPEDE`: Rapid erratic movement (possible predator, overheating, or panic).
  - `CAMERA_OFFLINE`: Camera feed lost or disconnected.

---

## 2. Hardware Pin Reservation (ESP32-S3 N16R8 CAM + OV3660/OV2640)

| Function | Allocated GPIOs | Notes |
| :--- | :--- | :--- |
| **DVP Camera Interface** | GPIO 4–13, 15–18 | Reserved for OV3660 / OV2640 sensor lines |
| **OPI PSRAM** | GPIO 33–37 | **INTERNAL / DO NOT TOUCH** (8MB Octal SPI PSRAM) |
| **DS18B20 Temp Sensor** | Firmware starts on GPIO 2 and scans GPIO 2, 14, 1, 21, 47 and 48 if needed | 3.3V logic level with 4.7kΩ pull-up resistor; confirm the detected pin in Serial Monitor |
| **Status / Flash LED** | GPIO 48 / GPIO 2 | Board-dependent status / auxiliary illumination |

---

## 3. Team Responsibilities & Integration

| Subsystem Component | Intisor | Oluwatunmise |
| :--- | :---: | :---: |
| **ESP32-S3 Firmware & Wi-Fi Stream** | Lead | Support |
| **Flock Activity Detection (OpenCV)** | Lead | - |
| **DS18B20 Temperature Sensing** | Hardware Pinout Check | Lead |
| **Web Dashboard (Flask & UI)** | - | Lead |
| **Alert Notification Engine** | Telemetry Feed Provider | Lead |
| **Hardware Enclosure & Field Testing** | Lead | Joint |

---

## 4. Current Progress — Week 1 Completed!

### Oluwatunmise (Dashboard & Interface)
- [x] Python and Flask development environment set up.
- [x] Local web dashboard running on port 5000.
- [x] Simulated temperature and flock activity displayed.
- [x] Live camera placeholder added.
- [x] Example alerts displayed.
- [x] Responsive mobile-friendly dashboard layout.

### Intisor (Camera & Vision Subsystem)
- [x] Arduino IDE 2.x and ESP32 core v3.3.12 installed and verified.
- [x] Python 3.14, OpenCV (`opencv-python`), and NumPy environment confirmed.
- [x] OpenCV webcam & baseline flock motion engine developed (`poultryguard_cv.py`).
- [x] Shared GitHub repository initialized and synchronized (`intisor/SmartBrooder`).
- [x] Camera pin mapping (`CAMERA_MODEL_ESP32S3_EYE`) locked in and firmware test-compiled with 0 errors.

---

Before sharing this repository publicly, move the Wi-Fi credentials and local dashboard IP currently embedded in the ESP32 firmware into a private, ignored configuration header. Do not commit real network credentials.

## 5. How to Run PoultryGuard V1

The normal operating mode is **one integrated Flask process**. `app.py` starts the UDP hardware-discovery listener and the integrated OpenCV worker; do not start `poultryguard_cv.py` at the same time, because it is a separate legacy CV process that can post competing telemetry.

### Install dependencies

```powershell
python -m pip install flask opencv-python numpy requests
```

### Start the optional mock camera (software testing only)

```powershell
python mock_esp32_stream.py --port 81
```

### Start the integrated dashboard and CV worker

```powershell
python app.py
```

Open `http://127.0.0.1:5000`. The ESP32-S3 firmware broadcasts its camera stream URL through UDP discovery. For a local mock-stream test, first start `mock_esp32_stream.py`, then register that stream as the backend CV source (this marks the devices connected for the test only):

```powershell
$body = @{ temp_sensor_connected = $true; camera_connected = $true; stream_url = "http://127.0.0.1:81/stream" } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri http://127.0.0.1:5000/api/device-status -ContentType "application/json" -Body $body
```

The dashboard's Stream URL Override changes only the browser preview; it does not change the backend CV worker's input stream.

### Verify current telemetry

```powershell
Invoke-RestMethod http://127.0.0.1:5000/api/telemetry | ConvertTo-Json -Depth 6
```

Check that `temperature_freshness` and `vision_freshness` are both `fresh`, that the sources are `sensor` and `cv`, and that the camera connection is current. A loaded Flask video endpoint alone does not prove the ESP32 stream or CV telemetry is fresh. CV errors are printed in the Flask terminal with `[CV STREAM ERROR]` or `[CV TELEMETRY ERROR]`.

### Temperature range note

The application defaults to the existing provisional age-based bands for chicks aged 1–21 days. These values are inherited from the prototype and are **not validated husbandry guidance**; confirm appropriate setpoints with a poultry professional. The software test range is available only for bench testing. Ages above 21 days currently have no configured band.

### Computer-vision limitation

The current OpenCV pipeline estimates foreground motion and the proportion of detected motion in three image zones. It does not detect or count individual chicks, and the zone percentages are not true bird-occupancy measurements. Lighting changes, camera angle, bedding movement and other background changes can affect the estimates. Treat zone labels as observations for human inspection, not a diagnosis of huddling, drafts or heat stress.

### Heater limitation

The dashboard displays software-only heating recommendations. No physical heater relay or heater actuation is verified by this codebase. Do not interpret an ON/OFF recommendation as a physical heater switching.

## 6. Intisor's 6-Week Milestone Roadmap

```
Overall Progress: [====                ] 17% (Week 1 Complete)
```

- [x] **Week 1 (Oct 26–Nov 1) — Preparation (100% COMPLETE)**  
  Arduino IDE & ESP32 core setup, Python/OpenCV ready, webcam test working, pinout confirmed, and firmware test-compiled.
- [ ] **Week 2 (Nov 2–8) — Milestone 1: ESP32-S3 Live Wi-Fi Streaming**  
  Board inspection, USB-C flashing with OPI PSRAM, Wi-Fi stream verification (`http://<ESP32_IP>:81/stream`), and DS18B20 pin verification (firmware scan list: GPIO 2, 14, 1, 21, 47, 48).
- [ ] **Week 3 (Nov 9–15) — OpenCV Flock Activity Engine**  
  Connect OpenCV to live ESP32 stream, implement background subtraction & temporal smoothing, detect sustained inactivity.
- [ ] **Week 4 (Nov 16–22) — Milestone 2: System Integration & Demo Prep**  
  Pipe JSON telemetry into Oluwatunmise's Flask backend, embed live video, test simultaneous sensing, prepare for demonstration at PALACE AGRICONSULT LIMITED.
- [ ] **Week 5 (Nov 23–29) — Reliability, Safety & Enclosure**  
  Test lighting variations (red brooder heat lamp), stream auto-reconnect, IP65 protective housing, and electrical review with Professor Ewetumo.
- [ ] **Week 6 (Nov 30–Dec 6) — Final Milestone & Competition Submission**  
  End-to-end prototype demonstration, video evidence, documentation, and BUILD NIGERIA 2026 final submission.
