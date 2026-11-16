"""Repeatable Milestone 2 closed-loop brooder demonstration script.

Run with Flask active and other telemetry senders temporarily stopped:
    python scripts/milestone2_demo.py --delay 5
    python scripts/milestone2_demo.py --delay 0
"""
import argparse
import json
import time
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen


def call(base, path, payload=None):
    raw = None if payload is None else json.dumps(payload).encode()
    req = Request(base + path, data=raw,
                  headers={'Content-Type': 'application/json'})
    try:
        with urlopen(req, timeout=5) as response:
            return response.status, json.load(response)
    except HTTPError as error:
        return error.code, json.load(error)


def require(condition, description):
    if not condition:
        raise RuntimeError('FAILED: ' + description)
    print('PASS: ' + description, flush=True)


def pause(delay, label):
    if delay > 0:
        print(f'Observe {label} ({delay:g}s)...', flush=True)
        time.sleep(delay)


def run(base, delay):
    code, original = call(base, '/api/telemetry')
    require(code == 200, 'Dashboard API reachable')
    restore = {
        key: original[key]
        for key in ('chick_age_days', 'range_mode', 'test_min', 'test_max', 'heater_mode', 'manual_heater')
    }
    try:
        code, _ = call(base, '/api/settings', {
            'chick_age_days': 3,
            'range_mode': 'test',
            'test_min': 32,
            'test_max': 35,
            'heater_mode': 'auto',
            'manual_heater': 'OFF',
        })
        require(code == 200, 'Configured 3-day test limits (32-35 C) and auto heater mode')

        # Demo 1: Normal / Comfortable condition
        call(base, '/api/telemetry', {'temperature_c': 33.0, 'source': 'simulated'})
        code, data = call(base, '/api/telemetry', {
            'activity_status': 'NORMAL',
            'distribution_status': 'EVEN_DISTRIBUTION',
            'zones': {'heat_center': 0.35, 'comfort_mid': 0.45, 'outer_wall': 0.20},
            'source': 'simulated',
        })
        require(code == 200 and data['diagnosis'] == 'COMFORTABLE' and data['heater_command'] == 'OFF',
                'Demo 1 (Normal): 33 C + EVEN_DISTRIBUTION -> COMFORTABLE, Heater OFF')
        pause(delay, 'Demo 1')

        # Demo 2: Too cold + huddling -> Increase heat
        call(base, '/api/telemetry', {'temperature_c': 29.0, 'source': 'simulated'})
        code, data = call(base, '/api/telemetry', {
            'activity_status': 'LOW_ACTIVITY',
            'distribution_status': 'HEAT_ZONE_HUDDLING',
            'zones': {'heat_center': 0.72, 'comfort_mid': 0.20, 'outer_wall': 0.08},
            'source': 'simulated',
        })
        require(code == 200 and data['diagnosis'] == 'COLD_STRESS_HUDDLING' and data['heater_command'] == 'ON',
                'Demo 2 (Too cold): 29 C + HEAT_ZONE_HUDDLING -> COLD_STRESS_HUDDLING, Heater ON')
        pause(delay, 'Demo 2')

        # Demo 3: Too hot + perimeter avoidance -> Reduce heat
        call(base, '/api/telemetry', {'temperature_c': 36.0, 'source': 'simulated'})
        code, data = call(base, '/api/telemetry', {
            'activity_status': 'NORMAL',
            'distribution_status': 'PERIMETER_AVOIDANCE',
            'zones': {'heat_center': 0.12, 'comfort_mid': 0.30, 'outer_wall': 0.58},
            'source': 'simulated',
        })
        require(code == 200 and data['diagnosis'] == 'HEAT_STRESS_AVOIDANCE' and data['heater_command'] == 'OFF',
                'Demo 3 (Too hot): 36 C + PERIMETER_AVOIDANCE -> HEAT_STRESS_AVOIDANCE, Heater OFF')
        pause(delay, 'Demo 3')

        # Demo 4: Why chick distribution matters (same 33 C, different chick response)
        call(base, '/api/telemetry', {'temperature_c': 33.0, 'source': 'simulated'})
        code, data = call(base, '/api/telemetry', {
            'activity_status': 'LOW_ACTIVITY',
            'distribution_status': 'HEAT_ZONE_HUDDLING',
            'zones': {'heat_center': 0.68, 'comfort_mid': 0.22, 'outer_wall': 0.10},
            'source': 'simulated',
        })
        require(code == 200 and data['diagnosis'] == 'FLOOR_DRAFT_OR_CHILLING_HUDDLE' and data['heater_command'] == 'ON',
                'Demo 4a (Distribution matters): 33 C + HUDDLING -> FLOOR_DRAFT_OR_CHILLING_HUDDLE, Heater ON')
        pause(delay, 'Demo 4a')

        code, data = call(base, '/api/telemetry', {
            'activity_status': 'NORMAL',
            'distribution_status': 'EVEN_DISTRIBUTION',
            'zones': {'heat_center': 0.35, 'comfort_mid': 0.45, 'outer_wall': 0.20},
            'source': 'simulated',
        })
        require(code == 200 and data['diagnosis'] == 'COMFORTABLE' and data['heater_command'] == 'OFF',
                'Demo 4b (Distribution matters): 33 C + EVEN_DISTRIBUTION -> COMFORTABLE, Heater OFF')
        pause(delay, 'Demo 4b')

        print('Milestone 2 demo complete. Values were SIMULATED.', flush=True)
    finally:
        call(base, '/api/settings', restore)
        print('Previous settings restored.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Run PoultryGuard Milestone 2 closed-loop decision demo.')
    parser.add_argument('--url', default='http://127.0.0.1:5000', help='Base URL of the Flask backend')
    parser.add_argument('--delay', type=float, default=5.0, help='Seconds to pause between demo steps (0 for fast run)')
    args = parser.parse_args()
    try:
        run(args.url.rstrip('/'), max(0.0, args.delay))
    except (RuntimeError, URLError, TimeoutError) as error:
        print(str(error), flush=True)
        raise SystemExit(1)
