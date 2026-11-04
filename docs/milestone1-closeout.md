# Milestone 1 closeout — due 8 November 2026

## Confirmed by Oluwatunmise in this conversation
- Dashboard runs and receives simulated temperature.
- Hot/cold colours and boundary/invalid-input tests passed.
- Nine backend tests passed locally.
- ESP32 transmits simulated temperature over Wi-Fi with advancing timestamps.
- Disconnecting board power triggers stale detection; restoring power resumes readings.
- Camera-offline test clears distribution while temperature continues.

## New checks in this kit
- Two automated camera failure/recovery tests; run all 11 locally.
- Repeatable approximately 100-second API/software demonstration script; run it locally and record the actual results.
- No new local execution or recording by the user is assumed.

## Your remaining closeout actions
- Save updated code and test documentation.
- Capture real evidence of the working simulated-data pipeline.
- Send the milestone/progress post with Microscale tagged and #BuildNigeria2026.
- Coordinate the real sensor GPIO and firmware integration with Intisor.

## Intisor's camera checkpoint
- Verify selected camera pin map against the exact board, not merely successful compilation.
- Attach camera ribbon with USB unplugged; verify connector orientation before power.
- Flash existing CameraWebServer firmware and verify actual Wi-Fi stream.
- Record a moving scene and stream URL working; a mock stream is not hardware proof.
- His camera uses a ribbon connector, so unsoldered side headers need not prevent the streaming test. Exact assembly must still be checked.

## Hardware still pending
- Reliable DS18B20 electrical connection, pin verification and real readings.
- Sensor accuracy/reference comparison.
- Combined camera and temperature operation.

No soldering iron blocks USB, Wi-Fi, camera-ribbon-based testing or software work. Reliable connections are still needed for the loose sensor/header setup; do not rely on pins loosely pushed into holes. A documented simulated-temperature fallback is allowed in Oluwatunmise's roadmap when hardware is delayed; this does not establish official acceptance or excuse Intisor's streaming checkpoint.

## Evidence checklist
[ ] Backend test output (11 checks)
[ ] Dashboard clip: simulated normal, hot, cold
[ ] Stale detection and recovery clip
[ ] Camera-offline independent-temperature clip
[ ] ESP32 serial + dashboard receipt timestamps
[ ] Intisor's real camera stream evidence OR explicitly reported blocker
[ ] Real DS18B20 evidence OR explicit simulation fallback
[ ] Public post URL, date, Microscale tag and #BuildNigeria2026
