"""PoultryGuard local prototype: explicit sources and independent freshness."""
import base64
from collections import deque
from datetime import datetime, timezone
import json
from math import isfinite
import os
import socket
from threading import Condition, RLock, Thread
from time import monotonic, sleep
from urllib.request import urlopen
from flask import Flask, Response, jsonify, render_template, request, send_from_directory
from flask_sock import Sock
from py_vapid import Vapid
from cryptography.hazmat.primitives import serialization
from pywebpush import webpush, WebPushException

app = Flask(__name__)
sock = Sock(app)
LOCK = RLock()
FRAME_CONDITION = Condition()
WS_FRAME_LOCK = Condition()
ws_latest_frame = None
ws_connected = False
ws_last_received = 0.0
DEVICE_TOKEN = os.environ.get('POULTRYGUARD_DEVICE_TOKEN', 'poultryguard-token-2026')
latest_jpeg = None
stream_worker_active = False
UDP_PORT = 5005
STALE_SECONDS = 30
ACTIVITY = {'NORMAL', 'LOW_ACTIVITY', 'HIGH_ACTIVITY_STAMPEDE', 'CAMERA_OFFLINE'}
DISTRIBUTION = {'EVEN_DISTRIBUTION', 'ASYMMETRIC_DRAFT_CLUSTER', 'HEAT_ZONE_HUDDLING', 'PERIMETER_AVOIDANCE'}
VISION_FIELDS = {'activity_score', 'activity_status', 'distribution_status', 'huddling_ratio', 'asymmetry_index', 'zones'}

VAPID_FILE = os.path.join(os.path.dirname(__file__), 'data', 'vapid_keys.json')
PUSH_SUBS_FILE = os.path.join(os.path.dirname(__file__), 'data', 'push_subscriptions.json')


def load_or_create_vapid():
    os.makedirs(os.path.dirname(VAPID_FILE), exist_ok=True)
    if os.path.exists(VAPID_FILE):
        try:
            with open(VAPID_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            pass
    v = Vapid()
    v.generate_keys()
    raw_pub = v.public_key.public_bytes(
        encoding=serialization.Encoding.X962,
        format=serialization.PublicFormat.UncompressedPoint
    )
    b64_pub = base64.urlsafe_b64encode(raw_pub).rstrip(b'=').decode('ascii')
    priv_pem = v.private_pem().decode('utf-8')
    data = {'public_key': b64_pub, 'private_key': priv_pem}
    with open(VAPID_FILE, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=2)
    return data


VAPID_KEYS = load_or_create_vapid()
last_push_times = {}


def load_push_subscriptions():
    if os.path.exists(PUSH_SUBS_FILE):
        try:
            with open(PUSH_SUBS_FILE, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            pass
    return []


def save_push_subscriptions(subs):
    os.makedirs(os.path.dirname(PUSH_SUBS_FILE), exist_ok=True)
    with open(PUSH_SUBS_FILE, 'w', encoding='utf-8') as f:
        json.dump(subs, f, indent=2)


def trigger_web_push(title, body, tag='poultryguard-alert', force=False):
    """Broadcast web push notification to all subscribed mobile/desktop browsers."""
    now = monotonic()
    if not force:
        if now - last_push_times.get(tag, 0) < 60.0:
            return
    last_push_times[tag] = now

    def _worker():
        subs = load_push_subscriptions()
        try:
            log_event('PUSH', f'{title}', body)
        except Exception:
            pass
        if not subs:
            return
        payload = json.dumps({
            'title': title,
            'body': body,
            'tag': tag,
            'icon': '/static/icons/icon-192.png',
            'badge': '/static/icons/badge-72.png',
            'url': '/',
            'vibrate': [300, 150, 300, 150, 600]
        })
        active_subs = []
        for sub in subs:
            try:
                webpush(
                    subscription_info=sub,
                    data=payload,
                    vapid_private_key=VAPID_KEYS['private_key'],
                    vapid_claims={'sub': 'mailto:admin@intitech.dev'},
                    timeout=5
                )
                active_subs.append(sub)
            except WebPushException as ex:
                if ex.response is not None and ex.response.status_code in (404, 410):
                    continue
                active_subs.append(sub)
            except Exception:
                active_subs.append(sub)
        if len(active_subs) != len(subs):
            save_push_subscriptions(active_subs)

    Thread(target=_worker, daemon=True).start()

state = {'temperature': None,
         'temp_sensor_connected': None, 'camera_connected': None, 'hardware_received_at': None,
         'activity_score': None, 'activity_status': None,
         'distribution_status': None, 'huddling_ratio': None, 'asymmetry_index': None,
         'zones': None, 'chick_age_days': 3, 'range_mode': 'test',
         'test_min': 32.0, 'test_max': 35.0, 'heater_mode': 'auto', 'manual_heater': 'OFF',
         'pen_shape': 'circular', 'light_status': 'NORMAL', 'light_brightness': None,
         'stream_url': None,
         'temperature_received_at': None, 'vision_received_at': None,
         'temperature_source': None, 'vision_source': None}
# Each vision field has its own clock: partial posts cannot refresh old metrics.
clocks = {}
history = deque(maxlen=60)
event_log = deque(maxlen=100)


def log_event(category, message, details=''):
    entry = {
        'time': datetime.now(timezone.utc).isoformat(timespec='seconds'),
        'category': category.upper(),
        'message': message,
        'details': details
    }
    with LOCK:
        event_log.append(entry)


log_event('SYSTEM', 'PoultryGuard system initialized. Awaiting ESP32 hardware streaming.')


def utc_now():
    return datetime.now(timezone.utc).isoformat(timespec='seconds')


def number(value, name, lower=None, upper=None):
    if type(value) not in (int, float) or not isfinite(value):
        raise ValueError(f'{name} must be a finite number.')
    if lower is not None and value < lower or upper is not None and value > upper:
        raise ValueError(f'{name} is outside the accepted range.')
    return float(value)


def body():
    data = request.get_json(silent=True)
    if not isinstance(data, dict) or not data:
        raise ValueError('Send a non-empty JSON object.')
    return data


def freshness(field):
    if field not in clocks:
        return 'missing'
    return 'stale' if monotonic() - clocks[field] > STALE_SECONDS else 'fresh'


def target_range():
    if state['range_mode'] == 'test':
        return state['test_min'], state['test_max']
    age = state['chick_age_days']
    # Preserved from partner's prototype, NOT validated husbandry guidance.
    if age <= 2:
        return 33.0, 34.5
    if age <= 7:
        return 31.0, 33.0
    if age <= 14:
        return 29.0, 31.0
    if age <= 21:
        return 26.0, 28.0
    return None, None


def evaluate_brooder(temp_freshness, low, high, field_freshness, camera_offline):
    """Combine thermal telemetry and chick distribution into closed-loop heater control decisions."""
    dist_fresh = not camera_offline and field_freshness.get('distribution_status') == 'fresh'
    dist = state['distribution_status'] if dist_fresh else None

    if state['heater_mode'] == 'manual':
        heater_command = state['manual_heater']
        heater_action = 'MANUAL_OVERRIDE'
        diagnosis = 'MANUAL_CONTROL'
        directive = f'Manual override active: heater forced {heater_command}.'
    elif temp_freshness == 'fresh' and low is not None:
        temp = state['temperature']
        if temp < low:
            heater_command = 'ON'
            heater_action = 'INCREASE_HEAT'
            if dist == 'HEAT_ZONE_HUDDLING':
                diagnosis = 'COLD_STRESS_HUDDLING'
                directive = 'Temperature is below target and chicks are huddling under the heat source. Heater activated; lower lamp or seal side drafts.'
            else:
                diagnosis = 'COLD_STRESS'
                directive = 'Temperature is below target range. Heater activated automatically.'
        elif temp > high:
            heater_command = 'OFF'
            heater_action = 'REDUCE_HEAT'
            if dist == 'PERIMETER_AVOIDANCE':
                diagnosis = 'HEAT_STRESS_AVOIDANCE'
                directive = 'Temperature is above target and chicks are avoiding the heat zone. Heater switched OFF; raise lamp or increase ventilation.'
            else:
                diagnosis = 'HEAT_STRESS'
                directive = 'Temperature is above target range. Heater switched OFF automatically.'
        else:
            if dist == 'HEAT_ZONE_HUDDLING':
                diagnosis = 'FLOOR_DRAFT_OR_CHILLING_HUDDLE'
                heater_command = 'ON'
                heater_action = 'INCREASE_HEAT'
                directive = 'Thermometer is within range, but chicks are huddling under the heat zone. Possible floor draft or damp litter; increasing heat and inspect bedding.'
            elif dist == 'PERIMETER_AVOIDANCE':
                diagnosis = 'RADIANT_HEAT_AVOIDANCE'
                heater_command = 'OFF'
                heater_action = 'REDUCE_HEAT'
                directive = 'Thermometer is within range, but chicks are avoiding the center heat zone. Turning heater OFF; check lamp height.'
            elif dist == 'ASYMMETRIC_DRAFT_CLUSTER':
                diagnosis = 'ASYMMETRIC_DRAFT_DETECTED'
                heater_command = 'OFF'
                heater_action = 'MAINTAIN_HEAT'
                directive = 'Chicks are clustered asymmetrically to one side. Inspect curtains and walls for directional air leaks.'
            else:
                diagnosis = 'COMFORTABLE'
                heater_command = 'OFF'
                heater_action = 'MAINTAIN_HEAT'
                directive = 'Brooder temperature and flock behavior are within normal parameters. Maintain current conditions.'
    else:
        heater_command = 'OFF'
        heater_action = 'FAILSAFE_OFF'
        if dist == 'HEAT_ZONE_HUDDLING':
            diagnosis = 'VISION_HUDDLING_TEMP_UNAVAILABLE'
            directive = 'Chicks are huddling, but temperature reading is unavailable or stale. Heater held OFF for safety; restore temperature sensor immediately.'
        else:
            diagnosis = 'WAITING_FOR_TELEMETRY'
            directive = 'Waiting for fresh temperature telemetry before enabling automatic heating.'

    return diagnosis, heater_command, heater_action, directive


def snapshot():
    result = dict(state)
    low, high = target_range()
    temp_freshness = freshness('temperature')
    status = 'Waiting for data'
    alerts = []
    if temp_freshness == 'stale':
        status = 'Reading stale'
        alerts.append({'code': 'TEMPERATURE_STALE', 'message': 'Temperature updates stopped. Check the data connection.', 'severity': 'warning'})
    elif temp_freshness == 'fresh':
        if low is None:
            status = 'Range not configured'
        elif state['temperature'] < low:
            status = 'Too cold'
            alerts.append({'code': 'TOO_COLD', 'message': 'Temperature is below the configured range. Verify the reading and inspect the brooder.', 'severity': 'cold'})
        elif state['temperature'] > high:
            status = 'Too hot'
            alerts.append({'code': 'TOO_HOT', 'message': 'Temperature is above the configured range. Verify the reading and inspect the brooder.', 'severity': 'danger'})
        else:
            status = 'Within test range' if state['range_mode'] == 'test' else 'Within provisional range'
    camera_offline = (freshness('activity_status') == 'fresh'
                      and state['activity_status'] == 'CAMERA_OFFLINE')
    # Vision observations never suppress temperature alerts or establish causes.
    if freshness('activity_status') == 'fresh':
        messages = {
            'CAMERA_OFFLINE': 'Vision program reports camera offline. Check the camera connection.',
            'LOW_ACTIVITY': 'Low activity reported. Inspect the flock; cause and duration are unconfirmed.',
            'HIGH_ACTIVITY_STAMPEDE': 'High activity reported. Inspect the flock promptly.'}
        activity = state['activity_status']
        if activity in messages:
            alerts.append({'code': activity, 'message': messages[activity], 'severity': 'warning'})
    if not camera_offline and freshness('distribution_status') == 'fresh' and state['distribution_status'] != 'EVEN_DISTRIBUTION':
        alerts.append({'code': 'DISTRIBUTION_OBSERVATION', 'message': 'Unusual distribution reported. Inspect the flock; the cause is unconfirmed.', 'severity': 'warning'})
    if not camera_offline and freshness('activity_status') == 'fresh' and state.get('light_status') == 'LIGHTS_OUT':
        alerts.append({'code': 'LIGHTING_OUTAGE', 'message': 'Brooder lighting failure detected. High risk of flock panic and corner trampling. Restore light immediately.', 'severity': 'danger'})
    field_freshness = {key: freshness(key) for key in VISION_FIELDS}
    if camera_offline:
        for key in VISION_FIELDS - {'activity_status'}:
            field_freshness[key] = 'missing'
    # Clear obsolete metrics in API responses; keep last temperature with stale label.
    for key, value in field_freshness.items():
        if value != 'fresh':
            result[key] = None
    diagnosis, heater_command, heater_action, directive = evaluate_brooder(
        temp_freshness, low, high, field_freshness, camera_offline
    )
    hw_freshness = freshness('hardware')
    if hw_freshness != 'fresh':
        result['temp_sensor_connected'] = None
        result['camera_connected'] = None
    else:
        if state['temp_sensor_connected'] is False:
            alerts.append({
                'code': 'TEMP_SENSOR_DISCONNECTED',
                'message': 'ESP32 reports DS18B20 temperature sensor disconnected. Check GPIO 2 wiring and 4.7k pull-up resistor.',
                'severity': 'warning',
            })
        if state['camera_connected'] is False:
            alerts.append({
                'code': 'CAMERA_DISCONNECTED',
                'message': 'ESP32 reports camera module disconnected or failed to initialize. Check camera ribbon cable.',
                'severity': 'warning',
            })
    sources = [state[key] for key in ('temperature_source', 'vision_source') if state[key]]
    mode = 'Waiting for data' if not sources else 'Simulation' if set(sources) == {'simulated'} else 'Mixed sources' if 'simulated' in sources else 'Reported hardware/CV data'
    result.update(target_min=low, target_max=high, temperature_status=status,
                  temperature_freshness=temp_freshness, field_freshness=field_freshness,
                  vision_freshness=freshness('vision'), hardware_freshness=hw_freshness,
                  alerts=alerts, mode=mode,
                  stale_after_seconds=STALE_SECONDS, diagnosis=diagnosis, directive=directive,
                  heater_command=heater_command, relay_active=(heater_command == 'ON'),
                  heater_action=heater_action, stream_url=state.get('stream_url'))
    return result


@app.errorhandler(ValueError)
def invalid(error):
    return jsonify(error=str(error)), 400


@app.get('/')
def home():
    return render_template('index.html')


@app.get('/sw.js')
def service_worker():
    response = send_from_directory('static', 'sw.js')
    response.headers['Content-Type'] = 'application/javascript'
    response.headers['Service-Worker-Allowed'] = '/'
    return response


@app.get('/manifest.json')
def manifest():
    response = send_from_directory('static', 'manifest.json')
    response.headers['Content-Type'] = 'application/manifest+json'
    return response


@app.get('/api/push/vapid-public-key')
def vapid_public_key():
    return jsonify(publicKey=VAPID_KEYS['public_key'])


@app.post('/api/push/subscribe')
def push_subscribe():
    sub = request.get_json(silent=True)
    if not sub or 'endpoint' not in sub or 'keys' not in sub:
        return jsonify(error='Invalid push subscription payload'), 400
    subs = load_push_subscriptions()
    subs = [s for s in subs if s.get('endpoint') != sub.get('endpoint')]
    subs.append(sub)
    save_push_subscriptions(subs)
    return jsonify(status='subscribed', total=len(subs))


@app.post('/api/push/test')
def push_test():
    trigger_web_push(
        title='🚨 PoultryGuard Test Alert',
        body='Phone notifications are active! Brooder alarms will reach your phone 24/7.',
        tag='test-notification',
        force=True
    )
    subs = load_push_subscriptions()
    return jsonify(status='dispatched', subscribers=len(subs))


@app.get('/assessment')
def assessment_page():
    return render_template('assessment.html')


@app.route('/api/assessment', methods=['GET', 'POST'])
def assessment_api():
    assessment_file = os.path.join(os.path.dirname(__file__), 'data', 'farm_assessment.json')
    if request.method == 'POST':
        payload = request.get_json(silent=True) or {}
        os.makedirs(os.path.dirname(assessment_file), exist_ok=True)
        with open(assessment_file, 'w', encoding='utf-8') as f:
            json.dump(payload, f, indent=2)
        return jsonify(status='saved', timestamp=payload.get('timestamp'))
    if os.path.exists(assessment_file):
        with open(assessment_file, 'r', encoding='utf-8') as f:
            return jsonify(json.load(f))
    return jsonify(status='empty')


@app.get('/api/telemetry')
def get_telemetry():
    with LOCK:
        return jsonify(snapshot())


def receive(data, temperature_only=False):
    allowed = {'temperature', 'temperature_c', 'stream_url', 'source', 'timestamp'} | (set() if temperature_only else VISION_FIELDS)
    if set(data) - allowed:
        raise ValueError('Unknown fields: ' + ', '.join(sorted(set(data) - allowed)))
    if 'temperature' in data and 'temperature_c' in data:
        raise ValueError('Send temperature or temperature_c, not both.')
    updates = {}
    for key, value in data.items():
        if key in {'temperature', 'temperature_c'}:
            updates['temperature'] = number(value, key, -55, 125)
        elif key == 'stream_url':
            if not isinstance(value, str) or not value.startswith(('http://', 'https://', 'ws://', 'wss://')):
                raise ValueError('stream_url must be a valid http, https, ws, or wss URL.')
            updates['stream_url'] = value
        elif key in {'activity_score', 'huddling_ratio', 'asymmetry_index'}:
            updates[key] = number(value, key, 0, 1)
        elif key in {'activity_status', 'distribution_status'}:
            options = ACTIVITY if key == 'activity_status' else DISTRIBUTION
            if not isinstance(value, str) or value not in options:
                raise ValueError(f'Invalid {key}.')
            updates[key] = value
        elif key == 'zones':
            keys = {'heat_center', 'comfort_mid', 'outer_wall'}
            if not isinstance(value, dict) or set(value) != keys:
                raise ValueError('zones must contain heat_center, comfort_mid and outer_wall.')
            zones = {k: number(v, 'zones.' + k, 0, 1) for k, v in value.items()}
            if abs(sum(zones.values()) - 1) > 0.01:
                raise ValueError('Zone proportions must sum to 1, within 0.01.')
            updates[key] = zones
    if not updates:
        raise ValueError('No telemetry fields supplied.')
    source = data.get('source', 'simulated')
    if source == 'ds18b20':
        source = 'sensor'
    elif source == 'simulated_fallback':
        source = 'simulated'
    if not isinstance(source, str) or source not in {'simulated', 'sensor', 'cv'}:
        raise ValueError('source must be simulated, sensor or cv.')
    if source == 'cv' and 'temperature' in updates or source == 'sensor' and VISION_FIELDS & updates.keys():
        raise ValueError('Use separate sensor and CV requests for their respective fields.')
    # Auto-discover ESP32 camera stream URL if incoming request is from hardware and not already set
    if 'stream_url' not in updates and request.remote_addr and request.remote_addr not in ('127.0.0.1', 'localhost', '::1'):
        updates['stream_url'] = f"http://{request.remote_addr}:81/stream"
    if 'timestamp' in data:
        timestamp = data['timestamp']
        if not isinstance(timestamp, str):
            raise ValueError('timestamp must be an ISO 8601 string.')
        try:
            datetime.fromisoformat(timestamp.replace('Z', '+00:00'))
        except ValueError:
            raise ValueError('Invalid timestamp.')
    # All validation finishes before state is mutated.
    with LOCK:
        now, tick = utc_now(), monotonic()
        state.update(updates)
        for field in updates:
            clocks[field] = tick
        if 'temperature' in updates:
            state.update(temperature_received_at=now, temperature_source=source)
        if VISION_FIELDS & updates.keys():
            state.update(vision_received_at=now, vision_source=source)
            clocks['vision'] = tick
        result = snapshot()
        history.append({'received_at': now, 'source': source, 'fields': updates,
                        'temperature_status': result['temperature_status']})
        if result.get('temperature') is not None:
            if result['temperature_status'] == 'Too cold':
                trigger_web_push(f'❄️ Flock Cold Alert ({result["temperature"]:.1f}°C)',
                                 f'Brooder temperature is below the {result.get("target_min")}°C safe target. Inspect heat source.',
                                 tag='cold-alert')
            elif result['temperature_status'] == 'Too hot':
                trigger_web_push(f'🔥 Flock Heat Alert ({result["temperature"]:.1f}°C)',
                                 f'Brooder temperature is above the {result.get("target_max")}°C safe target. Ventilate or raise heat lamp.',
                                 tag='heat-alert')
        return jsonify(result)


@app.post('/api/telemetry')
def post_telemetry():
    return receive(body())


@app.route('/api/temperature', methods=['GET', 'POST'])
def temperature_api():
    if request.method == 'POST':
        return receive(body(), temperature_only=True)
    with LOCK:
        result = snapshot()
        return jsonify(temperature_c=result['temperature'], source=result['temperature_source'],
                       received_at=result['temperature_received_at'], status=result['temperature_status'],
                       freshness=result['temperature_freshness'], heater_command=result['heater_command'],
                       relay_active=result['relay_active'])


@app.get('/api/heater')
def get_heater():
    with LOCK:
        result = snapshot()
        return jsonify(heater_command=result['heater_command'], relay_active=result['relay_active'],
                       heater_mode=result['heater_mode'], heater_action=result['heater_action'],
                       diagnosis=result['diagnosis'], directive=result['directive'])


def apply_device_status(data):
    """Validate and apply ESP32 hardware connection flags alongside optional temperature/stream URL."""
    allowed = {'temp_sensor_connected', 'camera_connected', 'stream_url', 'temperature', 'temperature_c', 'source'}
    if set(data) - allowed:
        raise ValueError('Unknown fields: ' + ', '.join(sorted(set(data) - allowed)))
    if 'temperature' in data and 'temperature_c' in data:
        raise ValueError('Send temperature or temperature_c, not both.')
    has_flag = False
    updates = {}
    for flag in ('temp_sensor_connected', 'camera_connected'):
        if flag in data:
            if not isinstance(data[flag], bool):
                raise ValueError(f'{flag} must be a boolean.')
            updates[flag] = data[flag]
            has_flag = True
    if not has_flag:
        raise ValueError('Provide temp_sensor_connected or camera_connected.')

    stream_url = None
    has_stream_url = 'stream_url' in data and data['stream_url'] is not None
    if has_stream_url:
        if not isinstance(data['stream_url'], str) or not data['stream_url'].startswith(('http://', 'https://', 'ws://', 'wss://')):
            raise ValueError('stream_url must be a valid http, https, ws, or wss URL.')
        stream_url = data['stream_url']

    temp_val = None
    if 'temperature' in data or 'temperature_c' in data:
        key = 'temperature' if 'temperature' in data else 'temperature_c'
        temp_val = number(data[key], key, -55, 125)

    source = data.get('source', 'sensor')
    if source == 'ds18b20':
        source = 'sensor'
    if not isinstance(source, str) or source not in {'sensor', 'simulated'}:
        raise ValueError('source must be sensor or simulated.')

    with LOCK:
        now, tick = utc_now(), monotonic()
        state.update(updates)
        state['hardware_received_at'] = now
        clocks['hardware'] = tick
        if updates.get('camera_connected') is False:
            state['stream_url'] = None
        elif stream_url is not None:
            state['stream_url'] = stream_url
        elif updates.get('camera_connected') is True and request.remote_addr and request.remote_addr not in ('127.0.0.1', 'localhost', '::1'):
            state['stream_url'] = f'http://{request.remote_addr}:81/stream'

        if temp_val is not None and updates.get('temp_sensor_connected') is not False:
            state['temperature'] = temp_val
            state['temperature_received_at'] = now
            state['temperature_source'] = source
            clocks['temperature'] = tick
        t_info = f"{temp_val:.1f}°C" if temp_val is not None else "N/A"
        cam_info = 'Connected' if updates.get('camera_connected') else ('Disconnected' if updates.get('camera_connected') is False else 'Waiting')
        temp_info = 'Connected' if updates.get('temp_sensor_connected') else ('Disconnected' if updates.get('temp_sensor_connected') is False else 'Waiting')
        log_event('HARDWARE', f"DS18B20: {temp_info} ({t_info}) | Cam: {cam_info}")
        return snapshot()


@app.route('/api/device-status', methods=['GET', 'POST'])
def device_status_api():
    if request.method == 'POST':
        return jsonify(apply_device_status(body()))
    with LOCK:
        result = snapshot()
        return jsonify(
            temp_sensor_connected=result['temp_sensor_connected'],
            camera_connected=result['camera_connected'],
            hardware_freshness=result['hardware_freshness'],
            hardware_received_at=result['hardware_received_at'],
            stream_url=result['stream_url'],
        )


@app.post('/api/settings')
def settings():
    data = body()
    allowed_settings = {'chick_age_days', 'range_mode', 'test_min', 'test_max', 'heater_mode', 'manual_heater', 'pen_shape'}
    if set(data) - allowed_settings:
        raise ValueError('Unsupported settings field. Send readings to the telemetry API.')
    with LOCK:
        candidate = dict(state)
        if 'pen_shape' in data:
            if data['pen_shape'] not in ('circular', 'rectangular'):
                raise ValueError('Invalid pen_shape. Must be circular or rectangular.')
            candidate['pen_shape'] = data['pen_shape']
        if 'chick_age_days' in data:
            age = data['chick_age_days']
            if type(age) is not int or not 1 <= age <= 365:
                raise ValueError('chick_age_days must be an integer from 1 to 365.')
            candidate['chick_age_days'] = age
        if 'range_mode' in data:
            if data['range_mode'] not in ('test', 'provisional_age'):
                raise ValueError('Invalid range_mode.')
            candidate['range_mode'] = data['range_mode']
        if 'heater_mode' in data:
            if not isinstance(data['heater_mode'], str) or data['heater_mode'] not in ('auto', 'manual'):
                raise ValueError('Invalid heater_mode.')
            candidate['heater_mode'] = data['heater_mode']
        if 'manual_heater' in data:
            if not isinstance(data['manual_heater'], str) or data['manual_heater'] not in ('ON', 'OFF'):
                raise ValueError('manual_heater must be ON or OFF.')
            candidate['manual_heater'] = data['manual_heater']
        for field in ('test_min', 'test_max'):
            if field in data:
                candidate[field] = number(data[field], field, -55, 125)
        if candidate['test_min'] >= candidate['test_max']:
            raise ValueError('test_min must be below test_max.')
        state.update(candidate)
        return jsonify(snapshot())


@app.get('/api/history')
def get_history():
    with LOCK:
        return jsonify(history=list(history))


@app.get('/api/logs')
def get_logs():
    with LOCK:
        return jsonify(logs=list(reversed(event_log)))


@app.post('/api/logs/clear')
def clear_logs():
    with LOCK:
        event_log.clear()
        log_event('SYSTEM', 'Log history cleared by user.')
        return jsonify(status='cleared', logs=list(event_log))


def ingest_telemetry_dict(data):
    """Feed internal or UDP telemetry payloads through standard API validation."""
    with app.test_request_context('/api/telemetry', method='POST', json=data):
        receive(data)


def publish_frame(jpeg_bytes):
    global latest_jpeg
    with FRAME_CONDITION:
        latest_jpeg = jpeg_bytes
        FRAME_CONDITION.notify_all()


def make_status_frame(cv2, np, headline, detail=''):
    frame = np.full((480, 640, 3), (24, 34, 28), dtype=np.uint8)
    with LOCK:
        temp = state['temperature']
        diag = snapshot()['diagnosis']
    temp_text = f'Temp: {temp:.2f} C' if temp is not None else 'Temp: Waiting for DS18B20'
    cv2.putText(frame, 'PoultryGuard V1 - Brooder Vision', (24, 48),
                cv2.FONT_HERSHEY_SIMPLEX, 0.75, (235, 245, 238), 2, cv2.LINE_AA)
    cv2.putText(frame, headline, (24, 210),
                cv2.FONT_HERSHEY_SIMPLEX, 0.70, (110, 231, 183), 2, cv2.LINE_AA)
    if detail:
        cv2.putText(frame, detail[:60], (24, 252),
                    cv2.FONT_HERSHEY_SIMPLEX, 0.52, (200, 214, 205), 1, cv2.LINE_AA)
    cv2.putText(frame, f'{temp_text} | {diag}', (24, 435),
                cv2.FONT_HERSHEY_SIMPLEX, 0.52, (175, 195, 182), 1, cv2.LINE_AA)
    ok, encoded = cv2.imencode('.jpg', frame)
    return encoded.tobytes() if ok else b''


def create_concentric_masks(np, h=480, w=640, r1_ratio=0.32, r2_ratio=0.68):
    cx, cy = w // 2, h // 2
    max_dim = min(w, h)
    r1 = int((max_dim / 2) * r1_ratio)
    r2 = int((max_dim / 2) * r2_ratio)
    y_grid, x_grid = np.ogrid[:h, :w]
    dist = np.sqrt((x_grid - cx) ** 2 + (y_grid - cy) ** 2)
    return dist <= r1, (dist > r1) & (dist <= r2), dist > r2, (cx, cy, r1, r2)


def create_rectangular_masks(np, h=480, w=640, r1_ratio=0.35, r2_ratio=0.75):
    cx, cy = w // 2, h // 2
    w1, h1 = int(w * r1_ratio), int(h * r1_ratio)
    w2, h2 = int(w * r2_ratio), int(h * r2_ratio)
    y_grid, x_grid = np.ogrid[:h, :w]
    in_center = (abs(x_grid - cx) <= w1 // 2) & (abs(y_grid - cy) <= h1 // 2)
    in_mid = (abs(x_grid - cx) <= w2 // 2) & (abs(y_grid - cy) <= h2 // 2) & ~in_center
    in_outer = ~in_center & ~in_mid
    return in_center, in_mid, in_outer, (cx, cy, w1 // 2, w2 // 2)


def udp_discovery_worker():
    """Listen for zero-config ESP32 UDP telemetry broadcasts on port 5005."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(('0.0.0.0', UDP_PORT))
    while True:
        try:
            raw, addr = sock.recvfrom(4096)
            payload = json.loads(raw.decode('utf-8'))
            if isinstance(payload, dict):
                if 'temp_sensor_connected' in payload or 'camera_connected' in payload:
                    if payload.get('camera_connected') is True and 'stream_url' not in payload and addr[0] not in ('127.0.0.1', '::1'):
                        payload['stream_url'] = f'http://{addr[0]}:81/stream'
                    with app.test_request_context('/api/device-status', method='POST', json=payload):
                        apply_device_status(payload)
                else:
                    stream_url = payload.get('stream_url')
                    if not stream_url and addr[0] not in ('127.0.0.1', '::1'):
                        stream_url = f'http://{addr[0]}:81/stream'
                    if isinstance(stream_url, str) and stream_url.startswith(('http://', 'https://')):
                        with LOCK:
                            state['stream_url'] = stream_url
                    if 'temperature' in payload or 'temperature_c' in payload:
                        ingest_telemetry_dict(payload)
        except Exception:
            pass


def iter_mjpeg_frames(url, cv2, np, timeout=5.0):
    """Read multipart MJPEG stream directly over HTTP without buffering lag."""
    with urlopen(url, timeout=timeout) as resp:
        buf = bytearray()
        while True:
            chunk = resp.read(4096)
            if not chunk:
                break
            buf.extend(chunk)
            while True:
                start = buf.find(b'\xff\xd8')
                end = buf.find(b'\xff\xd9', start + 2) if start != -1 else -1
                if start != -1 and end != -1:
                    # Skip any backlog of older frames to eliminate motion reflection delay
                    next_start = buf.find(b'\xff\xd8', end + 2)
                    if next_start != -1:
                        del buf[:next_start]
                        continue
                    jpg = bytes(buf[start:end + 2])
                    del buf[:end + 2]
                    frame = cv2.imdecode(np.frombuffer(jpg, dtype=np.uint8), cv2.IMREAD_COLOR)
                    if frame is not None:
                        yield frame
                else:
                    if len(buf) > 262144:
                        buf.clear()
                    break


def iter_ws_frames(cv2, np):
    """Yield latest decoded frames from active WebSocket client without buffering lag."""
    global ws_latest_frame
    last_processed = None
    while True:
        with WS_FRAME_LOCK:
            if not ws_connected or (monotonic() - ws_last_received > 5.0):
                break
            if ws_latest_frame is None or ws_latest_frame is last_processed:
                WS_FRAME_LOCK.wait(timeout=0.25)
                continue
            raw = ws_latest_frame
            last_processed = raw
        frame = cv2.imdecode(np.frombuffer(raw, dtype=np.uint8), cv2.IMREAD_COLOR)
        if frame is not None:
            yield frame


def cv_stream_worker():
    """Ingest ESP32 camera stream exclusively, run concentric zone CV, and publish annotated MJPEG."""
    import cv2
    import numpy as np

    publish_frame(make_status_frame(cv2, np, 'Waiting for ESP32 Camera Stream...', 'Awaiting WebSocket push or Wi-Fi discovery...'))
    kernel = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (5, 5))
    was_esp_connected = False

    while True:
        with LOCK:
            desired_url = state.get('stream_url')
            pen_shape = state.get('pen_shape', 'circular')

        is_ws = False
        with WS_FRAME_LOCK:
            is_ws = ws_connected and (monotonic() - ws_last_received < 5.0)

        if not is_ws and not desired_url:
            publish_frame(make_status_frame(cv2, np, 'Waiting for ESP32 Camera Stream...', 'Awaiting WebSocket push or Wi-Fi discovery...'))
            sleep(1.0)
            continue

        if pen_shape == 'rectangular':
            mask_heat, mask_mid, mask_outer, (cx, cy, r1, r2) = create_rectangular_masks(np)
        else:
            mask_heat, mask_mid, mask_outer, (cx, cy, r1, r2) = create_concentric_masks(np)

        fgbg = cv2.createBackgroundSubtractorMOG2(history=300, varThreshold=25, detectShadows=False)
        prev_gray = None
        smoothed_score = 0.0
        low_duration = 0.0
        stampede_duration = 0.0
        last_loop = monotonic()
        last_post = 0.0

        stream_gen = iter_ws_frames(cv2, np) if is_ws else iter_mjpeg_frames(desired_url, cv2, np)
        stream_desc = 'WebSocket Push (wss://poultry.intitech.dev/ws/esp32)' if is_ws else desired_url

        try:
            for frame in stream_gen:
                with LOCK:
                    if state.get('pen_shape', 'circular') != pen_shape:
                        break
                    if not is_ws and state.get('stream_url') != desired_url:
                        break
                if not is_ws:
                    with WS_FRAME_LOCK:
                        if ws_connected and (monotonic() - ws_last_received < 2.0):
                            break
                if not was_esp_connected:
                    was_esp_connected = True
                    log_event('CAMERA', f'Camera stream active ({stream_desc})')
                now = monotonic()
                dt = max(1e-4, now - last_loop)
                last_loop = now

                proc_frame = cv2.resize(frame, (640, 480))
                gray = cv2.cvtColor(proc_frame, cv2.COLOR_BGR2GRAY)
                mean_brightness = float(np.mean(gray))
                is_lights_out = mean_brightness < 22.0
                light_status = 'LIGHTS_OUT' if is_lights_out else 'NORMAL'
                if is_lights_out:
                    trigger_web_push('🚨 CRITICAL: Brooder Lights Out!',
                                     'Lighting failure detected. Risk of flock suffocation/trampling. Restore power immediately.',
                                     tag='lighting-outage')

                is_flash = False
                if prev_gray is not None:
                    diff = cv2.absdiff(prev_gray, gray)
                    if np.count_nonzero(diff > 35) > (gray.size * 0.75):
                        is_flash = True
                        fgbg.apply(proc_frame, learningRate=0.7)
                prev_gray = gray

                if is_flash:
                    raw_score = smoothed_score
                    fgmask = np.zeros((480, 640), dtype=np.uint8)
                else:
                    fgmask = fgbg.apply(proc_frame)
                    fgmask = cv2.morphologyEx(fgmask, cv2.MORPH_OPEN, kernel)
                    fgmask = cv2.morphologyEx(fgmask, cv2.MORPH_DILATE, kernel)
                    raw_score = cv2.countNonZero(fgmask) / (fgmask.shape[0] * fgmask.shape[1])

                instant_score = min(1.0, raw_score * 3.5)
                smoothed_score = round(float((0.75 * smoothed_score) + (0.25 * instant_score)), 3)

                fg_heat = np.count_nonzero(fgmask[mask_heat])
                fg_mid = np.count_nonzero(fgmask[mask_mid])
                fg_outer = np.count_nonzero(fgmask[mask_outer])
                total_fg = fg_heat + fg_mid + fg_outer

                if total_fg > 10:
                    heat_ratio = round(fg_heat / total_fg, 2)
                    mid_ratio = round(min(fg_mid / total_fg, max(0.0, 1.0 - heat_ratio)), 2)
                    outer_ratio = round(max(0.0, 1.0 - heat_ratio - mid_ratio), 2)
                else:
                    heat_ratio, mid_ratio, outer_ratio = 0.35, 0.45, 0.20

                left_fg = np.count_nonzero(fgmask[:, :cx])
                right_fg = np.count_nonzero(fgmask[:, cx:])
                asymmetry_index = round(abs(left_fg - right_fg) / max(1, left_fg + right_fg), 2)

                if asymmetry_index >= 0.48 and heat_ratio < 0.60:
                    distribution_status, dist_color = 'ASYMMETRIC_DRAFT_CLUSTER', (0, 165, 255)
                elif heat_ratio >= 0.60:
                    distribution_status, dist_color = 'HEAT_ZONE_HUDDLING', (0, 215, 255)
                elif outer_ratio >= 0.50:
                    distribution_status, dist_color = 'PERIMETER_AVOIDANCE', (0, 0, 255)
                else:
                    distribution_status, dist_color = 'EVEN_DISTRIBUTION', (0, 255, 0)

                if smoothed_score < 0.05:
                    low_duration += dt
                    stampede_duration = max(0.0, stampede_duration - dt * 2)
                elif smoothed_score > 0.45:
                    stampede_duration += dt
                    low_duration = max(0.0, low_duration - dt * 2)
                else:
                    low_duration = max(0.0, low_duration - dt)
                    stampede_duration = max(0.0, stampede_duration - dt)

                if low_duration >= 10.0:
                    current_status, status_color = 'LOW_ACTIVITY', (0, 215, 255)
                elif stampede_duration >= 2.0:
                    current_status, status_color = 'HIGH_ACTIVITY_STAMPEDE', (0, 0, 255)
                    trigger_web_push('⚠️ High Activity / Stampede Detected!',
                                     'Erratic flock agitation detected. Check pen for disturbances or predators.',
                                     tag='stampede-alert')
                else:
                    current_status, status_color = 'NORMAL', (0, 255, 0)

                if now - last_post >= 1.0:
                    with LOCK:
                        state['light_status'] = light_status
                        state['light_brightness'] = round(mean_brightness, 1)
                    try:
                        ingest_telemetry_dict({
                            'activity_score': smoothed_score,
                            'activity_status': current_status,
                            'distribution_status': distribution_status,
                            'huddling_ratio': heat_ratio,
                            'asymmetry_index': asymmetry_index,
                            'zones': {
                                'heat_center': heat_ratio,
                                'comfort_mid': mid_ratio,
                                'outer_wall': outer_ratio,
                            },
                            'source': 'cv',
                        })
                    except Exception:
                        pass
                    last_post = now

                if pen_shape == 'rectangular':
                    cv2.rectangle(proc_frame, (cx - r1, cy - r1), (cx + r1, cy + r1), (0, 165, 255), 2)
                    cv2.rectangle(proc_frame, (cx - r2, cy - r2), (cx + r2, cy + r2), (100, 255, 100), 1)
                else:
                    cv2.circle(proc_frame, (cx, cy), r1, (0, 165, 255), 2)
                    cv2.circle(proc_frame, (cx, cy), r2, (100, 255, 100), 1)

                overlay = proc_frame.copy()
                cv2.rectangle(overlay, (10, 10), (490, 120), (15, 20, 15), -1)
                cv2.addWeighted(overlay, 0.70, proc_frame, 0.30, 0, proc_frame)
                cv2.putText(proc_frame, f'Motion: {smoothed_score:.3f} ({current_status})', (20, 36),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.54, status_color, 2, cv2.LINE_AA)
                cv2.putText(proc_frame, f'Spatial: {distribution_status} [{pen_shape}]', (20, 62),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.54, dist_color, 2, cv2.LINE_AA)
                light_color = (0, 0, 255) if is_lights_out else (120, 230, 140)
                cv2.putText(proc_frame, f'Light: {light_status} (L: {int(mean_brightness)})', (20, 88),
                            cv2.FONT_HERSHEY_SIMPLEX, 0.50, light_color, 1, cv2.LINE_AA)
                cv2.putText(proc_frame, f'Heat: {int(heat_ratio*100)}% | Mid: {int(mid_ratio*100)}% | Wall: {int(outer_ratio*100)}%',
                            (20, 112), cv2.FONT_HERSHEY_SIMPLEX, 0.44, (220, 220, 220), 1, cv2.LINE_AA)

                if is_lights_out:
                    cv2.rectangle(proc_frame, (10, 200), (630, 280), (0, 0, 180), -1)
                    cv2.putText(proc_frame, 'CRITICAL: LIGHTS OUT (RISK OF FLOCK SMOTHERING)', (24, 248),
                                cv2.FONT_HERSHEY_SIMPLEX, 0.65, (255, 255, 255), 2, cv2.LINE_AA)

                ok, encoded = cv2.imencode('.jpg', proc_frame, [int(cv2.IMWRITE_JPEG_QUALITY), 70])
                if ok:
                    publish_frame(encoded.tobytes())
        except Exception:
            pass

        publish_frame(make_status_frame(cv2, np, 'Connecting to ESP32 Camera...', stream_desc))
        with LOCK:
            state['light_status'] = 'NORMAL'
            state['light_brightness'] = None
        if was_esp_connected:
            was_esp_connected = False
            log_event('CAMERA', 'Camera stream disconnected / offline')
            try:
                ingest_telemetry_dict({'activity_status': 'CAMERA_OFFLINE', 'source': 'cv'})
            except Exception:
                pass
        sleep(1.5)


@sock.route('/ws/esp32')
def esp32_ws(ws):
    """Receive bidirectional or outbound push streams from remote ESP32."""
    global ws_latest_frame, ws_connected, ws_last_received
    token = request.args.get('token')
    if token and token != DEVICE_TOKEN:
        log_event('CONNECT', f'ESP32 rejected: Invalid token ({token}) from {request.remote_addr}')
        ws.close(1008, 'Unauthorized')
        return

    client_ip = request.remote_addr or 'remote'
    log_event('CONNECT', f'ESP32 connected via WebSocket push (from {client_ip})')

    with LOCK:
        state['vision_source'] = 'websocket'
        state['stream_url'] = 'wss://poultry.intitech.dev/ws/esp32'
    with WS_FRAME_LOCK:
        ws_connected = True
        ws_last_received = monotonic()
        WS_FRAME_LOCK.notify_all()

    try:
        while True:
            data = ws.receive()
            if data is None:
                break
            now = monotonic()
            ws_last_received = now
            if isinstance(data, (bytes, bytearray)):
                with WS_FRAME_LOCK:
                    ws_latest_frame = bytes(data)
                    WS_FRAME_LOCK.notify_all()
            elif isinstance(data, str):
                try:
                    payload = json.loads(data)
                    if isinstance(payload, dict):
                        if 'temp_sensor_connected' in payload or 'camera_connected' in payload:
                            with app.test_request_context('/api/device-status', method='POST', json=payload):
                                apply_device_status(payload)
                        else:
                            ingest_telemetry_dict(payload)
                except Exception:
                    pass
    except Exception:
        pass
    finally:
        log_event('CONNECT', 'ESP32 WebSocket stream disconnected')
        with WS_FRAME_LOCK:
            ws_connected = False
            ws_latest_frame = None
            WS_FRAME_LOCK.notify_all()


@app.get('/api/stream')
def video_stream():
    def generate():
        if not stream_worker_active:
            import cv2
            import numpy as np
            frame = make_status_frame(cv2, np, 'PoultryGuard Stream Ready', 'Start app.py to enable live CV stream')
            if frame:
                yield b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' + frame + b'\r\n'
            return
        last_sent = None
        while True:
            with FRAME_CONDITION:
                if latest_jpeg is None or latest_jpeg is last_sent:
                    FRAME_CONDITION.wait(timeout=0.5)
                frame = latest_jpeg
            if frame and frame is not last_sent:
                last_sent = frame
                yield b'--frame\r\nContent-Type: image/jpeg\r\n\r\n' + frame + b'\r\n'

    return Response(generate(), mimetype='multipart/x-mixed-replace; boundary=frame')


def start_background_services():
    global stream_worker_active
    stream_worker_active = True
    Thread(target=udp_discovery_worker, daemon=True).start()
    Thread(target=cv_stream_worker, daemon=True).start()


if __name__ == '__main__':
    start_background_services()
    # Local development only. No debug server exposed to the network.
    app.run(host="0.0.0.0", port=5000, debug=False, threaded=True)
