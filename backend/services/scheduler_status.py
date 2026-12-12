
from datetime import datetime, timezone

from firebase_admin import firestore

try:
    from backend.firebase_config import rtdb, firestore_db
except ModuleNotFoundError as exc:
    if exc.name != "backend":
        raise
    from firebase_config import rtdb, firestore_db


COLLECTION = "farm_system_status"

DOCUMENT = "background_scheduler"

HEARTBEAT_TIMEOUT = 45

CONTROLLER_TIMEOUT = 10


# ==========================================
# 1. SCHEDULER STATUS REFERENCE
# ==========================================

def get_status_reference():

    return (
        firestore_db
        .collection(COLLECTION)
        .document(DOCUMENT)
    )


# ==========================================
# 2. PUBLISH SCHEDULER HEARTBEAT
# ==========================================

def publish_scheduler_status(
    state="Running",
    result=None,
    error=None,
    mode=None,
    automatic_execution=None
):

    result = result or {}

    resolved_mode = mode or result.get("mode") or "MONITOR_ONLY"
    resolved_auto = (
        bool(automatic_execution)
        if automatic_execution is not None
        else bool(result.get("automatic_execution", False))
    )

    data = {
        "state": state,

        "mode": resolved_mode,

        "heartbeat": firestore.SERVER_TIMESTAMP,

        "date": result.get("date"),

        "schedule_count": result.get(
            "schedule_count"
        ),

        "device_online": result.get(
            "device_online"
        ),

        "sensor_fresh": result.get(
            "sensor_fresh"
        ),

        "decisions": result.get(
            "decisions", []
        ),

        "active_operation": result.get(
            "active_operation"
        ),

        "automatic_execution": resolved_auto,

        "physical_operation": False,

        "error": error
    }

    get_status_reference().set(
        data,
        retry=None,
        timeout=10
    )



# ==========================================
# 3. TIMESTAMP FRESHNESS
# ==========================================

def timestamp_age(value):

    try:

        if isinstance(value, str):

            value = datetime.fromisoformat(
                value.replace("Z", "+00:00")
            )

        if not isinstance(value, datetime):
            return None

        if value.tzinfo is None:
            return None

        now = datetime.now(timezone.utc)

        age = (now - value).total_seconds()

        return round(age, 2) if age >= 0 else None

    except (ValueError, TypeError):

        return None


# ==========================================
# 4. READ SCHEDULER STATUS
# ==========================================

def get_scheduler_status():

    snapshot = get_status_reference().get(
        retry=None,
        timeout=10
    )

    if not snapshot.exists:

        return {
            "online": False,
            "state": "Not Started",
            "mode": "MONITOR_ONLY",
            "heartbeat": None,
            "heartbeat_age_seconds": None,
            "automatic_execution": False
        }

    data = snapshot.to_dict()

    age = timestamp_age(
        data.get("heartbeat")
    )

    fresh = (
        age is not None
        and age <= HEARTBEAT_TIMEOUT
    )

    state = data.get("state", "Unknown")

    if state == "Stopped":

        online = False

    elif not fresh:

        online = False
        state = "Offline"

    else:

        online = state in (
            "Starting",
            "Running",
            "Error"
        )

    return {
        **data,

        "online": online,

        "healthy": online and state == "Running",

        "state": state,

        "heartbeat_age_seconds": age,

        "automatic_execution": bool(data.get("automatic_execution", False)),

        "physical_operation": False
    }


# ==========================================
# 5. COMPLETE SYSTEM CONNECTIVITY
# ==========================================

def get_system_connectivity():

    result = {
        "backend": {
            "online": True
        },
        "realtime_database": {
            "online": False
        },
        "firestore": {
            "online": False
        },
        "scheduler": {
            "online": False,
            "state": "Unknown"
        },
        "motor_controller": {
            "online": False
        },
        "sensor": {
            "online": False
        },
        "checked_at": datetime.now(
            timezone.utc
        ).isoformat()
    }

    # Realtime Database connectivity

    try:

        motor_data = rtdb.child(
            "smart_banana/motor_control"
        ).get() or {}

        motor = motor_data.get("status") or {}

        heartbeat = (
            motor_data.get("controller_heartbeat") or {}
        )

        heartbeat_age = timestamp_age(
            heartbeat.get("timestamp")
        )

        result["realtime_database"]["online"] = True

        ages = []

        for relay_id in ("relay_1", "relay_2"):

            status = motor.get(relay_id) or {}

            age = timestamp_age(
                status.get("updated_at")
            )

            ages.append(age)

        controller_online = (
            heartbeat_age is not None
            and heartbeat_age <= CONTROLLER_TIMEOUT
            and heartbeat.get("state") == "Running"
            and heartbeat.get("simulated") is True
            and heartbeat.get("mode") == "SIMULATION"
            and heartbeat.get("device_id")
                == "SIMULATED_DUAL_RELAY_CONTROLLER"
        )

        result["motor_controller"] = {
            "online": controller_online,
            "state": (
                "Running" if controller_online
                else "Offline"
            ),
            "device_id": heartbeat.get("device_id"),
            "mode": heartbeat.get("mode"),
            "simulated": heartbeat.get("simulated"),
            "heartbeat": heartbeat.get("timestamp"),
            "heartbeat_age_seconds": heartbeat_age,
            "relay_1_age_seconds": ages[0],
            "relay_2_age_seconds": ages[1]
        }

        sensor = rtdb.child(
            "smart_banana/sensor_readings/latest"
        ).get() or {}

        sensor_age = timestamp_age(
            sensor.get("timestamp")
        )

        result["sensor"] = {
            "online": (
                sensor_age is not None
                and sensor_age <= 90
            ),
            "age_seconds": sensor_age
        }

    except Exception:

        result["realtime_database"]["error"] = (
            "Realtime Database read failed"
        )

    # Firestore connectivity and scheduler heartbeat

    try:

        result["scheduler"] = get_scheduler_status()

        result["firestore"]["online"] = True

    except Exception:

        result["firestore"]["error"] = (
            "Firestore read failed"
        )

    result["all_connected"] = all(
        result[key]["online"]
        for key in (
            "backend",
            "realtime_database",
            "firestore",
            "scheduler",
            "motor_controller",
            "sensor"
        )
    ) and result["scheduler"].get(
        "healthy", False
    )

    return result
