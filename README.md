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
| **DS18B20 Temp Sensor** | **GPIO 14** or **GPIO 21** | 3.3V logic level with 4.7kΩ pull-up resistor |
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

## 5. How to Run the Subsystems Locally (Pre-Hardware Testbench)

You can run the entire connected pipeline today on your laptop before the ESP32 arrives:

### 1. (Optional) Start Mock ESP32-CAM Streamer:
```powershell
python mock_esp32_stream.py --port 81
```
*Serves a synthetic or webcam MJPEG video stream on `http://127.0.0.1:81/stream` (the exact same route as the ESP32-CAM firmware).*

### 2. Start the Web Dashboard:
```powershell
python app.py
```
*Open **http://127.0.0.1:5000** in your browser. Shows real-time updating temperature, flock activity, live stream preview, and active alerts.*

### 3. Start the OpenCV Activity Engine:
```powershell
# Ingest from webcam (default):
python poultryguard_cv.py

# Ingest from Mock ESP32 stream:
python poultryguard_cv.py --source http://127.0.0.1:81/stream
```
*Processes motion, applies brooder lamp flash compensation and temporal hysteresis, and automatically dispatches live telemetry to the Flask dashboard via REST API.*

---

## 6. Intisor's 6-Week Milestone Roadmap

```
Overall Progress: [====                ] 17% (Week 1 Complete)
```

- [x] **Week 1 (Oct 26–Nov 1) — Preparation (100% COMPLETE)**  
  Arduino IDE & ESP32 core setup, Python/OpenCV ready, webcam test working, pinout confirmed, and firmware test-compiled.
- [ ] **Week 2 (Nov 2–8) — Milestone 1: ESP32-S3 Live Wi-Fi Streaming**  
  Board inspection, USB-C flashing with OPI PSRAM, Wi-Fi stream verification (`http://<ESP32_IP>:81/stream`), and GPIO 14/21 DS18B20 coordination.
- [ ] **Week 3 (Nov 9–15) — OpenCV Flock Activity Engine**  
  Connect OpenCV to live ESP32 stream, implement background subtraction & temporal smoothing, detect sustained inactivity.
- [ ] **Week 4 (Nov 16–22) — Milestone 2: System Integration & Demo Prep**  
  Pipe JSON telemetry into Oluwatunmise's Flask backend, embed live video, test simultaneous sensing, prepare for demonstration at PALACE AGRICONSULT LIMITED.
- [ ] **Week 5 (Nov 23–29) — Reliability, Safety & Enclosure**  
  Test lighting variations (red brooder heat lamp), stream auto-reconnect, IP65 protective housing, and electrical review with Professor Ewetumo.
- [ ] **Week 6 (Nov 30–Dec 6) — Final Milestone & Competition Submission**  
  End-to-end prototype demonstration, video evidence, documentation, and BUILD NIGERIA 2026 final submission.
