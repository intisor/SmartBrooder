# PoultryGuard — Milestone 1 test record
Updated: 4 November 2026. Team Ebenezer. Tester: Oluwatunmise.

## Scope and setup
Windows laptop running Flask; ESP32-S3 N16R8 programmed using PlatformIO/Arduino, powered through USB-UART; both on the same Wi-Fi. DS18B20 not connected. Temperature values explicitly simulated. Default inclusive SOFTWARE TEST limits: 32–35 C, not husbandry guidance.

## User-confirmed results
| Check | Result |
|---|---|
| 32 and 35 C accepted as within range | Passed |
| 36 C red hot warning | Passed |
| 30 C blue cold warning | Passed |
| Text/missing temperature rejected; last valid value preserved | Passed |
| Temperature updates stop: stale warning after 30 seconds | Passed |
| ESP32 sends simulated 34.5 C with timestamps advancing | Passed |
| ESP32 USB power removed/restored: stale then automatic recovery | Passed |
| Simulated camera offline: warning, zone bars cleared, temperature continues | Passed |
| Original nine backend checks on user's laptop | Passed |

## Updated kit
Two additional automated camera-offline/recovery checks are supplied. Run locally:
```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```
Expected: 11 tests, OK. Add your actual local result and date after running; do not replace observed evidence with the expected result.

The optional scripts/milestone1_demo.py automates software input and API checks. Its inputs are simulation. Dashboard visual appearance and physical hardware need separate observation.

## Implementation
Automatic updates; validation before state mutation; independent freshness; multi-alert output; camera-offline clears metrics and suppresses old distribution warnings; WAT display with UTC server timestamps; latest 60 accepted updates retained in memory.

## Limits and pending items
Real DS18B20 readings, GPIO/wiring verification, reference comparison and physical camera streaming are not established by this record. No CV accuracy or prolonged reliability claim. Age-based ranges are provisional. Wi-Fi-only interruption was not separately tested; the completed recovery test cycled board power. State/history resets when Flask restarts. Initial HTTP -1 failure later resolved; exact cause was not established.

## Evidence and submission
Attach or link actual test output, dashboard clips and ESP32 transmission/recovery evidence. Add Intisor's actual camera results separately. Record the public milestone-post link after publishing with Microscale tagged and #BuildNigeria2026. Team milestone acceptance remains subject to competition requirements.
