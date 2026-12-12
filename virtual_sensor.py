
# ============================================================
# SMART FARMING - VIRTUAL IoT SENSOR
# Dual Motor Integration + AI Prediction + Firebase
# ============================================================

import os
import time
import random
import requests
import math
import threading

from datetime import datetime, timezone

import firebase_admin
from firebase_admin import db

from backend.services.motor_safety import validate_motor_command

from backend.services.motor_activity import (
    activity_queue,
    queue_motor_activities,
    motor_activity_worker
)

previous_motor_statuses = None
previous_emergency_active = None

# ============================================================
# 1. CONFIGURATION
# ============================================================

API_URL = os.environ.get(
    "UZHAVANAI_API_URL",
    "http://127.0.0.1:8000/predict"
)

INTERVAL = 30

DEVICE_ID = "BANANA_VIRTUAL_ESP32_01"

API_TIMEOUT = 120

API_KEY = os.environ.get(
    "UZHAVANAI_API_KEY",
    ""
).strip()

MOTOR_STATUS_PATH = "smart_banana/motor_control/status"
MOTOR_BASE_PATH = "smart_banana/motor_control"
MOTOR_POLL_INTERVAL = 1
CONTROLLER_DEVICE_ID = "SIMULATED_DUAL_RELAY_CONTROLLER"
RELAYS = {"relay_1": "Irrigation Pump", "relay_2": "Fertigation Pump"}
STALE_ON_COMMAND_SECONDS = 60
DEFAULT_MAX_RUNTIME_SECONDS = 1800
HARD_MAX_RUNTIME_SECONDS = 10800

MOTOR_COMMAND_PATH = "smart_banana/motor_control/commands"

FIREBASE_DATABASE_URL = (
    "https://uzhavanai-ai-default-rtdb."
    "asia-southeast1.firebasedatabase.app/"
)

# These rates are simulation values per 5-second cycle.
MOTOR_1_MOISTURE_RATE = 0.8
MOTOR_2_MOISTURE_RATE = 0.5
EVAPORATION_RATE = 0.15

# Initial simulated soil moisture
current_moisture = 65.0

motor_1_on = False
motor_2_on = False

# Track whether Firebase readings are available
firebase_connected = False


# ============================================================
# 2. FIREBASE INITIALIZATION
# ============================================================

def initialize_firebase():

    global firebase_connected

    try:

        if not firebase_admin._apps:

            # Reuse your existing backend Firebase configuration.
            from backend.firebase_config import rtdb

            if not firebase_admin._apps:
                raise RuntimeError(
                    "Firebase Admin was not initialized by "
                    "backend/firebase_config.py"
                )

        firebase_connected = True

        print("[FIREBASE] Initialized successfully.")

        return True

    except Exception as error:

        firebase_connected = False

        print("[FIREBASE] Initialization failed:", error)

        return False


# ============================================================
# 3. SENSOR SCENARIOS
# ============================================================

SCENARIOS = [
    "Healthy",
    "Water_Stress",
    "Waterlogging",
    "Acidic_Soil",
    "Alkaline_Soil",
    "High_Salinity",
    "Nitrogen_Deficiency",
    "Phosphorus_Deficiency",
    "Potassium_Deficiency",
    "High_Temperature",
    "Multiple_Issues"
]

WEIGHTS = [
    24, 8, 8, 8, 8, 8, 8, 8, 8, 8, 4
]


# ============================================================
# 4. READ MOTOR STATUS FROM FIREBASE
# ============================================================

def read_motor_status():

    global motor_1_on
    global motor_2_on
    global firebase_connected

    try:

        if not firebase_admin._apps:
            motor_1_on = False
            motor_2_on = False
            firebase_connected = False
            return False, False

        status = db.reference(
            MOTOR_STATUS_PATH
        ).get() or {}

        commands = db.reference(
            MOTOR_COMMAND_PATH
        ).get() or {}

        # Emergency stop takes priority.
        emergency = commands.get("emergency_stop") or {}

        if emergency.get("active")  is not False:

            motor_1_on = False
            motor_2_on = False

            firebase_connected = True

            return False, False

        relay_1 = status.get("relay_1") or {}
        relay_2 = status.get("relay_2") or {}

        # Only confirmed simulated states are accepted.
        motor_1_on = (
            relay_1.get("state") == "ON"
            and relay_1.get("confirmed") is True
            and relay_1.get("simulated") is True
        )

        motor_2_on = (
            relay_2.get("state") == "ON"
            and relay_2.get("confirmed") is True
            and relay_2.get("simulated") is True
        )

        firebase_connected = True

        return motor_1_on, motor_2_on

    except Exception as error:

        print("[FIREBASE] Motor status read failed:", error)

        firebase_connected = False

        # Fail-safe simulation behavior.
        motor_1_on = False
        motor_2_on = False

        return False, False


# ============================================================
# 5. SIMULATE IRRIGATION
# ============================================================

def simulate_irrigation():

    global current_moisture

    motor_1, motor_2 = read_motor_status()

    if motor_1:
        current_moisture += MOTOR_1_MOISTURE_RATE

    if motor_2:
        current_moisture += MOTOR_2_MOISTURE_RATE

    if not motor_1 and not motor_2:
        current_moisture -= EVAPORATION_RATE

    # Natural sensor variation
    current_moisture += random.uniform(-0.1, 0.1)

    # Keep moisture within sensor limits
    current_moisture = max(
        0,
        min(100, current_moisture)
    )

    return round(current_moisture, 2)


# ============================================================
# 6. GENERATE SEVEN SENSOR READINGS
# ============================================================

def generate_sensor_readings():

    scenario = random.choices(
        SCENARIOS,
        weights=WEIGHTS,
        k=1
    )[0]

    # Moisture is controlled by motor simulation.
    moisture = simulate_irrigation()

    # Other soil parameters remain scenario-based.
    temperature = random.uniform(24, 32)
    ec = random.uniform(0.5, 1.5)
    ph = random.uniform(5.8, 7.2)

    nitrogen = random.uniform(100, 220)
    phosphorus = random.uniform(20, 65)
    potassium = random.uniform(200, 420)

    # Scenario adjustments
    if scenario == "Water_Stress":

        temperature = random.uniform(29, 34)

    elif scenario == "Waterlogging":

        # Moisture is intentionally not overwritten.
        pass

    elif scenario == "Acidic_Soil":

        ph = random.uniform(4.5, 5.4)

    elif scenario == "Alkaline_Soil":

        ph = random.uniform(7.6, 8.5)

    elif scenario == "High_Salinity":

        ec = random.uniform(2.01, 2.5)

    elif scenario == "Nitrogen_Deficiency":

        nitrogen = random.uniform(50, 99)

    elif scenario == "Phosphorus_Deficiency":

        phosphorus = random.uniform(10, 19)

    elif scenario == "Potassium_Deficiency":

        potassium = random.uniform(100, 199)

    elif scenario == "High_Temperature":

        temperature = random.uniform(36, 42)

    elif scenario == "Multiple_Issues":

        potassium = random.uniform(100, 199)

    # Measurement variation
    temperature += random.uniform(-0.3, 0.3)
    ec += random.uniform(-0.03, 0.03)
    ph += random.uniform(-0.05, 0.05)

    nitrogen += random.uniform(-2, 2)
    phosphorus += random.uniform(-1, 1)
    potassium += random.uniform(-3, 3)

    readings = {

        "Moisture_Percentage": round(
            max(0, min(100, moisture)), 2
        ),

        "Temperature_C": round(
            max(-10, min(70, temperature)), 2
        ),

        "EC_Value": round(
            max(0, ec), 3
        ),

        "pH_Level": round(
            max(0, min(14, ph)), 2
        ),

        "Nitrogen_mg_kg": round(
            max(0, nitrogen), 2
        ),

        "Phosphorus_mg_kg": round(
            max(0, phosphorus), 2
        ),

        "Potassium_mg_kg": round(
            max(0, potassium), 2
        )
    }

    return readings, scenario


# ============================================================
# 7. SEND SENSOR DATA TO FASTAPI
# ============================================================

def send_to_api(readings):

    payload = {
        "device_id": DEVICE_ID,
        **readings
    }

    try:
        response = requests.post(
                API_URL,
                json=payload,
                headers={
                "X-API-Key": API_KEY
        } if API_KEY else {},
        timeout=API_TIMEOUT
        )

        response.raise_for_status()

        return response.json()

    except requests.exceptions.ConnectionError:

        print("\nERROR: Cannot connect to FastAPI.")
        print("Check whether the backend is running.")

        return None

    except requests.exceptions.Timeout:

        print("\nERROR: FastAPI request timed out.")

        return None

    except requests.exceptions.HTTPError as error:

        print("\nAPI ERROR:", error.response.status_code)
        print("Response:", error.response.text)

        return None

    except requests.exceptions.RequestException as error:

        print("\nREQUEST ERROR:", error)

        return None

    except ValueError:

        print("\nERROR: Invalid JSON response from FastAPI.")

        return None


# ============================================================
# 8. DISPLAY SENSOR READINGS AND AI RESPONSE
# ============================================================

def display_readings(readings, scenario, result):

    print("\n" + "=" * 65)

    print("SMART BANANA FARMING - VIRTUAL IoT SENSOR")

    print("=" * 65)

    print("Device ID:", DEVICE_ID)

    print(
        "Time:",
        datetime.now(timezone.utc).isoformat()
    )

    print("\nSOIL SENSOR READINGS")

    print("-" * 45)

    print("Moisture    :", readings["Moisture_Percentage"], "%")
    print("Temperature :", readings["Temperature_C"], "C")
    print("EC          :", readings["EC_Value"], "mS/cm")
    print("pH          :", readings["pH_Level"])
    print("Nitrogen    :", readings["Nitrogen_mg_kg"], "mg/kg")
    print("Phosphorus  :", readings["Phosphorus_mg_kg"], "mg/kg")
    print("Potassium   :", readings["Potassium_mg_kg"], "mg/kg")

    print("\nVIRTUAL MOTOR STATUS")

    print("-" * 45)

    print(
        "Motor 1 (Irrigation Pump) :",
        "ON" if motor_1_on else "OFF"
    )

    print(
        "Motor 2 (Secondary Pump) :",
        "ON" if motor_2_on else "OFF"
    )

    print(
        "Firebase Connection      :",
        "CONNECTED" if firebase_connected else "UNAVAILABLE"
    )

    print("\nSIMULATED CONDITION:", scenario)

    print("\nAI/ML PREDICTION")

    print("-" * 45)

    if result is None:

        print("Prediction unavailable.")
        print("Check FastAPI connection.")

    else:

        print("API Status       :", result.get("status"))

        print("Predicted Issue  :", result.get("prediction"))

        print("AI Confidence    :", result.get("confidence"), "%")

        print("\nTOP 3 PREDICTIONS")

        for item in result.get("top_predictions", []):

            print(
                f"  {item.get('condition')}: "
                f"{item.get('probability')}%"
            )

        health = result.get("soil_health", {})

        print("\nSOIL HEALTH")

        print("Score :", health.get("score"), "/ 100")
        print("Status:", health.get("status"))

        print("\nFARMING RECOMMENDATION")

        print(result.get("recommendation"))

        database = result.get("database", {})

        print("\nFIREBASE DATABASE STATUS")

        print(
            "Realtime Database:",
            database.get("realtime_database")
        )

        print(
            "Cloud Firestore:",
            database.get("cloud_firestore")
        )

    print("\n" + "=" * 65)




# ============================================================
# DUAL RELAY CONTROLLER - FIREBASE COMMAND PROCESSING
# ============================================================


def _parse_iso_utc(value):
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
        if parsed.tzinfo is None:
            return None
        return parsed.astimezone(timezone.utc)
    except (ValueError, TypeError):
        return None


def _is_stale_on_command(command, now):
    expires_at = _parse_iso_utc(command.get("expires_at"))
    if expires_at is not None and now > expires_at:
        return True

    updated_at = _parse_iso_utc(command.get("updated_at"))
    if updated_at is None:
        return True

    age = (now - updated_at).total_seconds()
    return age < -5 or age > STALE_ON_COMMAND_SECONDS


def apply_motor_commands_state(data, now=None):
    """Pure atomic state transition for simulated dual-relay controller."""
    data = dict(data or {})

    commands = dict(data.get("commands") or {})
    statuses = dict(data.get("status") or {})

    emergency = commands.get("emergency_stop") or {}

    emergency_active = (
        emergency.get("active") is not False
    )

    now = now or datetime.now(timezone.utc)
    timestamp = now.isoformat()

    # Independent motor controller heartbeat.
    data["controller_heartbeat"] = {
        "device_id": CONTROLLER_DEVICE_ID,
        "timestamp": timestamp,
        "mode": "SIMULATION",
        "simulated": True,
        "state": "Running"
    }

    def update_status(
        relay_id,
        target_state,
        command_id,
        rejected=False,
        reason="",
        command_source=None,
        max_runtime_seconds=None
    ):

        previous = statuses.get(relay_id) or {}

        previous_state = previous.get("state", "OFF")

        started_at = previous.get("started_at")
        stopped_at = previous.get("stopped_at")
        runtime = previous.get("runtime_seconds", 0)
        stored_source = previous.get("command_source", "manual")
        stored_max_runtime = previous.get(
            "max_runtime_seconds",
            DEFAULT_MAX_RUNTIME_SECONDS
        )

        state_changed_at = previous.get(
            "state_changed_at",
            timestamp
        )

        # Motor starts.
        if target_state == "ON" and previous_state != "ON":

            started_at = timestamp
            stopped_at = None
            runtime = 0
            state_changed_at = timestamp
            stored_source = command_source or "manual"
            if (
                isinstance(max_runtime_seconds, (int, float))
                and max_runtime_seconds > 0
            ):
                stored_max_runtime = min(
                    int(max_runtime_seconds),
                    HARD_MAX_RUNTIME_SECONDS
                )
            else:
                stored_max_runtime = DEFAULT_MAX_RUNTIME_SECONDS

        # Calculate running duration.
        elif previous_state == "ON" and started_at:

            start = _parse_iso_utc(started_at)
            if start is not None:
                runtime = max(0, int((now - start).total_seconds()))
            else:
                runtime = 0

        # Motor stops.
        if target_state == "OFF" and previous_state == "ON":

            stopped_at = timestamp
            state_changed_at = timestamp
            if command_source:
                stored_source = command_source

        statuses[relay_id] = {
            "relay_id": relay_id,
            "name": RELAYS[relay_id],
            "device_id": CONTROLLER_DEVICE_ID,
            "state": target_state,
            "confirmed": True,
            "last_command_id": command_id,
            "command_source": stored_source,
            "max_runtime_seconds": stored_max_runtime,
            "updated_at": timestamp,
            "state_changed_at": state_changed_at,
            "started_at": started_at,
            "stopped_at": stopped_at,
            "runtime_seconds": runtime,
            "simulated": True,
            "mode": "SIMULATION",
            "rejected": rejected,
            "rejection_reason": reason
        }

    # =====================================
    # 1. EMERGENCY STOP
    # =====================================

    if emergency_active:

        for relay_id in RELAYS:

            command = commands.get(relay_id) or {}

            command_id = (
                command.get("command_id")
                or emergency.get("command_id")
                or "SAFETY_STOP"
            )

            update_status(
                relay_id,
                "OFF",
                command_id
            )

            if command.get("desired_state") is True:

                commands[relay_id] = {
                    **command,
                    "desired_state": False
                }

        data["commands"] = commands
        data["status"] = statuses

        return data

    # =====================================
    # 2. RECOVER UNSAFE DUAL ON STATE
    # =====================================

    if all(
        (statuses.get(r) or {}).get("state") == "ON"
        for r in RELAYS
    ):

        for relay_id in RELAYS:

            command = commands.get(relay_id) or {}

            command_id = (
                command.get("command_id")
                or "SAFETY_STOP"
            )

            update_status(
                relay_id,
                "OFF",
                command_id,
                True,
                "Unsafe simultaneous operation"
            )

            commands[relay_id] = {
                **command,
                "command_id": command_id,
                "desired_state": False
            }

        data["commands"] = commands
        data["status"] = statuses

        return data

    # =====================================
    # 3. PROCESS OFF COMMANDS FIRST
    # =====================================

    for relay_id in RELAYS:

        command = commands.get(relay_id) or {}
        previous = statuses.get(relay_id) or {}

        command_id = command.get("command_id")

        if not command_id:
            continue

        if command.get("desired_state") is not False:
            continue

        if (
            previous.get("last_command_id") == command_id
            and previous.get("state") == "OFF"
            and previous.get("confirmed") is True
            and previous.get("simulated") is True
        ):
            continue

        update_status(
            relay_id,
            "OFF",
            command_id,
            command_source=command.get("source")
        )

    # =====================================
    # 4. PROCESS ON COMMANDS
    # =====================================

    for relay_id in RELAYS:

        command = commands.get(relay_id) or {}
        previous = statuses.get(relay_id) or {}

        command_id = command.get("command_id")

        if not command_id:
            continue

        if command.get("desired_state") is not True:
            continue

        # Do not replay acknowledged commands.
        if (
            previous.get("last_command_id") == command_id
            and previous.get("confirmed") is True
        ):
            continue

        other_relay = (
            "relay_2"
            if relay_id == "relay_1"
            else "relay_1"
        )

        other_status = statuses.get(other_relay) or {}

        reason = ""

        if _is_stale_on_command(command, now):
            reason = "Stale or expired ON command rejected"

        elif (
            command.get("source") == "scheduler"
            and (
                command.get("simulated") is not True
                or command.get("mode") != "SIMULATION"
            )
        ):
            reason = "Scheduler command must specify SIMULATION mode"

        # Other motor must be confirmed OFF.
        elif (
            other_status.get("state") != "OFF"
            or other_status.get("confirmed") is not True
            or other_status.get("simulated") is not True
        ):

            reason = "Other pump is running or unconfirmed"

        if reason:

            # Reject ONLY the requested pump.
            update_status(
                relay_id,
                "OFF",
                command_id,
                True,
                reason,
                command_source=command.get("source")
            )

            # Cancel the rejected request.
            commands[relay_id] = {
                **command,
                "desired_state": False,
                "rejected": True,
                "rejection_reason": reason
            }

            continue

        # Start the requested motor.
        update_status(
            relay_id,
            "ON",
            command_id,
            command_source=command.get("source", "manual"),
            max_runtime_seconds=command.get("max_runtime_seconds")
        )

    # =====================================
    # 5. UPDATE RUNNING MOTOR DURATION, WATCHDOG & STATUS HEARTBEAT
    # =====================================

    for relay_id in RELAYS:

        status = statuses.get(relay_id) or {}

        if status.get("state") == "ON":

            update_status(
                relay_id,
                "ON",
                status.get("last_command_id")
            )

            updated_status = statuses.get(relay_id) or {}
            elapsed = updated_status.get("runtime_seconds", 0)
            limit = min(
                int(updated_status.get("max_runtime_seconds") or DEFAULT_MAX_RUNTIME_SECONDS),
                HARD_MAX_RUNTIME_SECONDS
            )
            if elapsed >= limit:
                watchdog_cmd_id = f"WATCHDOG_OFF_{int(now.timestamp())}"
                update_status(
                    relay_id,
                    "OFF",
                    watchdog_cmd_id,
                    True,
                    f"Controller runtime watchdog cut-off ({limit}s)"
                )
                command = commands.get(relay_id) or {}
                commands[relay_id] = {
                    **command,
                    "command_id": watchdog_cmd_id,
                    "desired_state": False,
                    "rejected": True,
                    "rejection_reason": f"Controller runtime watchdog cut-off ({limit}s)",
                    "updated_at": timestamp
                }
        elif status.get("confirmed") is True:
            # Keep idle relay status timestamp fresh while controller is alive
            statuses[relay_id] = {
                **status,
                "updated_at": timestamp
            }

    data["commands"] = commands
    data["status"] = statuses

    return data


def process_motor_commands():
    """Atomic simulated motor control with pump interlocking and watchdog."""
    global previous_motor_statuses, previous_emergency_active

    def apply_commands(data):
        return apply_motor_commands_state(data)

    # Execute transaction and report any failure.
    try:

        result = db.reference(
            MOTOR_BASE_PATH
        ).transaction(apply_commands)

        statuses = result.get("status") or {}

        commands = result.get("commands") or {}

        emergency = commands.get("emergency_stop") or {}

        emergency_active = (
            emergency.get("active") is not False
        )

        if previous_motor_statuses is not None:

            queue_motor_activities(
                previous_motor_statuses,
                statuses,
                emergency_active
            )

        if (
            previous_emergency_active is not None
            and emergency_active != previous_emergency_active
        ):
            e_cmd_id = emergency.get("command_id") or datetime.now(timezone.utc).isoformat()
            try:
                activity_queue.put_nowait({
                    "event_type": "EMERGENCY_STOP" if emergency_active else "EMERGENCY_RESET",
                    "title": "Emergency Stop Activated" if emergency_active else "Emergency Stop Reset",
                    "source_id": f"{'estop' if emergency_active else 'ereset'}:{e_cmd_id}",
                    "description": (
                        "Emergency safety lockout activated. Both pumps forced OFF."
                        if emergency_active
                        else "Emergency safety lockout released. Both pumps remain OFF."
                    ),
                    "status": "Emergency Stopped" if emergency_active else "Completed",
                    "source": "Emergency Safety Controller",
                    "occurred_at": datetime.now(timezone.utc),
                    "metadata": {
                        "command_id": e_cmd_id,
                        "emergency_active": emergency_active
                    }
                })
            except Exception as q_err:
                print("[EMERGENCY ACTIVITY QUEUE ERROR]", repr(q_err), flush=True)

        previous_emergency_active = emergency_active

        previous_motor_statuses = {
            relay_id: dict(status)
            for relay_id, status in statuses.items()
            if isinstance(status, dict)
        }


        print(
            "[MOTOR] "
            f"Pump 1: {statuses.get('relay_1', {}).get('state')} | "
            f"Pump 2: {statuses.get('relay_2', {}).get('state')}",
            flush=True
        )

    except Exception as error:

        print(
            "[MOTOR TRANSACTION ERROR]",
            repr(error),
            flush=True
        )

        raise


# ============================================================
# 9. MAIN PROGRAM
# ============================================================

def motor_controller_worker(stop_event):
    """Poll commands independently of slow sensor/API/database requests."""
    print("[MOTOR] Independent controller started", flush=True)
    while not stop_event.is_set():
        try:
            process_motor_commands()
        except Exception as error:
            print("[MOTOR CONTROLLER ERROR]", repr(error), flush=True)
        stop_event.wait(MOTOR_POLL_INTERVAL)


def main():
    print("\nSMART BANANA FARMING - COMBINED SENSOR AND MOTOR CONTROLLER")
    print("Sensor device:", DEVICE_ID)
    print("Prediction API:", API_URL)
    print("Sensor interval:", INTERVAL, "seconds")
    print("Motor command polling:", MOTOR_POLL_INTERVAL, "second(s)")
    print("Press CTRL+C to stop.\n")

    if not initialize_firebase():
        raise RuntimeError("Firebase initialization failed. Check backend/firebase_config.py")

    stop_event = threading.Event()
    activity_thread = threading.Thread(
    target=motor_activity_worker,
    args=(stop_event,),
    name="motor-activity-logger",
    daemon=True
    )

    activity_thread.start()
    motor_thread = threading.Thread(
        target=motor_controller_worker,
        args=(stop_event,),
        name="motor-controller",
        daemon=True,
    )
    motor_thread.start()

    count = 0
    try:
        while True:
            count += 1
            print("\nREADING NUMBER:", count)
            try:
                readings, scenario = generate_sensor_readings()
                result = send_to_api(readings)
                display_readings(readings, scenario, result)
            except Exception as error:
                print("[SENSOR ERROR]", repr(error), flush=True)
            stop_event.wait(INTERVAL)
    finally:

        stop_event.set()

        motor_thread.join(timeout=3)

        activity_thread.join(timeout=10)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        print("\nCombined sensor and motor controller stopped.")
