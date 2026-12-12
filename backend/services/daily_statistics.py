
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from google.cloud.firestore_v1.base_query import FieldFilter

try:
    from backend.firebase_config import rtdb, firestore_db
except ModuleNotFoundError as exc:
    if exc.name != "backend":
        raise
    from firebase_config import rtdb, firestore_db

from .activity_logger import get_daily_activities
from .crop_lifecycle import today_ist


IST = ZoneInfo("Asia/Kolkata")

BASE_PATH = "smart_banana"

SENSOR_PARAMETERS = [
    "Moisture_Percentage",
    "Temperature_C",
    "EC_Value",
    "pH_Level",
    "Nitrogen_mg_kg",
    "Phosphorus_mg_kg",
    "Potassium_mg_kg"
]


# ==========================================
# 1. SELECTED DATE TIME RANGE
# ==========================================

def get_day_range(selected_date):

    selected = date.fromisoformat(selected_date)

    start = datetime.combine(
        selected,
        time.min,
        tzinfo=IST
    )

    end = start + timedelta(days=1)

    return (
        start.astimezone(timezone.utc),
        end.astimezone(timezone.utc)
    )


def parse_timestamp(value):

    if isinstance(value, datetime):

        result = value

    elif isinstance(value, str):

        result = datetime.fromisoformat(
            value.replace("Z", "+00:00")
        )

    else:

        raise ValueError("Invalid timestamp")

    if result.tzinfo is None:

        raise ValueError("Timezone missing")

    return result.astimezone(timezone.utc)


# ==========================================
# 2. SENSOR READING HISTORY
# ==========================================

def get_daily_sensor_readings(selected_date):

    start, end = get_day_range(selected_date)

    records = (
        rtdb
        .child(BASE_PATH)
        .child("sensor_readings")
        .child("history")
        .order_by_child("timestamp")
        .start_at(start.isoformat())
        .end_at(end.isoformat())
        .get()
    ) or {}

    readings = []

    for reading_id, record in records.items():

        if not isinstance(record, dict):
            continue

        try:

            timestamp = parse_timestamp(
                record.get("timestamp")
            )

        except (ValueError, TypeError):
            continue

        if start <= timestamp < end:

            readings.append({
                **record,
                "id": reading_id
            })

    readings.sort(
        key=lambda item: parse_timestamp(
            item["timestamp"]
        )
    )

    return readings


# ==========================================
# 3. DAILY SENSOR STATISTICS
# ==========================================

def calculate_sensor_statistics(readings):

    parameters = {}

    for parameter in SENSOR_PARAMETERS:

        values = [
            record[parameter]
            for record in readings
            if type(record.get(parameter)) in (int, float)
        ]

        if not values:

            parameters[parameter] = {
                "minimum": None,
                "maximum": None,
                "average": None,
                "latest": None
            }

            continue

        parameters[parameter] = {
            "minimum": round(min(values), 2),
            "maximum": round(max(values), 2),
            "average": round(
                sum(values) / len(values), 2
            ),
            "latest": values[-1]
        }

    return parameters


# ==========================================
# 4. AI PREDICTION HISTORY
# ==========================================

def get_daily_predictions(selected_date):

    start, end = get_day_range(selected_date)

    documents = (
        firestore_db
        .collection("predictions")
        .where(
            filter=FieldFilter(
                "created_at", ">=", start
            )
        )
        .where(
            filter=FieldFilter(
                "created_at", "<", end
            )
        )
        .stream()
    )

    predictions = []

    for document in documents:

        predictions.append({
            **document.to_dict(),
            "id": document.id
        })

    predictions.sort(
        key=lambda item: item["created_at"]
    )

    return predictions


# ==========================================
# 5. DAILY AI SUMMARY
# ==========================================

def calculate_ai_summary(predictions):

    if not predictions:

        return {
            "prediction_count": 0,
            "latest_prediction": None,
            "confidence": None,
            "soil_health_score": None,
            "soil_health_status": None,
            "average_soil_health_score": None,
            "recommendation": None,
            "issue_distribution": {},
            "non_healthy_predictions": 0
        }

    latest = predictions[-1]

    distribution = {}

    scores = []

    for prediction in predictions:

        issue = prediction.get(
            "prediction", "Unknown"
        )

        distribution[issue] = (
            distribution.get(issue, 0) + 1
        )

        health = prediction.get("soil_health") or {}

        score = health.get("score")

        if type(score) in (int, float):

            scores.append(score)

    health = latest.get("soil_health") or {}

    return {
        "prediction_count": len(predictions),

        "latest_prediction": latest.get("prediction"),

        "confidence": latest.get("confidence"),

        "soil_health_score": health.get("score"),

        "soil_health_status": health.get("status"),

        "average_soil_health_score": (
            round(sum(scores) / len(scores), 2)
            if scores else None
        ),

        "recommendation": latest.get("recommendation"),

        "issue_distribution": distribution,

        "non_healthy_predictions": sum(
            count
            for issue, count in distribution.items()
            if issue not in ("Healthy", "Unknown")
        ),

        "latest_prediction_at": latest.get("timestamp")
    }


# ==========================================
# 6. CONFIRMED MOTOR RUNTIME
# ==========================================

def calculate_overlap_seconds(
    started_at,
    stopped_at,
    day_start,
    day_end
):

    start = max(started_at, day_start)

    end = min(stopped_at, day_end)

    return max(
        0,
        (end - start).total_seconds()
    )


def calculate_motor_statistics(
    activities,
    selected_date,
    live_status=None,
    controller_heartbeat=None
):

    day_start, day_end = get_day_range(selected_date)

    now = datetime.now(timezone.utc)

    heartbeat_online = True
    if controller_heartbeat is not None:
        try:
            hb_ts = parse_timestamp(controller_heartbeat.get("timestamp"))
            hb_age = (now - hb_ts).total_seconds()
            heartbeat_online = (
                0 <= hb_age <= 10
                and controller_heartbeat.get("state") == "Running"
                and controller_heartbeat.get("simulated") is True
            )
        except (ValueError, TypeError):
            heartbeat_online = False

    result = {}

    motor_types = {
        "relay_1": "IRRIGATION",
        "relay_2": "FERTIGATION"
    }

    for relay_id, prefix in motor_types.items():

        intervals = set()

        on_count = 0

        off_count = 0

        latest_state = None
        actual_start = None
        actual_end = None
        operation_source = None

        for activity in activities:

            event_type = activity.get("event_type")
            metadata = activity.get("metadata") or {}

            if event_type == f"{prefix}_ON":

                on_count += 1

                latest_state = "ON"

                try:
                    ts = parse_timestamp(
                        metadata.get("started_at") or activity.get("timestamp")
                    )
                    if actual_start is None or ts > actual_start:
                        actual_start = ts
                except (ValueError, TypeError):
                    pass

                op_src = metadata.get("operation_source")
                if not op_src:
                    cmd_id = str(metadata.get("command_id") or "")
                    if metadata.get("command_source") == "scheduler" or cmd_id.startswith("AUTO_"):
                        op_src = "Automatic"
                    else:
                        op_src = "Manual"
                operation_source = op_src

            elif event_type == f"{prefix}_OFF":

                off_count += 1

                latest_state = "OFF"

                op_src = metadata.get("operation_source")
                if not op_src and operation_source is None:
                    cmd_id = str(metadata.get("command_id") or "")
                    if metadata.get("command_source") == "scheduler" or cmd_id.startswith("AUTO_"):
                        op_src = "Automatic"
                    else:
                        op_src = "Manual"
                if op_src:
                    operation_source = op_src

                try:

                    started = parse_timestamp(
                        metadata.get("started_at")
                    )

                    stopped = parse_timestamp(
                        metadata.get("stopped_at")
                        or activity.get("timestamp")
                    )

                    if actual_start is None or started > actual_start:
                        actual_start = started
                    if actual_end is None or stopped > actual_end:
                        actual_end = stopped

                    if stopped >= started:

                        intervals.add((started, stopped))

                except (ValueError, TypeError):

                    try:
                        stopped = parse_timestamp(activity.get("timestamp"))
                        if actual_end is None or stopped > actual_end:
                            actual_end = stopped
                    except (ValueError, TypeError):
                        pass

                    continue

        live_state = None

        live_seconds = 0

        if live_status is not None and heartbeat_online:

            status = live_status.get(relay_id) or {}

            if (
                status.get("confirmed") is True
                and status.get("simulated") is True
            ):

                try:

                    updated = parse_timestamp(
                        status.get("updated_at")
                    )

                    age = (now - updated).total_seconds()

                    if 0 <= age <= 10:

                        live_state = status.get("state")

                except (ValueError, TypeError):

                    pass

            if live_state == "ON":

                try:

                    started = parse_timestamp(
                        status.get("started_at")
                    )
                    if actual_start is None or started > actual_start:
                        actual_start = started

                    live_seconds = calculate_overlap_seconds(
                        started,
                        now,
                        day_start,
                        day_end
                    )

                except (ValueError, TypeError):

                    live_seconds = 0

        completed_seconds = sum(
            calculate_overlap_seconds(
                started,
                stopped,
                day_start,
                day_end
            )
            for started, stopped in intervals
        )

        total_seconds = (
            completed_seconds + live_seconds
        )

        result[relay_id] = {
            "on_count": on_count,
            "off_count": off_count,

            "completed_runtime_seconds":
                round(completed_seconds, 2),

            "live_runtime_seconds":
                round(live_seconds, 2),

            "total_runtime_seconds":
                round(total_seconds, 2),

            "total_runtime_minutes":
                round(total_seconds / 60, 2),

            "last_recorded_state": latest_state,

            "live_state": live_state,

            "actual_start": (
                actual_start.astimezone(IST).isoformat()
                if actual_start else None
            ),

            "actual_end": (
                actual_end.astimezone(IST).isoformat()
                if actual_end else None
            ),

            "operation_source": operation_source,

            "simulated": True
        }

    return result


# ==========================================
# 7. DAILY FARM STATISTICS
# ==========================================

def get_daily_statistics(selected_date):

    selected = date.fromisoformat(selected_date)

    today = today_ist()

    if selected > today:

        return {
            "date": selected_date,
            "date_type": "Future",
            "actual_data_available": False,
            "sensor_reading_count": None,
            "sensor_statistics": None,
            "motor_statistics": None,
            "ai_summary": None,
            "alert_count": None,
            "activity_count": None,
            "message": "Upcoming date. No actual data yet."
        }

    date_type = (
        "Today" if selected == today else "Past"
    )

    activities = get_daily_activities(selected_date)

    readings = get_daily_sensor_readings(selected_date)

    predictions = get_daily_predictions(selected_date)

    live_status = None
    controller_heartbeat = None

    if selected == today:

        motor_control = (
            rtdb
            .child(BASE_PATH)
            .child("motor_control")
            .get()
        ) or {}
        live_status = motor_control.get("status") or {}
        controller_heartbeat = motor_control.get("controller_heartbeat") or {}

    motor_statistics = calculate_motor_statistics(
        activities,
        selected_date,
        live_status,
        controller_heartbeat=controller_heartbeat
    )

    alert_types = {
        "SENSOR_ALERT",
        "LOW_SOIL_MOISTURE",
        "EMERGENCY_STOP",
        "SCHEDULE_FAILED"
    }

    alerts = [
        activity
        for activity in activities
        if activity.get("event_type") in alert_types
    ]

    return {
        "date": selected_date,

        "date_type": date_type,

        "timezone": "Asia/Kolkata",

        "actual_data_available": bool(
            activities or readings or predictions
        ),

        "sensor_reading_count": len(readings),

        "sensor_statistics":
            calculate_sensor_statistics(readings),

        "motor_statistics": motor_statistics,

        "ai_summary":
            calculate_ai_summary(predictions),

        "alert_count": len(alerts),

        "alerts": alerts,

        "activity_count": len(activities),

        "activities": activities
    }
