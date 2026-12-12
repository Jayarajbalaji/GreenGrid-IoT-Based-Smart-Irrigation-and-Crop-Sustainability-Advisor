
import hashlib

from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

from firebase_admin import firestore

try:
    from backend.firebase_config import firestore_db
except ModuleNotFoundError as exc:
    if exc.name != "backend":
        raise
    from firebase_config import firestore_db


IST = ZoneInfo("Asia/Kolkata")

COLLECTION = "farm_activities"

EVENT_TYPES = {
    "IRRIGATION_ON",
    "IRRIGATION_OFF",
    "FERTIGATION_ON",
    "FERTIGATION_OFF",
    "AI_PREDICTION",
    "SENSOR_ALERT",
    "LOW_SOIL_MOISTURE",
    "EMERGENCY_STOP",
    "EMERGENCY_RESET",
    "SCHEDULE_SKIPPED",
    "SCHEDULE_FAILED",
    "SCHEDULE_CANCELLED",
    "PLANTING_DATE_UPDATED",
    "CROP_COMPLETED"
}


# ==========================================
# CREATE UNIQUE EVENT ID
# ==========================================

def create_event_id(event_type, source_id):

    value = f"{event_type}:{source_id}"

    return hashlib.sha256(
        value.encode("utf-8")
    ).hexdigest()[:32]


# ==========================================
# LOG FARM ACTIVITY
# ==========================================

def log_activity(
    event_type,
    title,
    source_id,
    description="",
    pump_id=None,
    status="Completed",
    source="System",
    metadata=None,
    occurred_at=None
):

    if event_type not in EVENT_TYPES:
        raise ValueError(
            f"Unsupported event type: {event_type}"
        )

    if not source_id:
        raise ValueError("Source ID is required")

    now = occurred_at or datetime.now(timezone.utc)

    if now.tzinfo is None:
        raise ValueError(
            "Activity timestamp must include timezone"
        )

    local_time = now.astimezone(IST)

    event_id = create_event_id(
        event_type,
        source_id
    )

    activity = {
        "event_id": event_id,
        "event_type": event_type,
        "title": title,
        "description": description,

        "pump_id": pump_id,
        "status": status,
        "source": source,
        "source_id": source_id,

        "date": local_time.date().isoformat(),
        "time": local_time.strftime("%H:%M:%S"),
        "timezone": "Asia/Kolkata",

        "timestamp": now,
        "created_at": firestore.SERVER_TIMESTAMP,

        "metadata": metadata or {}
    }

    document = firestore_db.collection(
        COLLECTION
    ).document(event_id)

    from google.api_core.exceptions import AlreadyExists

    try:

        document.create(activity)

        print(
            f"[ACTIVITY] Saved: {event_type}"
        )

        return {
            "success": True,
            "duplicate": False,
            "event_id": event_id
        }

    except AlreadyExists:

        print(
            f"[ACTIVITY] Duplicate ignored: {event_id}"
        )

        return {
            "success": True,
            "duplicate": True,
            "event_id": event_id
        }


# ==========================================
# GET DATE-WISE ACTIVITIES
# ==========================================

def get_daily_activities(selected_date):

    day = datetime.strptime(
        selected_date,
        "%Y-%m-%d"
    ).date()

    from google.cloud.firestore_v1.base_query import FieldFilter

    documents = (
        firestore_db
        .collection(COLLECTION)
        .where(
            filter=FieldFilter(
                "date",
                "==",
                day.isoformat()
            )
        )
        .stream()
    )

    activities = []

    for document in documents:

        activity = document.to_dict()

        activity["id"] = document.id

        activities.append(activity)

    activities.sort(
        key=lambda item: item.get(
            "timestamp",
            datetime.min.replace(tzinfo=timezone.utc)
        )
    )

    return activities


# ==========================================
# GET MONTHLY ACTIVITIES
# ==========================================

def get_monthly_activities(year, month):

    start = datetime(
        year,
        month,
        1
    ).date()

    next_month = (
        start.replace(day=28)
        + timedelta(days=4)
    ).replace(day=1)

    from google.cloud.firestore_v1.base_query import FieldFilter

    documents = (
        firestore_db
        .collection(COLLECTION)
        .where(
            filter=FieldFilter(
                "date",
                ">=",
                start.isoformat()
            )
        )
        .where(
            filter=FieldFilter(
                "date",
                "<",
                next_month.isoformat()
            )
        )
        .stream()
    )

    result = {}

    for document in documents:

        activity = document.to_dict()

        activity["id"] = document.id

        date_key = activity["date"]

        if date_key not in result:
            result[date_key] = []

        result[date_key].append(activity)

    for date_key in result:

        result[date_key].sort(
            key=lambda item: item.get(
                "timestamp",
                datetime.min.replace(
                    tzinfo=timezone.utc
                )
            )
        )

    return result
