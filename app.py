"""PoultryGuard local prototype: explicit sources and independent freshness."""
from collections import deque
from datetime import datetime, timezone
from math import isfinite
from threading import RLock
from time import monotonic
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)
LOCK = RLock()
STALE_SECONDS = 30
ACTIVITY = {'NORMAL', 'LOW_ACTIVITY', 'HIGH_ACTIVITY_STAMPEDE', 'CAMERA_OFFLINE'}
DISTRIBUTION = {'EVEN_DISTRIBUTION', 'ASYMMETRIC_DRAFT_CLUSTER', 'HEAT_ZONE_HUDDLING', 'PERIMETER_AVOIDANCE'}
VISION_FIELDS = {'activity_score', 'activity_status', 'distribution_status', 'huddling_ratio', 'asymmetry_index', 'zones'}
state = {'temperature': None,
         'activity_score': None, 'activity_status': None,
         'distribution_status': None, 'huddling_ratio': None, 'asymmetry_index': None,
         'zones': None, 'chick_age_days': 3, 'range_mode': 'test',
         'test_min': 32.0, 'test_max': 35.0, 'heater_mode': 'auto', 'manual_heater': 'OFF',
         'stream_url': None,
         'temperature_received_at': None, 'vision_received_at': None,
         'temperature_source': None, 'vision_source': None}
# Each vision field has its own clock: partial posts cannot refresh old metrics.
clocks = {}
history = deque(maxlen=60)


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
    sources = [state[key] for key in ('temperature_source', 'vision_source') if state[key]]
    mode = 'Waiting for data' if not sources else 'Simulation' if set(sources) == {'simulated'} else 'Mixed sources' if 'simulated' in sources else 'Reported hardware/CV data'
    result.update(target_min=low, target_max=high, temperature_status=status,
                  temperature_freshness=temp_freshness, field_freshness=field_freshness,
                  vision_freshness=freshness('vision'), alerts=alerts, mode=mode,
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
            if not isinstance(value, str) or not value.startswith(('http://', 'https://')):
                raise ValueError('stream_url must be a valid http or https URL.')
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


@app.post('/api/settings')
def settings():
    data = body()
    allowed_settings = {'chick_age_days', 'range_mode', 'test_min', 'test_max', 'heater_mode', 'manual_heater'}
    if set(data) - allowed_settings:
        raise ValueError('Unsupported settings field. Send readings to the telemetry API.')
    with LOCK:
        candidate = dict(state)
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


if __name__ == '__main__':
    # Local development only. No debug server exposed to the network.
    app.run(host="0.0.0.0", port=5000, debug=False)
