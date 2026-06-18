"""
KNIME TRIGGER API
-------------------
This Flask app runs on your WINDOWS HOST machine directly (NOT inside
Docker), because it needs to launch a local .bat file that runs KNIME,
which is also installed on the Windows host.

Docker containers (Airflow) reach this API over your host's LAN/loopback
IP using host.docker.internal (built into Docker Desktop for Windows).

Run it with:
    python knime_api.py

It will listen on http://0.0.0.0:5005

Endpoints:
    GET  /health            -> quick check that the API is alive
    POST /run-knime          -> launches run_knime_workflow.bat
                                 (requires header X-API-KEY matching
                                 KNIME_API_SECRET from your .env)
"""

import os
import subprocess
import threading
import time
from flask import Flask, request, jsonify
from dotenv import load_dotenv

load_dotenv()

app = Flask(__name__)

KNIME_API_SECRET = os.getenv("KNIME_API_SECRET", "")
KNIME_BAT_PATH = os.getenv("KNIME_BAT_PATH", r"C:\EPADS_Project\knime_trigger_api\run_knime_workflow.bat")

# Simple in-memory job state so the dashboard / Airflow can poll status
# instead of just guessing. Good enough for a single-machine setup.
job_state = {
    "status": "idle",       # idle | running | success | failed
    "last_run_started": None,
    "last_run_finished": None,
    "last_return_code": None,
    "last_error": None,
}
job_lock = threading.Lock()


def _run_bat_file():
    with job_lock:
        job_state["status"] = "running"
        job_state["last_run_started"] = time.strftime("%Y-%m-%d %H:%M:%S")
        job_state["last_error"] = None

    try:
        # shell=True is required to execute a .bat file directly on Windows.
        result = subprocess.run(
            [KNIME_BAT_PATH],
            shell=True,
            capture_output=True,
            text=True,
            timeout=3600  # 1 hour safety timeout - adjust if your workflow is longer
        )
        with job_lock:
            job_state["last_return_code"] = result.returncode
            job_state["status"] = "success" if result.returncode == 0 else "failed"
            if result.returncode != 0:
                job_state["last_error"] = result.stderr[-2000:]  # keep it short
            job_state["last_run_finished"] = time.strftime("%Y-%m-%d %H:%M:%S")

    except subprocess.TimeoutExpired:
        with job_lock:
            job_state["status"] = "failed"
            job_state["last_error"] = "KNIME workflow timed out after 1 hour."
            job_state["last_run_finished"] = time.strftime("%Y-%m-%d %H:%M:%S")

    except Exception as e:
        with job_lock:
            job_state["status"] = "failed"
            job_state["last_error"] = str(e)
            job_state["last_run_finished"] = time.strftime("%Y-%m-%d %H:%M:%S")


@app.route("/health", methods=["GET"])
def health():
    return jsonify({"ok": True, "service": "knime-trigger-api"}), 200


@app.route("/status", methods=["GET"])
def status():
    with job_lock:
        return jsonify(job_state), 200


@app.route("/run-knime", methods=["POST"])
def run_knime():
    api_key = request.headers.get("X-API-KEY", "")
    if not KNIME_API_SECRET or api_key != KNIME_API_SECRET:
        return jsonify({"ok": False, "error": "Unauthorized - bad or missing X-API-KEY"}), 401

    with job_lock:
        if job_state["status"] == "running":
            return jsonify({"ok": False, "error": "A KNIME run is already in progress."}), 409

    if not os.path.exists(KNIME_BAT_PATH):
        return jsonify({"ok": False, "error": f"Bat file not found at {KNIME_BAT_PATH}"}), 500

    # Run the bat file in a background thread so the HTTP call returns
    # immediately; Airflow/the dashboard can poll /status afterward.
    thread = threading.Thread(target=_run_bat_file, daemon=True)
    thread.start()

    return jsonify({"ok": True, "message": "KNIME workflow launched.", "status": "running"}), 202


if __name__ == "__main__":
    # 0.0.0.0 so Docker containers (Airflow) can reach it via
    # host.docker.internal:5005
    app.run(host="0.0.0.0", port=5005)
