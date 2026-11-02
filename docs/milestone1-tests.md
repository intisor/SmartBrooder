# PoultryGuard — Week 2 Software Tests

Test date: 2 November 2026
Tester: Oluwatunmise
Mode: Simulated data; no sensor connected

## Implemented

- GET/POST temperature endpoint: /api/temperature
- Incoming numeric temperature validation
- Server-generated UTC receipt timestamp
- Latest temperature displayed after refreshing the dashboard
- Temperature status and current warning
- Red for too hot, blue for too cold, green for within test range

## Software Test Limits

Lower limit: 32°C
Upper limit: 35°C
Both boundaries are included in the accepted range.

These limits are for software testing, not age-based recommendations.

## Results

| Input | Expected result | Result |
|---|---|---|
| 32°C | Within test range | Passed |
| 35°C | Within test range | Passed |
| "hot" | HTTP 400; previous reading preserved | Passed |
| Missing temperature | HTTP 400; previous reading preserved | Passed |

## Current Limitations

- Data is simulated.
- Only the latest reading is stored in memory.
- Restarting Flask clears the reading.
- Dashboard requires manual refresh.
- Stale data detection and alert history are not implemented.
- Age-based thresholds are pending.

## Hardware Work Pending

- Confirm GPIO against the exact board pinout.
- Connect DS18B20 with its pull-up resistor.
- Test actual sensor readings.
- Integrate firmware with the dashboard.