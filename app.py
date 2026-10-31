from datetime import datetime
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)

# In-memory telemetry cache shared across endpoints
telemetry_state = {
    "activity_score": 0.0,
    "activity_status": "NORMAL",
    "timestamp": datetime.now().strftime("%d %b %Y, %H:%M:%S"),
    "temperature": 32.5,  # Baseline target for brooder
    "is_live": False,
    "source": "Simulation",
    "stream_url": "http://127.0.0.1:81/stream",
}


@app.route("/")
def home():
    alerts = []
    # Dynamic alert generation based on telemetry state
    if telemetry_state["activity_status"] == "LOW_ACTIVITY":
        alerts.append({
            "level": "warning",
            "message": "Unusual Flock Inactivity",
            "detail": f"Activity score dropped to {telemetry_state['activity_score']:.3f}. Check heating and chick comfort.",
        })
    elif telemetry_state["activity_status"] == "HIGH_ACTIVITY_STAMPEDE":
        alerts.append({
            "level": "danger",
            "message": "Flock Agitation / Stampede Alert",
            "detail": f"High activity detected ({telemetry_state['activity_score']:.3f}). Check for predators or overheating.",
        })
    elif telemetry_state["activity_status"] == "CAMERA_OFFLINE":
        alerts.append({
            "level": "danger",
            "message": "Camera Feed Offline",
            "detail": "Video signal lost. Check ESP32-CAM power and Wi-Fi connection.",
        })

    return render_template(
        "index.html",
        temperature=telemetry_state["temperature"],
        activity=telemetry_state["activity_status"],
        activity_score=telemetry_state["activity_score"],
        is_live=telemetry_state["is_live"],
        stream_url=telemetry_state["stream_url"],
        updated_at=telemetry_state["timestamp"],
        alerts=alerts,
    )


@app.route("/api/telemetry", methods=["GET"])
def get_telemetry():
    """Returns current telemetry state for real-time frontend polling."""
    return jsonify(telemetry_state)


@app.route("/api/telemetry", methods=["POST"])
def post_telemetry():
    """Receives JSON telemetry from poultryguard_cv.py or ESP32."""
    data = request.get_json(silent=True) or {}

    if "activity_score" in data:
        telemetry_state["activity_score"] = float(data["activity_score"])
    if "activity_status" in data:
        telemetry_state["activity_status"] = str(data["activity_status"])
    if "temperature" in data:
        telemetry_state["temperature"] = float(data["temperature"])

    raw_ts = data.get("timestamp")
    try:
        dt = datetime.fromisoformat(raw_ts) if raw_ts else datetime.now()
        telemetry_state["timestamp"] = dt.strftime("%d %b %Y, %H:%M:%S")
    except Exception:
        telemetry_state["timestamp"] = datetime.now().strftime("%d %b %Y, %H:%M:%S")

    telemetry_state["is_live"] = True
    telemetry_state["source"] = "OpenCV Live Engine"

    return jsonify({"status": "success", "state": telemetry_state})


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)
