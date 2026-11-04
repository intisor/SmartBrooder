PoultryGuard — Milestone 1 progress | Team Ebenezer

Our dashboard now receives simulated temperature data sent over Wi-Fi from an ESP32-S3. It updates automatically and shows hot/cold warnings using configured software test limits.

We tested what happens when the board stops sending: the dashboard flags stale readings, then recovers when the board restarts. We also tested a simulated camera failure: the dashboard clears distribution data while temperature monitoring continues.

I am handling temperature sensing, the Flask dashboard and alerts. Intisor leads the camera firmware, streaming, OpenCV and hardware assembly.

The temperature shown here is simulated, not a DS18B20 measurement. Real sensor wiring and integrated hardware verification are still pending.

#BuildNigeria2026

BEFORE POSTING: remove this line, tag Microscale's actual account, attach your real demonstration clip, and add Intisor's verified camera progress or blocker. Do not imply that a mock stream proves camera hardware operation. This draft is a progress report, not a claim that every milestone condition has been accepted.
