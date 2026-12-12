import os
import sys
import time
import signal
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PYTHON = sys.executable
PORT = os.environ.get("PORT", "8000")

processes = []
stopping = False


def start_service(name, command, env=None):
    print(f"[CLOUD] Starting {name}", flush=True)

    process = subprocess.Popen(
        command,
        cwd=ROOT,
        env=env or os.environ.copy()
    )

    processes.append((name, process))
    return process


def shutdown(*args):
    global stopping
    stopping = True


signal.signal(signal.SIGTERM, shutdown)
signal.signal(signal.SIGINT, shutdown)

try:
    # Start FastAPI backend
    start_service(
        "FastAPI Backend",
        [
            PYTHON, "-u", "-m", "uvicorn",
            "backend.main:app",
            "--host", "0.0.0.0",
            "--port", PORT,
            "--workers", "1"
        ]
    )

    # Wait until backend is ready
    import requests

    base_url = f"http://127.0.0.1:{PORT}"

    for attempt in range(120):
        if stopping:
            raise SystemExit(0)

        if processes[0][1].poll() is not None:
            raise RuntimeError("Backend exited")

        try:
            response = requests.get(
                f"{base_url}/health",
                timeout=2
            )

            if response.status_code == 200:
                print("[CLOUD] Backend ready", flush=True)
                break

        except requests.RequestException:
            pass

        time.sleep(2)

    else:
        raise RuntimeError("Backend startup timeout")

    # Configure virtual sensor
    sensor_env = os.environ.copy()
    sensor_env["UZHAVANAI_API_URL"] = (
        f"{base_url}/predict"
    )

    # Start virtual sensor and motor simulator
    start_service(
        "Virtual ESP32 and Motor Controller",
        [PYTHON, "-u", "virtual_sensor.py"],
        sensor_env
    )

    # Start farm scheduler
    start_service(
        "Farm Scheduler",
        [PYTHON, "-u", "run_farm_scheduler.py"]
    )

    print("[CLOUD] All services started", flush=True)

    # Monitor child processes
    while not stopping:
        for name, process in processes:
            if process.poll() is not None:
                raise RuntimeError(
                    f"{name} stopped unexpectedly"
                )

        time.sleep(2)

finally:
    print("[CLOUD] Stopping services", flush=True)

    for name, process in reversed(processes):
        if process.poll() is None:
            process.terminate()

    for name, process in reversed(processes):
        try:
            process.wait(timeout=10)
        except subprocess.TimeoutExpired:
            process.kill()
            process.wait()