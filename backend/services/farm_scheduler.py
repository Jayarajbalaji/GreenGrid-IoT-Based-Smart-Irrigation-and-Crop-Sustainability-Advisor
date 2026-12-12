
import logging
import os
import time
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo
from hashlib import sha256
from uuid import uuid4

from firebase_admin import firestore
from google.api_core.exceptions import AlreadyExists, GoogleAPICallError
from google.cloud.firestore_v1.base_query import FieldFilter

try:
    from backend.firebase_config import firestore_db
except ModuleNotFoundError as exc:
    if exc.name != "backend":
        raise
    from firebase_config import firestore_db

from .activity_logger import log_activity
from .crop_config import ensure_schedule_version, get_crop_config
from .crop_lifecycle import today_ist
from .irrigation import calculate_irrigation
from .fertigation import calculate_fertigation


IST = ZoneInfo("Asia/Kolkata")
COLLECTION = "farm_schedules"
LOCK_COLLECTION = "farm_system_status"
LOCK_DOCUMENT = "schedule_sync_lock"
LOCK_LEASE_SECONDS = 90
LOCK_WAIT_TIMEOUT_SECONDS = 10

logger = logging.getLogger("farm_scheduler")


class ScheduleSyncConflictError(RuntimeError):
    """Raised when concurrent synchronization or config update conflicts."""


def retry_firestore_op(operation, max_attempts=3, base_delay=0.4):
    """Execute a Firestore operation with bounded exponential backoff."""
    last_error = None
    for attempt in range(max_attempts):
        try:
            return operation()
        except GoogleAPICallError as exc:
            last_error = exc
            if attempt == max_attempts - 1:
                raise
            time.sleep(base_delay * (2 ** attempt))
    raise last_error


def get_sync_lock_reference():
    return firestore_db.collection(LOCK_COLLECTION).document(LOCK_DOCUMENT)


def acquire_sync_lock(
    owner_id,
    lease_seconds=LOCK_LEASE_SECONDS,
    wait_timeout=LOCK_WAIT_TIMEOUT_SECONDS
):
    """Acquire a distributed cross-process lease lock in Firestore."""
    lock_ref = get_sync_lock_reference()
    deadline = time.monotonic() + max(0, wait_timeout)

    while True:
        now = datetime.now(timezone.utc)
        expires_at = now + timedelta(seconds=lease_seconds)
        transaction = firestore_db.transaction(max_attempts=3)

        @firestore.transactional
        def _try_acquire(tx):
            snapshot = lock_ref.get(transaction=tx, timeout=15)
            if snapshot.exists:
                data = snapshot.to_dict() or {}
                existing_owner = data.get("owner_id")
                existing_expiry = data.get("expires_at")
                if (
                    existing_owner
                    and existing_owner != owner_id
                    and isinstance(existing_expiry, datetime)
                ):
                    expiry_utc = (
                        existing_expiry.replace(tzinfo=timezone.utc)
                        if existing_expiry.tzinfo is None
                        else existing_expiry.astimezone(timezone.utc)
                    )
                    if expiry_utc > now:
                        return False

            tx.set(
                lock_ref,
                {
                    "owner_id": owner_id,
                    "pid": os.getpid(),
                    "acquired_at": now,
                    "expires_at": expires_at,
                    "updated_at": firestore.SERVER_TIMESTAMP
                }
            )
            return True

        acquired = retry_firestore_op(lambda: _try_acquire(transaction))
        if acquired:
            return True

        if time.monotonic() >= deadline:
            return False

        time.sleep(0.5)


def release_sync_lock(owner_id):
    """Release the distributed lock only if still owned by this caller."""
    lock_ref = get_sync_lock_reference()
    transaction = firestore_db.transaction(max_attempts=3)

    @firestore.transactional
    def _release(tx):
        snapshot = lock_ref.get(transaction=tx, timeout=15)
        if not snapshot.exists:
            return False
        data = snapshot.to_dict() or {}
        if data.get("owner_id") != owner_id:
            return False
        tx.delete(lock_ref)
        return True

    try:
        return retry_firestore_op(lambda: _release(transaction))
    except Exception as exc:
        logger.warning("Failed to release sync lock %s: %r", owner_id, exc)
        return False


def verify_config_version(expected_version, expected_revision=None):
    """Verify crop configuration version has not changed mid-synchronization."""
    current = get_crop_config()
    if current.get("schedule_version") != expected_version:
        return False
    if (
        expected_revision is not None
        and current.get("config_revision") != expected_revision
    ):
        return False
    return True


# ==========================================
# 1. UNIQUE SCHEDULE ID
# ==========================================

def create_schedule_id(version, day, pump_id):

    value = f"{version}:{day}:{pump_id}"

    return sha256(
        value.encode("utf-8")
    ).hexdigest()[:32]


# ==========================================
# 2. BUILD SCHEDULE RECORD
# ==========================================

def build_schedule(
    config,
    selected_date,
    plan,
    pump_id,
    operation,
    start_time
):

    schedule_id = create_schedule_id(
        config["schedule_version"],
        selected_date,
        pump_id
    )

    scheduled_start = datetime.fromisoformat(
        f"{selected_date}T{start_time}"
    ).replace(tzinfo=IST)

    runtime = plan.get("runtime_minutes")

    scheduled_end = None

    if runtime is not None:

        scheduled_end = (
            scheduled_start
            + timedelta(minutes=runtime)
        )

    return {
        "schedule_id": schedule_id,
        "schedule_version": config["schedule_version"],

        "date": selected_date,
        "pump_id": pump_id,
        "operation": operation,

        "scheduled_start": scheduled_start,
        "scheduled_end": scheduled_end,

        "planned_runtime_minutes": runtime,

        "actual_start": None,
        "actual_end": None,
        "actual_runtime_seconds": None,

        "status": "Scheduled",

        "execution_approved": False,

        "calibration_required": plan.get(
            "calibration_required", False
        ),

        "plan": plan,

        "timezone": "Asia/Kolkata"
    }


# ==========================================
# 3. GENERATE DAILY SCHEDULE
# ==========================================

def generate_daily_schedule(config, selected_date):

    planting = config.get("planting_date")

    if not planting:
        return []

    selected = date.fromisoformat(selected_date)

    if selected < today_ist():
        return []

    schedules = []

    irrigation = calculate_irrigation(
        planting_date=planting,
        selected_date=selected_date,
        plant_count=config["plant_count"],
        drippers_per_plant=config["drippers_per_plant"],
        flow_per_dripper=config["flow_per_dripper"]
    )

    fertigation = calculate_fertigation(
        planting_date=planting,
        selected_date=selected_date,
        plant_count=config["plant_count"],
        solution_flow_lph=config["solution_flow_lph"],
        concentration_gpl=config["concentration_gpl"]
    )

    if irrigation.get("scheduled"):

        schedules.append(
            build_schedule(
                config,
                selected_date,
                irrigation,
                "relay_1",
                "Irrigation",
                config["irrigation_start_time"]
            )
        )

    if fertigation.get("scheduled"):

        schedules.append(
            build_schedule(
                config,
                selected_date,
                fertigation,
                "relay_2",
                "Fertigation",
                config["fertigation_start_time"]
            )
        )

    return schedules


# ==========================================
# 4. GENERATE UPCOMING SCHEDULES
# ==========================================

def generate_upcoming_schedules(days=30, config=None):

    if type(days) is not int or not 1 <= days <= 360:

        raise ValueError(
            "Days must be between 1 and 360"
        )

    if config is None:
        config = get_crop_config()

    if not config.get("planting_date"):
        return []

    if not config.get("schedule_version"):

        raise ValueError(
            "Crop schedule version is missing"
        )

    today = today_ist()

    schedules = []

    for offset in range(days):

        selected = today + timedelta(days=offset)

        daily = generate_daily_schedule(
            config,
            selected.isoformat()
        )

        schedules.extend(daily)

    return schedules

# ==========================================
# 5. SAVE SCHEDULES TO FIRESTORE
# ==========================================

def detect_active_conflicts(existing_docs):
    """
    Identify active (Scheduled / Running) records per (date, pump_id)
    to prevent duplicate active schedules across versions.
    """
    running_slots = set()
    active_by_slot = {}

    for doc in existing_docs:
        data = doc.to_dict() or {}
        status = data.get("status")
        slot = (data.get("date"), data.get("pump_id"))
        if status == "Running":
            running_slots.add(slot)
        if status in ("Scheduled", "Running"):
            active_by_slot.setdefault(slot, []).append((doc.id, doc.reference, data))

    return running_slots, active_by_slot


def save_schedules(
    schedules,
    expected_version=None,
    expected_revision=None,
    running_slots=None
):

    if not schedules:
        return {
            "total": 0,
            "created": 0,
            "duplicates": 0,
            "skipped_running": 0,
            "aborted_stale": False
        }

    collection = firestore_db.collection(COLLECTION)
    running_slots = running_slots or set()

    filtered_schedules = []
    skipped_running = 0
    for schedule in schedules:
        slot = (schedule.get("date"), schedule.get("pump_id"))
        if slot in running_slots:
            skipped_running += 1
            continue
        filtered_schedules.append(schedule)

    references = [
        collection.document(schedule["schedule_id"])
        for schedule in filtered_schedules
    ]

    existing_ids = set()

    # Read existing records in groups.
    batch_size = 100

    for offset in range(0, len(references), batch_size):

        chunk = references[offset:offset + batch_size]

        snapshots = retry_firestore_op(
            lambda c=chunk: firestore_db.get_all(
                c,
                field_paths=["schedule_id"],
                retry=None,
                timeout=30
            )
        )

        for snapshot in snapshots:

            if snapshot.exists:
                existing_ids.add(snapshot.id)

    created = 0
    duplicates = 0

    for index, schedule in enumerate(filtered_schedules):

        if (
            expected_version is not None
            and index % 50 == 0
            and not verify_config_version(expected_version, expected_revision)
        ):
            logger.warning(
                "Aborting stale schedule write: config version changed from %s",
                expected_version
            )
            return {
                "total": len(schedules),
                "created": created,
                "duplicates": duplicates,
                "skipped_running": skipped_running,
                "aborted_stale": True
            }

        schedule_id = schedule["schedule_id"]

        if schedule_id in existing_ids:

            duplicates += 1
            continue

        reference = collection.document(schedule_id)

        try:

            reference.create(
                {
                    **schedule,
                    "created_at": firestore.SERVER_TIMESTAMP
                },
                retry=None,
                timeout=15
            )

            created += 1

        except AlreadyExists:

            # Protect against concurrent creation.
            duplicates += 1

    return {
        "total": len(schedules),
        "created": created,
        "duplicates": duplicates,
        "skipped_running": skipped_running,
        "aborted_stale": False
    }

# ==========================================
# 6. GET DAILY SAVED SCHEDULES
# ==========================================

def get_daily_schedules(selected_date):

    selected_date = date.fromisoformat(
        selected_date
    ).isoformat()

    documents = (
        firestore_db
        .collection(COLLECTION)
        .where(
            filter=FieldFilter(
                "date", "==", selected_date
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
# 7. GET MONTHLY SAVED SCHEDULES
# ==========================================

def get_monthly_schedules(year, month):

    first_day = date(year, month, 1)

    if month == 12:

        next_month = date(year + 1, 1, 1)

    else:

        next_month = date(year, month + 1, 1)

    documents = (
        firestore_db
        .collection(COLLECTION)
        .where(
            filter=FieldFilter(
                "date", ">=", first_day.isoformat()
            )
        )
        .where(
            filter=FieldFilter(
                "date", "<", next_month.isoformat()
            )
        )
        .stream()
    )

    grouped = {}

    for document in documents:

        schedule = document.to_dict()

        schedule["id"] = document.id

        day = schedule["date"]

        grouped.setdefault(day, []).append(schedule)

    for schedules in grouped.values():

        schedules.sort(
            key=lambda item: item["scheduled_start"]
        )

    return grouped

# ==========================================
# 8. CANCEL OUTDATED FUTURE SCHEDULES
# ==========================================

def cancel_outdated_schedules(
    expected_version=None,
    expected_revision=None,
    expected_ids_by_slot=None
):

    config = get_crop_config()

    current_version = expected_version or config.get("schedule_version")

    if not current_version:
        return 0

    now = datetime.now(IST)

    documents = list(
        firestore_db
        .collection(COLLECTION)
        .where(
            filter=FieldFilter(
                "date", ">=", now.date().isoformat()
            )
        )
        .stream(
            retry=None,
            timeout=30
        )
    )

    cancelled = 0
    expected_ids_by_slot = expected_ids_by_slot or {}

    def is_eligible(schedule, doc_id):

        if schedule.get("status") != "Scheduled":
            return False

        if schedule.get("actual_start") is not None:
            return False

        if schedule.get("execution_approved") is not False:
            return False

        slot = (schedule.get("date"), schedule.get("pump_id"))
        expected_id = expected_ids_by_slot.get(slot)

        is_outdated_version = schedule.get("schedule_version") != current_version
        is_duplicate_slot = expected_id is not None and doc_id != expected_id

        if not is_outdated_version and not is_duplicate_slot:
            return False

        start = schedule.get("scheduled_start")

        if start is None:
            return False

        start_aware = (
            start.replace(tzinfo=timezone.utc)
            if start.tzinfo is None
            else start
        )

        if start_aware <= now:
            return False

        return True

    for document in documents:

        # Filter before opening a transaction.
        if not is_eligible(document.to_dict(), document.id):
            continue

        if (
            expected_version is not None
            and not verify_config_version(expected_version, expected_revision)
        ):
            logger.warning(
                "Stopping outdated cancellation: config changed from %s",
                expected_version
            )
            break

        transaction = firestore_db.transaction(
            max_attempts=3
        )

        @firestore.transactional
        def cancel_if_eligible(transaction):

            snapshot = document.reference.get(
                transaction=transaction,
                timeout=15
            )

            if not snapshot.exists:
                return False

            # Revalidate inside the transaction.
            if not is_eligible(snapshot.to_dict(), document.id):
                return False

            transaction.update(
                document.reference,
                {
                    "status": "Cancelled",
                    "execution_approved": False,
                    "cancellation_reason":
                        "Planting configuration changed or duplicate superseded",
                    "cancelled_at":
                        firestore.SERVER_TIMESTAMP
                }
            )

            return True

        if retry_firestore_op(lambda: cancel_if_eligible(transaction)):

            cancelled += 1

    if cancelled > 0:
        try:
            log_activity(
                event_type="SCHEDULE_CANCELLED",
                title="Outdated Schedules Cancelled",
                source_id=f"cancel_batch:{current_version}:{cancelled}",
                description=(
                    f"Cancelled {cancelled} outdated or superseded "
                    f"upcoming schedule(s) for version {current_version}."
                ),
                status="Cancelled",
                source="Farm Scheduler",
                metadata={
                    "schedule_version": current_version,
                    "cancelled_count": cancelled
                }
            )
        except Exception as exc:
            logger.warning("Failed to log SCHEDULE_CANCELLED: %r", exc)

    return cancelled


# ==========================================
# 9. SYNCHRONIZE UPCOMING SCHEDULES
# ==========================================

def synchronize_schedules(days=360):

    owner_id = f"{os.getpid()}:{uuid4().hex[:8]}"

    if not acquire_sync_lock(owner_id):
        return {
            "success": False,
            "conflict": True,
            "message": "Another schedule synchronization is currently in progress. Retry shortly."
        }

    try:
        config = get_crop_config()

        if not config.get("planting_date"):

            return {
                "success": False,
                "message": "Planting date not configured"
            }

        if not config.get("schedule_version"):
            config = ensure_schedule_version()

        target_version = config["schedule_version"]
        target_revision = config.get("config_revision")

        schedules = generate_upcoming_schedules(
            days,
            config=config
        )

        now = datetime.now(IST)

        # Never create operations whose planned
        # starting time has already passed.

        schedules = [
            schedule
            for schedule in schedules
            if schedule["scheduled_start"] > now
        ]

        if not verify_config_version(target_version, target_revision):
            return {
                "success": False,
                "conflict": True,
                "message": "Crop configuration changed during schedule generation; stale write aborted."
            }

        expected_ids_by_slot = {
            (s["date"], s["pump_id"]): s["schedule_id"]
            for s in schedules
        }

        cancelled = cancel_outdated_schedules(
            expected_version=target_version,
            expected_revision=target_revision,
            expected_ids_by_slot=expected_ids_by_slot
        )

        if not verify_config_version(target_version, target_revision):
            return {
                "success": False,
                "conflict": True,
                "cancelled": cancelled,
                "message": "Crop configuration changed before schedule save; stale write aborted."
            }

        existing_future_docs = list(
            firestore_db
            .collection(COLLECTION)
            .where(
                filter=FieldFilter(
                    "date", ">=", now.date().isoformat()
                )
            )
            .stream(retry=None, timeout=30)
        )
        running_slots, _ = detect_active_conflicts(existing_future_docs)

        result = save_schedules(
            schedules,
            expected_version=target_version,
            expected_revision=target_revision,
            running_slots=running_slots
        )

        if result.get("aborted_stale"):
            return {
                "success": False,
                "conflict": True,
                "cancelled": cancelled,
                **result,
                "message": "Configuration changed mid-synchronization; stale write aborted."
            }

        return {
            "success": True,

            "planting_date": config["planting_date"],
            "harvest_date": config["harvest_date"],
            "schedule_version": target_version,
            "config_revision": target_revision,

            "cancelled": cancelled,

            **result,

            "automatic_execution": False
        }
    finally:
        release_sync_lock(owner_id)
