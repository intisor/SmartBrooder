# PoultryGuard — Milestone 1 Test Record

Updated: 4 November 2026
Team: Ebenezer
Tester: Oluwatunmise

## Scope

Dashboard, temperature API, and ESP32-to-Flask communication
using simulated temperature data.

This record does not establish completion of the team's
camera-streaming or real-temperature hardware demonstration.

## Test Setup

- ESP32-S3 N16R8 connected through USB-UART.
- PlatformIO with the Arduino framework.
- Flask dashboard running on a Windows laptop.
- ESP32 and laptop connected to the same Wi-Fi network.
- No DS18B20 connected during these tests.

## Implemented

- Temperature API with numeric input validation.
- Automatic dashboard updates.
- Independent temperature and vision freshness tracking.
- Red hot warnings and blue cold warnings.
- Stale-temperature warning after 30 seconds without updates.
- Automatic dashboard recovery when readings resume.
- Receipt timestamps displayed in West Africa Time.
- Rolling in-memory history of up to 60 telemetry updates.
- Simulated readings explicitly labelled.

## Software Test Configuration

Lower limit: 32°C
Upper limit: 35°C
Both boundaries are included in the accepted range.

These are software test limits, not validated age-based
brooding recommendations.

## Dashboard and API Results

| Test | Expected behaviour | Result |
|---|---|---|
| 32°C | Within test range | Passed |
| 35°C | Within test range | Passed |
| 36°C | Red Too hot status and warning | Passed |
| 30°C | Blue Too cold status and warning | Passed |
| Text instead of temperature | Request rejected; previous valid reading preserved | Passed |
| Missing temperature | Request rejected; previous valid reading preserved | Passed |
| Updates stop for over 30 seconds | Reading stale status and warning | Passed |

## Automated Backend Tests

Command:

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
