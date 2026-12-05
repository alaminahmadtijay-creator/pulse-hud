import os
import json
import time
import signal
import psutil
from flask import Flask, Response, jsonify, render_template, request
from telemetry import SystemTelemetry
from telemetry_db import TelemetryStore
from alerts import AlertEngine

app = Flask(__name__)
collector = SystemTelemetry()
store = TelemetryStore(db_path="pulse_hud.db", max_rows=7200)
alerter = AlertEngine(
    webhook_url=os.environ.get("PULSE_WEBHOOK_URL", ""),
    cpu_thresh=float(os.environ.get("PULSE_CPU_ALERT", "85")),
    temp_thresh=float(os.environ.get("PULSE_TEMP_ALERT", "80")),
    mem_thresh=float(os.environ.get("PULSE_MEM_ALERT", "88")),
)


@app.route("/")
def index():
    return render_template("index.html")


@app.route("/api/stats")
def api_stats():
    snap = collector.snapshot()
    store.record(snap)
    alerts = alerter.evaluate(snap)
    return jsonify({"snapshot": snap, "alerts": alerts})


@app.route("/api/history")
def api_history():
    minutes = max(1, min(1440, int(request.args.get("minutes", 15))))
    return jsonify({"minutes": minutes, "samples": store.query_since(minutes=minutes)})


@app.route("/api/stream")
def api_stream():
    def event_stream():
        while True:
            snap = collector.snapshot()
            store.record(snap)
            alerts = alerter.evaluate(snap)
            payload = json.dumps({"snapshot": snap, "alerts": alerts})
            yield f"data: {payload}\n\n"
            time.sleep(1.0)

    return Response(event_stream(), mimetype="text/event-stream")


@app.route("/api/kill/<int:pid>", methods=["POST"])
def api_kill(pid):
    if pid <= 1 or pid == os.getpid():
        return jsonify({"ok": False, "error": "Protected system or daemon PID"}), 403
    try:
        proc = psutil.Process(pid)
        name = proc.name()
        proc.send_signal(signal.SIGTERM)
        return jsonify({"ok": True, "message": f"SIGTERM sent to {name} (PID {pid})"})
    except psutil.NoSuchProcess:
        return jsonify({"ok": False, "error": f"PID {pid} no longer exists"}), 404
    except psutil.AccessDenied:
        return jsonify({"ok": False, "error": f"Permission denied for PID {pid}"}), 403


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5050, debug=False, threaded=True)