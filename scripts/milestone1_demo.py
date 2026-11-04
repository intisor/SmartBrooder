"""Run with Flask active and other telemetry senders temporarily stopped."""
import argparse
import json
import time
from urllib.request import Request, urlopen
from urllib.error import HTTPError, URLError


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


def run(base):
    code, original = call(base, '/api/telemetry')
    require(code == 200, 'Dashboard API reachable')
    restore = {key: original[key] for key in ('chick_age_days', 'range_mode', 'test_min', 'test_max')}
    try:
        code, _ = call(base, '/api/settings', {'range_mode': 'test', 'test_min': 32, 'test_max': 35})
        require(code == 200, 'Software test limits set to 32-35 C')
        for value, expected in [(34.5, 'Within test range'), (36, 'Too hot'), (30, 'Too cold'), (32, 'Within test range'), (35, 'Within test range')]:
            code, data = call(base, '/api/temperature', {'temperature_c': value, 'source': 'simulated'})
            require(code == 200 and data['temperature_status'] == expected, f'{value} C -> {expected}')
            print('Observe dashboard (8 seconds).', flush=True)
            time.sleep(8)
        for payload in [{'temperature_c': 'hot'}, {}]:
            code, _ = call(base, '/api/temperature', payload)
            require(code == 400, 'Invalid temperature rejected')
            _, data = call(base, '/api/temperature')
            require(data['temperature_c'] == 35, 'Last valid reading preserved')
        call(base, '/api/telemetry', {'activity_status': 'NORMAL','distribution_status': 'EVEN_DISTRIBUTION',
             'zones': {'heat_center': .35, 'comfort_mid': .45, 'outer_wall': .2}, 'source': 'simulated'})
        print('Observe sample distribution (8 seconds).', flush=True)
        time.sleep(8)
        code, data = call(base, '/api/telemetry', {'activity_status': 'CAMERA_OFFLINE','source': 'simulated'})
        require(code == 200 and data['zones'] is None, 'Camera offline clears zone data')
        require(any(a['code'] == 'CAMERA_OFFLINE' for a in data['alerts']), 'Camera warning shown')
        call(base, '/api/temperature', {'temperature_c': 34.5, 'source': 'simulated'})
        print('Waiting 35 seconds for stale detection. Other senders must be stopped.', flush=True)
        time.sleep(35)
        _, data = call(base, '/api/temperature')
        require(data['status'] == 'Reading stale', 'Stopped updates become stale')
        print('Observe stale warning (8 seconds).', flush=True)
        time.sleep(8)
        code, data = call(base, '/api/temperature', {'temperature_c': 34.5, 'source': 'simulated'})
        require(code == 200 and data['temperature_status'] == 'Within test range', 'Temperature recovery')
        print('Demo complete. Values were SIMULATED, not sensor measurements.', flush=True)
    finally:
        call(base, '/api/settings', restore)
        print('Previous range settings restored. Demo telemetry remains until it expires.', flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--url', default='http://127.0.0.1:5000')
    args = parser.parse_args()
    try:
        run(args.url.rstrip('/'))
    except (RuntimeError, URLError, TimeoutError) as error:
        print(str(error), flush=True)
        raise SystemExit(1)
