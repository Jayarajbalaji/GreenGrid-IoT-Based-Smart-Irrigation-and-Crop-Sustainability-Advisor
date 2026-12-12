
import logging
import os
import time
from datetime import datetime, timedelta, timezone
from math import isfinite
from uuid import uuid4
from zoneinfo import ZoneInfo

from firebase_admin import firestore
from google.cloud.firestore_v1.base_query import FieldFilter

try:
    from backend.firebase_config import rtdb, firestore_db
except ModuleNotFoundError as exc:
    if exc.name != "backend":
        raise
    from firebase_config import rtdb, firestore_db

from .activity_logger import log_activity
from .crop_config import get_crop_config
from .crop_lifecycle import today_ist
from .motor_safety import validate_motor_command
from .schedule_lifecycle import refresh_schedule_lifecycle
from .scheduler_status import publish_scheduler_status


# ==========================================
# CONFIGURATION
# ==========================================

IST = ZoneInfo("Asia/Kolkata")

COLLECTION = "farm_schedules"

FERTIGATION_HISTORY_COLLECTION = "fertigation_history"

MOTOR_PATH = "smart_banana/motor_control"

SENSOR_PATH = "smart_banana/sensor_readings/latest"

POLL_INTERVAL = 10

REFRESH_INTERVAL = 3600

MOTOR_FRESHNESS_SECONDS = 10

SENSOR_FRESHNESS_SECONDS = 90

START_GRACE_SECONDS = 120

ACK_TIMEOUT_SECONDS = 10

COMMAND_EXPIRY_SECONDS = 60

EXECUTION_MODE = "MONITOR_ONLY"

logger = logging.getLogger("farm_scheduler")


def get_execution_mode(config=None):
    """Return active scheduler mode; defaults to MONITOR_ONLY."""
    if os.environ.get("UZHAVANAI_DISABLE_AUTO_SIMULATION") == "1":
        return "MONITOR_ONLY"
    if not isinstance(config, dict):
        return EXECUTION_MODE
    if config.get("physical_operation_enabled") is True:
        return "MONITOR_ONLY"
    if config.get("simulation_execution_enabled") is True:
        return "AUTOMATIC_SIMULATION"
    return "MONITOR_ONLY"


# ==========================================
# 1. TIMESTAMP UTILITIES
# ==========================================

def parse_timestamp(value):

    if isinstance(value, datetime):

        timestamp = value

    elif isinstance(value, str):

        timestamp = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )

    else:

        raise ValueError("Invalid timestamp")

    if timestamp.tzinfo is None:

        raise ValueError("Timezone missing")

    return timestamp.astimezone(timezone.utc)


def is_fresh(value, maximum_age, now=None):

    now = now or datetime.now(timezone.utc)

    try:

        timestamp = parse_timestamp(value)

        age = (now - timestamp).total_seconds()

        return 0 <= age <= maximum_age

    except (ValueError, TypeError):

        return False

# ==========================================
# 2. READ CURRENT FARM STATE
# ==========================================

def read_farm_state(now=None):

    motor = rtdb.child(MOTOR_PATH).get() or {}

    sensor = rtdb.child(SENSOR_PATH).get() or {}

    commands = motor.get("commands") or {}

    statuses = motor.get("status") or {}

    heartbeat = motor.get("controller_heartbeat") or {}

    now = now or datetime.now(timezone.utc)

    # Independent controller connectivity
    device_online = (
        is_fresh(
            heartbeat.get("timestamp"),
            MOTOR_FRESHNESS_SECONDS,
            now
        )
        and heartbeat.get("state") == "Running"
        and heartbeat.get("mode") == "SIMULATION"
        and heartbeat.get("simulated") is True
        and heartbeat.get("device_id")
        == "SIMULATED_DUAL_RELAY_CONTROLLER"
    )

    # Individual relay status safety validation
    status_fresh = all(
        is_fresh(
            (statuses.get(relay_id) or {}).get(
                "updated_at"
            ),
            MOTOR_FRESHNESS_SECONDS,
            now
        )
        for relay_id in ("relay_1", "relay_2")
    )

    # Latest sensor reading validation
    sensor_fresh = is_fresh(
        sensor.get("timestamp"),
        SENSOR_FRESHNESS_SECONDS,
        now
    )

    return {
        "commands": commands,
        "statuses": statuses,
        "sensor": sensor,
        "controller_heartbeat": heartbeat,
        "status_fresh": status_fresh,
        "sensor_fresh": sensor_fresh,
        "device_online": device_online,
        "soil_moisture": sensor.get(
            "Moisture_Percentage"
        )
    }

# ==========================================
# 3. READ TODAY'S SCHEDULES
# ==========================================

def get_today_schedules():

    today = today_ist().isoformat()

    documents = (
        firestore_db
        .collection(COLLECTION)
        .where(
            filter=FieldFilter(
                "date", "==", today
            )
        )
        .stream()
    )

    schedules = []

    for document in documents:

        schedule = document.to_dict()

        schedule["id"] = document.id

        schedules.append(schedule)

    schedules.sort(
        key=lambda item: item["scheduled_start"]
    )

    return schedules


# ==========================================
# 4. SCHEDULE ELIGIBILITY
# ==========================================

def has_irrigation_conflict(schedule, other_schedules, now):
    """
    Documented conflict policy (Step 16C):
    Fertigation must never overlap an active or due Irrigation run.
    If Irrigation is Running, or Scheduled to overlap [now, now + fert_runtime],
    defer/block Fertigation until Irrigation finishes or is resolved.
    """
    if schedule.get("pump_id") != "relay_2" or not other_schedules:
        return None

    fert_runtime = schedule.get("planned_runtime_minutes") or 0
    fert_end = now + timedelta(minutes=fert_runtime)

    for other in other_schedules:
        if other.get("pump_id") != "relay_1":
            continue
        other_status = other.get("status")
        if other_status == "Running":
            return "Irrigation currently running; fertigation deferred"
        if other_status == "Scheduled":
            try:
                other_start = parse_timestamp(other.get("scheduled_start"))
                other_end = (
                    parse_timestamp(other.get("scheduled_end"))
                    if other.get("scheduled_end")
                    else other_start + timedelta(minutes=other.get("planned_runtime_minutes") or 0)
                )
            except (ValueError, TypeError):
                continue

            # Overlap check between [now, fert_end] and [other_start, other_end]
            if other_start < fert_end and other_end > now:
                return "Overlaps scheduled irrigation window; fertigation deferred"

    return None


def evaluate_schedule(
    schedule,
    config,
    farm_state,
    now=None,
    other_schedules=None
):

    now = now or datetime.now(timezone.utc)

    def decision(state, reason, command_allowed=False):

        return {
            "state": state,
            "reason": reason,
            "command_allowed": command_allowed
        }

    if schedule.get("status") != "Scheduled":

        return decision(
            "Ignored",
            "Schedule is not pending"
        )

    if not config.get("schedule_version"):

        return decision(
            "Blocked",
            "Crop configuration missing"
        )

    if (
        schedule.get("schedule_version")
        != config.get("schedule_version")
    ):

        return decision(
            "Blocked",
            "Outdated schedule version"
        )

    try:

        start = parse_timestamp(
            schedule.get("scheduled_start")
        )

    except (ValueError, TypeError):

        return decision(
            "Blocked",
            "Invalid schedule timestamp"
        )

    if now < start:

        return decision(
            "Upcoming",
            "Waiting for scheduled start"
        )

    delay = (now - start).total_seconds()

    if delay > START_GRACE_SECONDS:

        return decision(
            "Missed",
            "Start window expired; no replay"
        )

    planting = config.get("planting_date")

    harvest = config.get("harvest_date")

    today = now.astimezone(IST).date().isoformat()

    if not planting or not harvest:

        return decision(
            "Blocked",
            "Crop lifecycle not configured"
        )

    if not planting <= today < harvest:

        return decision(
            "Blocked",
            "Outside active crop lifecycle"
        )

    relay_id = schedule.get("pump_id")

    if relay_id not in ("relay_1", "relay_2"):

        return decision(
            "Blocked",
            "Invalid pump ID"
        )

    if schedule.get("calibration_required"):

        return decision(
            "Blocked",
            "Pump calibration required"
        )

    runtime = schedule.get(
        "planned_runtime_minutes"
    )

    if (
        type(runtime) not in (int, float)
        or not isfinite(runtime)
        or runtime <= 0
    ):

        return decision(
            "Blocked",
            "Invalid planned runtime"
        )

    commands = farm_state.get("commands") or {}

    statuses = farm_state.get("statuses") or {}

    emergency = commands.get("emergency_stop") or {}

    if emergency.get("active") is not False:

        return decision(
            "Blocked",
            "Emergency stop active or unknown"
        )

    if not farm_state.get("device_online"):

        return decision(
            "Blocked",
            "Controller disconnected"
        )

    if not farm_state.get("status_fresh"):

        return decision(
            "Blocked",
            "Motor status is stale"
        )

    if not farm_state.get("sensor_fresh"):

        return decision(
            "Blocked",
            "Sensor readings are stale"
        )

    # Both pumps must be confirmed OFF before
    # a new automatic operation can be considered.

    for motor_id in ("relay_1", "relay_2"):

        status = statuses.get(motor_id) or {}

        command = commands.get(motor_id) or {}

        if (
            status.get("confirmed") is not True
            or status.get("state") != "OFF"
            or status.get("simulated") is not True
        ):

            return decision(
                "Blocked",
                f"{motor_id} not confirmed simulated OFF"
            )

        if (
            command.get("desired_state") is not False
            or not command.get("command_id")
            or status.get("last_command_id")
            != command.get("command_id")
        ):

            return decision(
                "Blocked",
                f"{motor_id} has a pending command"
            )

    # Never approve physical operation in this service.

    if config.get("physical_operation_enabled") is True:

        return decision(
            "Blocked",
            "Physical operation is not supported"
        )

    automatic_key = (
        "automatic_irrigation"
        if relay_id == "relay_1"
        else "automatic_fertigation"
    )

    if config.get(automatic_key) is not True:

        return decision(
            "Blocked",
            "Automatic operation disabled"
        )

    if schedule.get("execution_approved") is not True:

        return decision(
            "Blocked",
            "Schedule execution not approved"
        )

    safety = validate_motor_command(
        relay_id=relay_id,
        desired_state=True,
        commands=commands,
        statuses=statuses,
        device_online=farm_state["device_online"],
        status_fresh=farm_state["status_fresh"],
        automatic=True,
        sensor_fresh=farm_state["sensor_fresh"],
        soil_moisture=farm_state.get("soil_moisture"),
        max_moisture=config.get("max_soil_moisture"),
        runtime_minutes=runtime,
        max_runtime_minutes=config.get(
            "max_runtime_minutes"
        ),
        operation_approved=True
    )

    if not safety["allowed"]:

        return decision(
            "Blocked",
            safety["reason"]
        )

    # Step 16C: Additional Fertigation safety & overlap checks
    if relay_id == "relay_2":
        plan = schedule.get("plan") or {}
        fertilizers = plan.get("fertilizers")
        total_kg = plan.get("total_fertilizer_kg")

        if plan and (
            not isinstance(fertilizers, list)
            or len(fertilizers) == 0
            or type(total_kg) not in (int, float)
            or total_kg <= 0
        ):
            return decision(
                "Blocked",
                "Invalid fertilizer schedule or quantity"
            )

        sol_flow = config.get("solution_flow_lph")
        conc_gpl = config.get("concentration_gpl")
        if (
            (sol_flow is not None and (type(sol_flow) not in (int, float) or sol_flow <= 0))
            or (conc_gpl is not None and (type(conc_gpl) not in (int, float) or conc_gpl <= 0))
        ):
            return decision(
                "Blocked",
                "Invalid fertigation calibration values"
            )

        if (
            config.get("simulation_execution_enabled") is True
            and (
                type(sol_flow) not in (int, float)
                or sol_flow <= 0
                or type(conc_gpl) not in (int, float)
                or conc_gpl <= 0
            )
        ):
            return decision(
                "Blocked",
                "Fertigation solution flow and concentration calibration required"
            )

        conflict = has_irrigation_conflict(schedule, other_schedules, now)
        if conflict:
            return decision("Blocked", conflict)

    if get_execution_mode(config) == "AUTOMATIC_SIMULATION":
        return decision(
            "Ready",
            "Safety checks passed; approved for simulation execution",
            command_allowed=True
        )

    # Monitor only. No motor command is sent.

    return decision(
        "Ready",
        "Safety checks passed; execution disabled"
    )


# ==========================================
# 5. AUTOMATIC SIMULATION COMMAND HELPERS
# ==========================================

def send_motor_command_rtdb(
    relay_id,
    desired_state,
    command_id,
    schedule_id=None,
    max_runtime_seconds=None,
    now=None
):
    """Send a unique simulated motor command to Firebase RTDB."""
    if relay_id not in ("relay_1", "relay_2"):
        raise ValueError(f"Invalid relay ID: {relay_id}")

    now = now or datetime.now(timezone.utc)
    payload = {
        "desired_state": bool(desired_state),
        "command_id": command_id,
        "source": "scheduler",
        "schedule_id": schedule_id,
        "simulated": True,
        "mode": "SIMULATION",
        "updated_at": now.isoformat()
    }
    if desired_state:
        payload["max_runtime_seconds"] = (
            int(max_runtime_seconds)
            if max_runtime_seconds is not None
            else None
        )
        payload["expires_at"] = (
            now + timedelta(seconds=COMMAND_EXPIRY_SECONDS)
        ).isoformat()

    rtdb.child(MOTOR_PATH).child("commands").child(relay_id).set(payload)
    return payload


def wait_for_controller_ack(
    relay_id,
    command_id,
    expected_state,
    timeout_seconds=ACK_TIMEOUT_SECONDS,
    poll_seconds=0.5
):
    """Wait for simulated controller acknowledgement of a specific command_id."""
    deadline = time.monotonic() + max(0.1, timeout_seconds)
    last_status = None

    while True:
        status = (
            rtdb.child(MOTOR_PATH)
            .child("status")
            .child(relay_id)
            .get()
        ) or {}
        last_status = status

        if (
            status.get("last_command_id") == command_id
            and status.get("confirmed") is True
            and status.get("simulated") is True
            and status.get("mode") == "SIMULATION"
        ):
            if status.get("rejected") is True:
                return False, status
            if status.get("state") == expected_state:
                return True, status

        if time.monotonic() >= deadline:
            return False, last_status

        time.sleep(poll_seconds)


def claim_schedule_atomically(
    schedule_id,
    expected_version,
    command_id,
    scheduler_id,
    now=None
):
    """Atomically transition a valid schedule from Scheduled -> Running."""
    now = now or datetime.now(timezone.utc)
    schedule_ref = firestore_db.collection(COLLECTION).document(schedule_id)
    config_ref = firestore_db.collection("crop_config").document("banana_crop")
    transaction = firestore_db.transaction(max_attempts=3)

    @firestore.transactional
    def _claim(tx):
        config_snap = config_ref.get(transaction=tx, timeout=15)
        config_data = config_snap.to_dict() if config_snap.exists else {}
        if (
            config_data.get("schedule_version") != expected_version
            or config_data.get("physical_operation_enabled") is True
            or config_data.get("simulation_execution_enabled") is not True
        ):
            return False

        snap = schedule_ref.get(transaction=tx, timeout=15)
        if not snap.exists:
            return False

        sched = snap.to_dict() or {}
        if (
            sched.get("status") != "Scheduled"
            or sched.get("actual_start") is not None
            or sched.get("execution_approved") is not True
            or sched.get("schedule_version") != expected_version
            or sched.get("calibration_required") is True
        ):
            return False

        tx.update(
            schedule_ref,
            {
                "status": "Running",
                "claimed_at": now,
                "claimed_by": scheduler_id,
                "active_command_id": command_id,
                "execution_source": "Automatic (Simulation)",
                "updated_at": firestore.SERVER_TIMESTAMP
            }
        )
        return True

    return _claim(transaction)


def finalize_schedule_failure(
    schedule,
    status_label,
    reason,
    actual_end=None,
    actual_runtime_seconds=None
):
    """Mark a schedule Failed or Emergency Stopped and require manual re-approval."""
    schedule_id = schedule["id"]
    actual_end = actual_end or datetime.now(timezone.utc)

    update_fields = {
        "status": status_label,
        "execution_approved": False,
        "requires_manual_approval": True,
        "failure_reason": reason,
        "actual_end": actual_end,
        "updated_at": firestore.SERVER_TIMESTAMP
    }
    if actual_runtime_seconds is not None:
        update_fields["actual_runtime_seconds"] = round(
            max(0.0, float(actual_runtime_seconds)),
            2
        )

    firestore_db.collection(COLLECTION).document(schedule_id).update(update_fields)

    try:
        log_activity(
            event_type="SCHEDULE_FAILED",
            title=f"{schedule.get('operation', 'Schedule')} {status_label}",
            source_id=f"fail:{schedule_id}:{status_label}",
            description=reason,
            pump_id=schedule.get("pump_id"),
            status=status_label,
            source="Background Farm Scheduler",
            occurred_at=actual_end,
            metadata={
                "schedule_id": schedule_id,
                "date": schedule.get("date"),
                "reason": reason
            }
        )
    except Exception as exc:
        logger.warning("Failed to log SCHEDULE_FAILED for %s: %r", schedule_id, exc)


def record_fertigation_completion(schedule, actual_start, actual_end, actual_runtime_seconds):
    """Persist completed fertigation history record in Firestore."""
    plan = schedule.get("plan") or {}
    schedule_id = schedule["id"]
    firestore_db.collection(FERTIGATION_HISTORY_COLLECTION).document(schedule_id).set(
        {
            "schedule_id": schedule_id,
            "date": schedule.get("date"),
            "pump_id": schedule.get("pump_id"),
            "growth_stage": plan.get("growth_stage"),
            "completed_week": plan.get("completed_week"),
            "plant_count": plan.get("plant_count"),
            "fertilizers": plan.get("fertilizers", []),
            "total_fertilizer_kg": plan.get("total_fertilizer_kg"),
            "solution_litres": plan.get("solution_litres"),
            "planned_runtime_minutes": schedule.get("planned_runtime_minutes"),
            "actual_start": actual_start,
            "actual_end": actual_end,
            "actual_runtime_seconds": actual_runtime_seconds,
            "execution_source": "Automatic (Simulation)",
            "simulated": True,
            "completed_at": firestore.SERVER_TIMESTAMP
        },
        merge=True
    )


def recover_unfinished_schedules(ack_timeout=ACK_TIMEOUT_SECONDS):
    """
    Step 17 Crash / Restart Recovery:
    Inspect any schedules stuck in 'Running' state from a previous run.
    Never blindly restart or resume pumps; stop active relays safely,
    mark unfinished schedules Failed/Emergency Stopped, and require manual approval.
    """
    running_docs = list(
        firestore_db
        .collection(COLLECTION)
        .where(filter=FieldFilter("status", "==", "Running"))
        .stream(retry=None, timeout=30)
    )
    if not running_docs:
        return 0

    recovered = 0
    motor = rtdb.child(MOTOR_PATH).get() or {}
    commands = motor.get("commands") or {}
    statuses = motor.get("status") or {}
    emergency_active = (commands.get("emergency_stop") or {}).get("active") is not False

    for doc in running_docs:
        schedule = doc.to_dict() or {}
        schedule["id"] = doc.id
        relay_id = schedule.get("pump_id")
        now = datetime.now(timezone.utc)

        if relay_id in ("relay_1", "relay_2"):
            relay_status = statuses.get(relay_id) or {}
            if relay_status.get("state") == "ON" or relay_status.get("confirmed") is not True:
                stop_cmd_id = f"RECOVERY_OFF_{doc.id[:8]}_{uuid4().hex[:6]}"
                try:
                    send_motor_command_rtdb(
                        relay_id=relay_id,
                        desired_state=False,
                        command_id=stop_cmd_id,
                        schedule_id=doc.id,
                        now=now
                    )
                    wait_for_controller_ack(
                        relay_id=relay_id,
                        command_id=stop_cmd_id,
                        expected_state="OFF",
                        timeout_seconds=min(5, ack_timeout)
                    )
                except Exception as exc:
                    logger.error("Recovery OFF command failed for %s: %r", doc.id, exc)

        actual_start = schedule.get("actual_start")
        runtime_seconds = None
        if actual_start is not None:
            try:
                started = parse_timestamp(actual_start)
                runtime_seconds = max(0.0, (now - started).total_seconds())
            except (ValueError, TypeError):
                runtime_seconds = None

        status_label = "Emergency Stopped" if emergency_active else "Failed"
        reason = (
            "Emergency stop active during scheduler recovery; requires manual approval"
            if emergency_active
            else "Scheduler restarted while operation was running; pump stopped safely and requires manual approval"
        )
        finalize_schedule_failure(
            schedule=schedule,
            status_label=status_label,
            reason=reason,
            actual_end=now,
            actual_runtime_seconds=runtime_seconds
        )
        recovered += 1

    return recovered


# ==========================================
# 6. BACKGROUND SCHEDULER
# ==========================================

class BackgroundFarmScheduler:

    def __init__(self, ack_timeout=ACK_TIMEOUT_SECONDS):

        self.last_refresh = None

        self.last_date = None

        self.last_decisions = {}

        self.scheduler_id = f"sched_{os.getpid()}_{uuid4().hex[:6]}"

        self.ack_timeout = ack_timeout

    def refresh_if_required(self):

        now = datetime.now(timezone.utc)

        today = today_ist().isoformat()

        refresh_required = (
            self.last_refresh is None
            or self.last_date != today
            or (
                now - self.last_refresh
            ).total_seconds() >= REFRESH_INTERVAL
        )

        if not refresh_required:

            return

        logger.info("Starting schedule lifecycle refresh...")

        result = refresh_schedule_lifecycle()

        logger.info("Schedule lifecycle refresh completed")

        logger.info(
            "Schedule refresh: %s",
            result
        )

        if result.get("success") is True:

            self.last_refresh = now

            self.last_date = today

    def _stop_and_fail(self, schedule, status_label, reason, now):
        relay_id = schedule.get("pump_id")
        stop_cmd_id = f"AUTO_ABORT_{relay_id.upper()}_{schedule['id'][:8]}_{uuid4().hex[:6]}"
        actual_end = now

        try:
            send_motor_command_rtdb(
                relay_id=relay_id,
                desired_state=False,
                command_id=stop_cmd_id,
                schedule_id=schedule["id"],
                now=now
            )
            acked, status = wait_for_controller_ack(
                relay_id=relay_id,
                command_id=stop_cmd_id,
                expected_state="OFF",
                timeout_seconds=self.ack_timeout
            )
            if acked and status and status.get("stopped_at"):
                actual_end = parse_timestamp(status["stopped_at"])
        except Exception as exc:
            logger.error("Safety stop failed for %s: %r", schedule["id"], exc)

        runtime_seconds = None
        if schedule.get("actual_start") is not None:
            try:
                started = parse_timestamp(schedule["actual_start"])
                runtime_seconds = max(0.0, (actual_end - started).total_seconds())
            except (ValueError, TypeError):
                runtime_seconds = None

        finalize_schedule_failure(
            schedule=schedule,
            status_label=status_label,
            reason=reason,
            actual_end=actual_end,
            actual_runtime_seconds=runtime_seconds
        )

    def monitor_running_schedule(self, schedule, config, farm_state, now=None):
        """Monitor an active Running schedule and stop it on completion or fault."""
        now = now or datetime.now(timezone.utc)
        schedule_id = schedule["id"]
        relay_id = schedule.get("pump_id")
        commands = farm_state.get("commands") or {}
        statuses = farm_state.get("statuses") or {}
        relay_status = statuses.get(relay_id) or {}

        # 1. Emergency stop check
        emergency = commands.get("emergency_stop") or {}
        if emergency.get("active") is not False:
            self._stop_and_fail(
                schedule,
                "Emergency Stopped",
                "Emergency stop triggered during scheduled run",
                now
            )
            return "Emergency Stopped"

        # 2. Controller connectivity / status freshness check
        if not farm_state.get("device_online") or not farm_state.get("status_fresh"):
            self._stop_and_fail(
                schedule,
                "Failed",
                "Controller heartbeat or motor status lost during execution",
                now
            )
            return "Failed"

        # 3. Sensor freshness and waterlogging safety check
        moisture = farm_state.get("soil_moisture")
        max_moisture = config.get("max_soil_moisture")
        if (
            not farm_state.get("sensor_fresh")
            or type(moisture) not in (int, float)
            or type(max_moisture) not in (int, float)
            or moisture >= max_moisture
        ):
            self._stop_and_fail(
                schedule,
                "Failed",
                "Sensor stale or waterlogging threshold reached during execution",
                now
            )
            return "Failed"

        # 4. Config / automatic mode check
        auto_key = (
            "automatic_irrigation"
            if relay_id == "relay_1"
            else "automatic_fertigation"
        )
        if (
            schedule.get("schedule_version") != config.get("schedule_version")
            or get_execution_mode(config) != "AUTOMATIC_SIMULATION"
            or config.get(auto_key) is not True
        ):
            self._stop_and_fail(
                schedule,
                "Failed",
                "Configuration changed or automatic simulation disabled during execution",
                now
            )
            return "Failed"

        # 5. Unexpected external pump OFF check
        if relay_status.get("state") != "ON" or relay_status.get("confirmed") is not True:
            actual_end = now
            if relay_status.get("stopped_at"):
                try:
                    actual_end = parse_timestamp(relay_status["stopped_at"])
                except (ValueError, TypeError):
                    pass
            runtime_seconds = None
            if schedule.get("actual_start") is not None:
                try:
                    started = parse_timestamp(schedule["actual_start"])
                    runtime_seconds = max(0.0, (actual_end - started).total_seconds())
                except (ValueError, TypeError):
                    pass
            finalize_schedule_failure(
                schedule=schedule,
                status_label="Failed",
                reason="Pump stopped externally or by controller watchdog before completion",
                actual_end=actual_end,
                actual_runtime_seconds=runtime_seconds
            )
            return "Failed"

        # 6. Elapsed runtime check
        try:
            actual_start = parse_timestamp(schedule.get("actual_start"))
        except (ValueError, TypeError):
            self._stop_and_fail(
                schedule,
                "Failed",
                "Missing valid actual_start timestamp on running schedule",
                now
            )
            return "Failed"

        planned_seconds = float(schedule.get("planned_runtime_minutes") or 0) * 60.0
        max_seconds = float(config.get("max_runtime_minutes") or 180) * 60.0
        target_seconds = min(planned_seconds, max_seconds)
        elapsed_seconds = (now - actual_start).total_seconds()

        if elapsed_seconds < target_seconds:
            return "Running"

        # 7. Approved runtime reached -> stop pump and confirm OFF ack
        stop_cmd_id = f"AUTO_STOP_{relay_id.upper()}_{schedule_id[:8]}_{uuid4().hex[:6]}"
        send_motor_command_rtdb(
            relay_id=relay_id,
            desired_state=False,
            command_id=stop_cmd_id,
            schedule_id=schedule_id,
            now=now
        )
        acked, stop_status = wait_for_controller_ack(
            relay_id=relay_id,
            command_id=stop_cmd_id,
            expected_state="OFF",
            timeout_seconds=self.ack_timeout
        )

        if not acked:
            finalize_schedule_failure(
                schedule=schedule,
                status_label="Failed",
                reason="Stop command OFF acknowledgement timeout",
                actual_end=now,
                actual_runtime_seconds=elapsed_seconds
            )
            return "Failed"

        actual_end = now
        if stop_status and stop_status.get("stopped_at"):
            try:
                actual_end = parse_timestamp(stop_status["stopped_at"])
            except (ValueError, TypeError):
                pass

        actual_runtime_seconds = round(
            max(0.0, (actual_end - actual_start).total_seconds()),
            2
        )

        firestore_db.collection(COLLECTION).document(schedule_id).update(
            {
                "status": "Completed",
                "actual_end": actual_end,
                "actual_runtime_seconds": actual_runtime_seconds,
                "execution_approved": False,
                "updated_at": firestore.SERVER_TIMESTAMP
            }
        )

        if relay_id == "relay_2":
            record_fertigation_completion(
                schedule=schedule,
                actual_start=actual_start,
                actual_end=actual_end,
                actual_runtime_seconds=actual_runtime_seconds
            )

        logger.info(
            "Schedule %s (%s) completed in %.2fs",
            schedule_id,
            schedule.get("operation"),
            actual_runtime_seconds
        )
        return "Completed"

    def start_schedule_execution(self, schedule, config, now=None):
        """Claim a Ready schedule atomically and start the simulated pump."""
        now = now or datetime.now(timezone.utc)
        schedule_id = schedule["id"]
        relay_id = schedule["pump_id"]
        expected_version = config["schedule_version"]

        command_id = f"AUTO_{relay_id.upper()}_{schedule_id[:8]}_{uuid4().hex[:6]}"
        claimed = claim_schedule_atomically(
            schedule_id=schedule_id,
            expected_version=expected_version,
            command_id=command_id,
            scheduler_id=self.scheduler_id,
            now=now
        )
        if not claimed:
            return {"started": False, "reason": "Atomic claim rejected"}

        planned_seconds = float(schedule["planned_runtime_minutes"]) * 60.0
        max_seconds = float(config.get("max_runtime_minutes") or 180) * 60.0
        watchdog_seconds = int(min(planned_seconds + 60.0, max_seconds))

        send_motor_command_rtdb(
            relay_id=relay_id,
            desired_state=True,
            command_id=command_id,
            schedule_id=schedule_id,
            max_runtime_seconds=watchdog_seconds,
            now=now
        )

        acked, ack_status = wait_for_controller_ack(
            relay_id=relay_id,
            command_id=command_id,
            expected_state="ON",
            timeout_seconds=self.ack_timeout
        )

        if not acked:
            reason = (
                (ack_status or {}).get("rejection_reason")
                or "Controller ON acknowledgement failed or timed out"
            )
            self._stop_and_fail(
                {**schedule, "actual_start": None},
                "Failed",
                reason,
                now
            )
            return {"started": False, "reason": reason}

        actual_start = now
        if ack_status and ack_status.get("started_at"):
            try:
                actual_start = parse_timestamp(ack_status["started_at"])
            except (ValueError, TypeError):
                pass

        firestore_db.collection(COLLECTION).document(schedule_id).update(
            {
                "actual_start": actual_start,
                "updated_at": firestore.SERVER_TIMESTAMP
            }
        )
        logger.info(
            "Started %s (%s) with command %s",
            schedule.get("operation"),
            schedule_id,
            command_id
        )
        return {"started": True, "command_id": command_id, "actual_start": actual_start}

    def run_once(self, now=None):

        self.refresh_if_required()

        now = now or datetime.now(timezone.utc)

        config = get_crop_config()

        mode = get_execution_mode(config)

        schedules = get_today_schedules()

        farm_state = read_farm_state(now=now)

        decisions = []

        active_operation = None

        # First, monitor any currently Running schedules.
        running_schedules = [
            s for s in schedules if s.get("status") == "Running"
        ]
        for running in running_schedules:
            outcome = self.monitor_running_schedule(
                running,
                config,
                farm_state,
                now=now
            )
            if outcome == "Running":
                active_operation = {
                    "schedule_id": running["id"],
                    "operation": running.get("operation"),
                    "pump_id": running.get("pump_id"),
                    "state": "Running"
                }

        # Re-read schedules/state if a running operation just finished
        if running_schedules:
            schedules = get_today_schedules()
            farm_state = read_farm_state(now=now)

        started_this_cycle = False

        for schedule in schedules:

            result = evaluate_schedule(
                schedule,
                config,
                farm_state,
                now=now,
                other_schedules=schedules
            )

            schedule_id = schedule["id"]

            if (
                mode == "AUTOMATIC_SIMULATION"
                and result["state"] == "Ready"
                and result["command_allowed"] is True
                and active_operation is None
                and not started_this_cycle
            ):
                start_res = self.start_schedule_execution(
                    schedule,
                    config,
                    now=now
                )
                started_this_cycle = True
                if start_res.get("started"):
                    result = {
                        "state": "Running",
                        "reason": f"Started command {start_res['command_id']}",
                        "command_allowed": True
                    }
                    active_operation = {
                        "schedule_id": schedule_id,
                        "operation": schedule.get("operation"),
                        "pump_id": schedule.get("pump_id"),
                        "state": "Running"
                    }
                else:
                    result = {
                        "state": "Failed",
                        "reason": start_res.get("reason", "Start failed"),
                        "command_allowed": False
                    }

            decision_key = (
                result["state"],
                result["reason"]
            )

            if (
                self.last_decisions.get(schedule_id)
                != decision_key
            ):

                logger.info(
                    "%s | %s | %s | %s",
                    schedule.get("operation"),
                    schedule.get("date"),
                    result["state"],
                    result["reason"]
                )

                self.last_decisions[
                    schedule_id
                ] = decision_key

            decisions.append({
                "schedule_id": schedule_id,
                "operation": schedule.get("operation"),
                **result
            })

        active_ids = {
            schedule["id"]
            for schedule in schedules
        }

        self.last_decisions = {
            key: value
            for key, value
            in self.last_decisions.items()
            if key in active_ids
        }

        return {
            "mode": mode,
            "automatic_execution": mode == "AUTOMATIC_SIMULATION",
            "date": today_ist().isoformat(),
            "schedule_count": len(schedules),
            "device_online": farm_state["device_online"],
            "sensor_fresh": farm_state["sensor_fresh"],
            "active_operation": active_operation,
            "decisions": decisions
        }

    def run(self, stop_event):

        initial_config = {}
        try:
            initial_config = get_crop_config()
        except Exception:
            logger.warning("Unable to read initial config on startup")

        mode = get_execution_mode(initial_config)
        logger.info("Background Farm Scheduler started")
        logger.info("Execution mode: %s", mode)

        try:

            logger.info("Publishing startup heartbeat...")

            try:
                publish_scheduler_status(
                    state="Starting",
                    mode=mode,
                    automatic_execution=(mode == "AUTOMATIC_SIMULATION")
                )
                logger.info("Startup heartbeat published")

            except Exception:
                logger.exception("Startup heartbeat failed")

            try:
                recovered = recover_unfinished_schedules(
                    ack_timeout=self.ack_timeout
                )
                if recovered:
                    logger.warning(
                        "Recovered %s unfinished schedule(s) safely on startup",
                        recovered
                    )
            except Exception:
                logger.exception("Startup schedule recovery failed")

            while not stop_event.is_set():

                try:

                    logger.info("Starting scheduler cycle...")

                    result = self.run_once()

                    logger.info("Scheduler cycle completed")

                    publish_scheduler_status(
                        state="Running",
                        result=result
                    )

                    logger.info("Scheduler heartbeat updated")

                except Exception:

                    logger.exception("Scheduler cycle failed")

                    try:

                        publish_scheduler_status(
                            state="Error",
                            error="Scheduler cycle failed"
                        )

                    except Exception:

                        logger.exception(
                            "Heartbeat update failed"
                        )

                stop_event.wait(POLL_INTERVAL)

        finally:

            try:

                publish_scheduler_status(
                    state="Stopped"
                )

            except Exception:

                logger.exception(
                    "Unable to publish shutdown status"
                )

            logger.info(
                "Background Farm Scheduler stopped"
            )
