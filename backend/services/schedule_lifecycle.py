import logging

from datetime import datetime
from zoneinfo import ZoneInfo

from firebase_admin import firestore
from google.cloud.firestore_v1.base_query import FieldFilter

try:
    from backend.firebase_config import firestore_db
except ModuleNotFoundError as exc:
    if exc.name != "backend":
        raise
    from firebase_config import firestore_db

from .activity_logger import log_activity
from .crop_config import get_crop_config
from .crop_lifecycle import calculate_crop_lifecycle
from .farm_scheduler import synchronize_schedules


IST = ZoneInfo("Asia/Kolkata")

COLLECTION = "farm_schedules"

logger = logging.getLogger("farm_scheduler")


SCHEDULE_STATES = (
    "Scheduled",
    "Running",
    "Completed",
    "Skipped",
    "Cancelled",
    "Failed",
    "Emergency Stopped"
)


# ==========================================
# 1. MARK EXPIRED UNEXECUTED SCHEDULES
# ==========================================

def mark_missed_schedules():

    now = datetime.now(IST)

    today = now.date().isoformat()

    # Future dates cannot contain expired operations.
    documents = list(
        firestore_db
        .collection(COLLECTION)
        .where(
            filter=FieldFilter(
                "date", "<=", today
            )
        )
        .stream(
            retry=None,
            timeout=30
        )
    )

    skipped = 0

    def is_expired(schedule):

        if schedule.get("status") != "Scheduled":
            return False

        if schedule.get("actual_start") is not None:
            return False

        if schedule.get("execution_approved") is not False:
            return False

        scheduled_end = schedule.get("scheduled_end")

        if scheduled_end is None:

            return schedule["date"] < today

        return scheduled_end <= now

    for document in documents:

        # Avoid unnecessary Firestore transactions.
        if not is_expired(document.to_dict()):
            continue

        transaction = firestore_db.transaction(
            max_attempts=3
        )

        @firestore.transactional
        def skip_if_expired(transaction):

            snapshot = document.reference.get(
                transaction=transaction,
                timeout=15
            )

            if not snapshot.exists:
                return False

            # Revalidate inside the transaction.
            if not is_expired(snapshot.to_dict()):
                return False

            transaction.update(
                document.reference,
                {
                    "status": "Skipped",
                    "execution_approved": False,
                    "skip_reason":
                        "Planned operation expired without execution",
                    "updated_at":
                        firestore.SERVER_TIMESTAMP
                }
            )

            return True

        if skip_if_expired(transaction):

            skipped += 1
            data = document.to_dict() or {}
            try:
                log_activity(
                    event_type="SCHEDULE_SKIPPED",
                    title=f"{data.get('operation', 'Schedule')} Skipped",
                    source_id=f"skip:{document.id}",
                    description=(
                        f"Planned {data.get('operation', 'operation')} for "
                        f"{data.get('date')} expired without execution."
                    ),
                    pump_id=data.get("pump_id"),
                    status="Skipped",
                    source="Schedule Lifecycle",
                    metadata={
                        "schedule_id": document.id,
                        "date": data.get("date")
                    }
                )
            except Exception as exc:
                logger.warning("Failed to log SCHEDULE_SKIPPED for %s: %r", document.id, exc)

    return skipped


# ==========================================
# 2. REFRESH SCHEDULE LIFECYCLE
# ==========================================

def refresh_schedule_lifecycle():

    logger.info("Reading crop configuration...")

    config = get_crop_config()

    if not config.get("planting_date"):

        return {
            "success": False,
            "message": "Planting date not configured"
        }

    lifecycle = calculate_crop_lifecycle(config["planting_date"])
    if lifecycle.get("status") == "Completed":
        try:
            log_activity(
                event_type="CROP_COMPLETED",
                title="Crop Lifecycle Completed",
                source_id=f"crop_completed:{config['planting_date']}:{config.get('harvest_date')}",
                description=(
                    f"360-day banana crop lifecycle completed on "
                    f"{config.get('harvest_date')}."
                ),
                status="Completed",
                source="Crop Lifecycle",
                metadata={
                    "planting_date": config["planting_date"],
                    "harvest_date": config.get("harvest_date")
                }
            )
        except Exception as exc:
            logger.warning("Failed to log CROP_COMPLETED: %r", exc)

    logger.info("Checking expired schedules...")

    skipped = mark_missed_schedules()

    logger.info(
        "Expired schedules processed: %s",
        skipped
    )

    logger.info("Synchronizing upcoming schedules...")

    result = synchronize_schedules(days=360)
    if result.get("conflict"):
        logger.info("Schedule sync conflict detected; retrying once...")
        result = synchronize_schedules(days=360)

    logger.info(
        "Schedule synchronization completed: %s",
        result
    )

    return {
        **result,
        "skipped": skipped,
        "automatic_execution": False
    }