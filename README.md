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

## 3. Current Progress — Week 1

Completed:
- Python and Flask development environment set up.
- Local web dashboard running.
- Simulated temperature and flock activity displayed.
- Live camera placeholder added.
- Clearly labelled example alerts displayed.
- Responsive dashboard layout added.

All current readings and alerts are simulated.
Automatic warning logic, sensor integration, activity integration,
and live video are not yet implemented.

## 4. Run the Dashboard Locally

From the project folder, create a virtual environment:

```powershell
python -m venv .venv
```

Install Flask:

```powershell
.\.venv\Scripts\python.exe -m pip install flask
```

Start the dashboard:

```powershell
.\.venv\Scripts\python.exe app.py
```

Open http://127.0.0.1:5000 in your browser.

Virtual environment activation is optional when using these commands.
The Flask debug server is for local development only.

## 5. Responsibilities

- Oluwatunmise: temperature monitoring, web dashboard, and alerts.
- Intisor: camera, OpenCV, and hardware assembly.
- Both: system integration and testing.

## 6. Next Steps

- Verify sensor GPIO availability against the exact board pinout.
- Prepare DS18B20 temperature monitoring.
- Agree on how activity data will reach Flask.
- Integrate and test incoming readings.
