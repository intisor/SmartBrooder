from datetime import datetime
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)

# In-memory telemetry and brooder configuration state
telemetry_state = {
    # Vision Metrics
    "activity_score": 0.0,
    "activity_status": "NORMAL",
    "distribution_status": "EVEN_DISTRIBUTION",
    "huddling_ratio": 0.35,
    "asymmetry_index": 0.10,
    "zones": {"heat_center": 0.35, "comfort_mid": 0.45, "outer_wall": 0.20},
    # Environmental & Hardware
    "temperature": 33.0,
    "chick_age_days": 3,
    "timestamp": datetime.now().strftime("%d %b %Y, %H:%M:%S"),
    "is_live": False,
    "source": "Simulation",
    "stream_url": "http://127.0.0.1:81/stream",
}

# Rolling 60-point historical telemetry buffer for trend charts
telemetry_history = []


def get_target_temperature_range(age_days):
    """
    Returns (min_temp, max_temp) target based on chick age in days.
    Calibrated against Aviagen Ross 308 & Cobb500 Broiler Management Guides.
    """
    if age_days <= 2:
        return 33.0, 34.5  # Days 1-2: Day-Old Chicks (DOC)
    elif age_days <= 7:
        return 31.0, 33.0  # Days 3-7: Week 1 Early Brooding
    elif age_days <= 14:
        return 29.0, 31.0  # Days 8-14: Week 2 Feathering
    else:
        return 26.0, 28.0  # Days 15-21: Week 3 Grower Stage


def evaluate_brooder_condition():
    """
    Translates raw CV and sensor measurements into actionable farmer advice.
    Returns: (diagnosis_code, farmer_action_message, severity_level)
    """
    temp = telemetry_state["temperature"]
    act_status = telemetry_state["activity_status"]
    dist_status = telemetry_state["distribution_status"]
    huddle = telemetry_state["huddling_ratio"]
    asym = telemetry_state.get("asymmetry_index", 0.0)
    age = telemetry_state["chick_age_days"]

    target_min, target_max = get_target_temperature_range(age)

    # 1. Camera Offline Safety Guard
    if act_status == "CAMERA_OFFLINE":
        return (
            "CAMERA_OFFLINE",
            "Video stream lost. Inspect ESP32-CAM power connection and local Wi-Fi router.",
            "danger",
        )

    # 2. Critical Agitation / Stampede
    if act_status == "HIGH_ACTIVITY_STAMPEDE":
        return (
            "PANIC_STAMPEDE",
            "Erratic flock agitation detected! Inspect coop immediately for predators, rats, or structural disturbances.",
            "danger",
        )

    # 3. Asymmetric Draft Detection (Aviagen/Cobb Canonical Pattern 4)
    if asym >= 0.48 or dist_status == "ASYMMETRIC_DRAFT_CLUSTER":
        return (
            "DRAFT_LEAK_DETECTED",
            "Asymmetric flock clustering detected (Chicks pushed off-center). Inspect curtains or wall seams on the windward side for cold air leaks.",
            "warning",
        )

    # 4. Cold Stress / Excessive Huddling
    if huddle >= 0.60 or dist_status == "HEAT_ZONE_HUDDLING":
        if temp < target_min:
            return (
                "COLD_STRESS_HUDDLING",
                f"Chicks are freezing and clumping under heat lamp (Temp: {temp:.1f}°C < {target_min}°C). Lower heat lamp by 10cm or close side curtains.",
                "warning",
            )
        else:
            return (
                "HUDDLING_DRAFT_RISK",
                f"Chicks are clumping under lamp despite {temp:.1f}°C air reading. Check for cold floor drafts or wet bedding.",
                "warning",
            )

    # 5. Heat Stress / Perimeter Avoidance
    if dist_status == "PERIMETER_AVOIDANCE" or (temp > target_max and huddle < 0.20):
        return (
            "HEAT_STRESS_AVOIDANCE",
            f"Chicks are overheating and fleeing heat zone toward walls (Temp: {temp:.1f}°C > {target_max}°C). Raise heat lamp or increase ventilation.",
            "danger",
        )

    # 6. Sustained Lethargy / Torpor
    if act_status == "LOW_ACTIVITY":
        return (
            "LETHARGY_DEHYDRATION",
            "Sustained flock inactivity. Inspect water fonts for dry blockages and check for chick weakness.",
            "warning",
        )

    # 7. Optimal Brooder Comfort
    return (
        "COMFORT_OPTIMAL",
        f"Optimal brooding conditions for Day {age} chicks. Birds are active, feeding, and dispersed comfortably.",
        "normal",
    )


@app.route("/")
def home():
    diagnosis, action, severity = evaluate_brooder_condition()
    target_min, target_max = get_target_temperature_range(telemetry_state["chick_age_days"])

    return render_template(
        "index.html",
        temperature=telemetry_state["temperature"],
        target_min=target_min,
        target_max=target_max,
        chick_age_days=telemetry_state["chick_age_days"],
        activity=telemetry_state["activity_status"],
        activity_score=telemetry_state["activity_score"],
        distribution_status=telemetry_state["distribution_status"],
        huddling_ratio=telemetry_state["huddling_ratio"],
        zones=telemetry_state["zones"],
        diagnosis=diagnosis,
        action=action,
        severity=severity,
        is_live=telemetry_state["is_live"],
        stream_url=telemetry_state["stream_url"],
        updated_at=telemetry_state["timestamp"],
    )


@app.route("/api/telemetry", methods=["GET"])
def get_telemetry():
    """Returns current telemetry, diagnosis, and prescriptive actions."""
    diagnosis, action, severity = evaluate_brooder_condition()
    target_min, target_max = get_target_temperature_range(telemetry_state["chick_age_days"])

    payload = dict(telemetry_state)
    payload.update({
        "diagnosis": diagnosis,
        "action": action,
        "severity": severity,
        "target_min": target_min,
        "target_max": target_max,
    })
    return jsonify(payload)


@app.route("/api/telemetry", methods=["POST"])
def post_telemetry():
    """Receives JSON telemetry from poultryguard_cv.py or ESP32."""
    data = request.get_json(silent=True) or {}

    if "activity_score" in data:
        telemetry_state["activity_score"] = float(data["activity_score"])
    if "activity_status" in data:
        telemetry_state["activity_status"] = str(data["activity_status"])
    if "distribution_status" in data:
        telemetry_state["distribution_status"] = str(data["distribution_status"])
    if "huddling_ratio" in data:
        telemetry_state["huddling_ratio"] = float(data["huddling_ratio"])
    if "asymmetry_index" in data:
        telemetry_state["asymmetry_index"] = float(data["asymmetry_index"])
    if "zones" in data and isinstance(data["zones"], dict):
        telemetry_state["zones"] = data["zones"]
    if "temperature" in data:
        telemetry_state["temperature"] = float(data["temperature"])

    raw_ts = data.get("timestamp")
    try:
        dt = datetime.fromisoformat(raw_ts) if raw_ts else datetime.now()
        telemetry_state["timestamp"] = dt.strftime("%d %b %Y, %H:%M:%S")
    except Exception:
        telemetry_state["timestamp"] = datetime.now().strftime("%d %b %Y, %H:%M:%S")

    telemetry_state["is_live"] = True
    telemetry_state["source"] = "Top-Down CV Engine"

    diagnosis, action, severity = evaluate_brooder_condition()

    # Append to rolling 60-point history buffer
    telemetry_history.append({
        "timestamp": telemetry_state["timestamp"],
        "temperature": telemetry_state["temperature"],
        "activity_score": telemetry_state["activity_score"],
        "huddling_ratio": telemetry_state["huddling_ratio"],
        "asymmetry_index": telemetry_state["asymmetry_index"],
        "diagnosis": diagnosis,
        "severity": severity,
    })
    if len(telemetry_history) > 60:
        telemetry_history.pop(0)

    return jsonify({
        "status": "success",
        "diagnosis": diagnosis,
        "action": action,
        "severity": severity,
    })


@app.route("/api/history", methods=["GET"])
def get_history():
    """Returns rolling 60-point telemetry history for dashboard charts."""
    return jsonify({"history": telemetry_history})


@app.route("/api/settings", methods=["POST"])
def update_settings():
    """Updates brooding parameters (e.g. chick age in days)."""
    data = request.get_json(silent=True) or {}
    if "chick_age_days" in data:
        telemetry_state["chick_age_days"] = max(1, int(data["chick_age_days"]))
    if "temperature" in data:
        telemetry_state["temperature"] = float(data["temperature"])

    return jsonify({"status": "success", "state": telemetry_state})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
