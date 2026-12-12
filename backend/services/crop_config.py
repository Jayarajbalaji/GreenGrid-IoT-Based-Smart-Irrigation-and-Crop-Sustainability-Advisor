
from datetime import date
from uuid import uuid4

from firebase_admin import firestore

try:
    from backend.firebase_config import firestore_db
except ModuleNotFoundError as exc:
    if exc.name != "backend":
        raise
    from firebase_config import firestore_db

from .crop_lifecycle import calculate_harvest_date
from .activity_logger import log_activity


COLLECTION = "crop_config"
DOCUMENT = "banana_crop"


DEFAULT_CONFIG = {
    "crop_name": "Banana",
    "planting_date": None,
    "harvest_date": None,

    "crop_duration": 360,
    "month_duration": 30,

    "plant_count": 1200,
    "drippers_per_plant": 2,
    "flow_per_dripper": 4.0,

    "irrigation_start_time": "06:00",
    "fertigation_start_time": "09:00",

    "solution_flow_lph": None,
    "concentration_gpl": None,

    "max_soil_moisture": 80.0,
    "max_runtime_minutes": 180.0,

    "config_revision": 0,
    "schedule_version": None,

    "simulation_execution_enabled": False,
    "automatic_irrigation": False,
    "automatic_fertigation": False,
    "physical_operation_enabled": False,

    "timezone": "Asia/Kolkata"
}


def get_config_reference():

    return (
        firestore_db
        .collection(COLLECTION)
        .document(DOCUMENT)
    )


def get_crop_config():

    snapshot = get_config_reference().get(
        retry=None,
        timeout=15
    )

    if not snapshot.exists:
        return DEFAULT_CONFIG.copy()

    merged = {
        **DEFAULT_CONFIG,
        **snapshot.to_dict()
    }
    # Hard safety invariant: physical operation is never enabled here.
    merged["physical_operation_enabled"] = False
    return merged


def ensure_schedule_version():
    """Atomically initialize schedule_version/config_revision if missing."""
    reference = get_config_reference()
    transaction = firestore_db.transaction(max_attempts=5)

    @firestore.transactional
    def _ensure(tx):
        snapshot = reference.get(transaction=tx, timeout=15)
        current = (
            {**DEFAULT_CONFIG, **snapshot.to_dict()}
            if snapshot.exists
            else DEFAULT_CONFIG.copy()
        )
        if current.get("schedule_version"):
            return current

        new_version = str(uuid4())
        new_revision = int(current.get("config_revision") or 0) + 1
        updated = {
            **current,
            "schedule_version": new_version,
            "config_revision": new_revision,
            "physical_operation_enabled": False,
            "updated_at": firestore.SERVER_TIMESTAMP
        }
        tx.set(reference, updated, merge=True)
        return {**updated, "physical_operation_enabled": False}

    return _ensure(transaction)


def update_planting_date(
    planting_date,
    confirmed=False
):

    planting = date.fromisoformat(planting_date)
    harvest = calculate_harvest_date(planting)
    reference = get_config_reference()
    transaction = firestore_db.transaction(max_attempts=5)

    @firestore.transactional
    def _update(tx):
        snapshot = reference.get(transaction=tx, timeout=15)
        current = (
            {**DEFAULT_CONFIG, **snapshot.to_dict()}
            if snapshot.exists
            else DEFAULT_CONFIG.copy()
        )

        old_date = current.get("planting_date")

        if old_date == planting.isoformat():
            return current, old_date, None, False

        if old_date and not confirmed:
            raise ValueError(
                "Confirmation required to change planting date"
            )

        update_id = str(uuid4())
        next_revision = int(current.get("config_revision") or 0) + 1

        updated = {
            **current,

            "planting_date": planting.isoformat(),
            "harvest_date": harvest.isoformat(),

            "schedule_version": update_id,
            "config_revision": next_revision,

            "simulation_execution_enabled": False,
            "automatic_irrigation": False,
            "automatic_fertigation": False,
            "physical_operation_enabled": False,

            "updated_at": firestore.SERVER_TIMESTAMP
        }

        tx.set(reference, updated, merge=True)
        return updated, old_date, update_id, True

    updated_config, old_date, update_id, changed = _update(transaction)

    if not changed:
        return updated_config

    log_activity(
        event_type="PLANTING_DATE_UPDATED",
        title="Planting Date Updated",
        source_id=update_id,
        description=(
            f"Planting date changed from "
            f"{old_date or 'Not configured'} "
            f"to {planting.isoformat()}"
        ),
        source="Crop Configuration",
        metadata={
            "previous_planting_date": old_date,
            "new_planting_date": planting.isoformat(),
            "harvest_date": harvest.isoformat(),
            "schedule_version": update_id,
            "config_revision": updated_config["config_revision"]
        }
    )

    return get_crop_config()


def update_calibration(solution_flow_lph, concentration_gpl):
    """Transactionally update fertigation calibration and bump schedule version."""
    if solution_flow_lph is not None and solution_flow_lph <= 0:
        raise ValueError("Solution flow rate must be positive")
    if concentration_gpl is not None and concentration_gpl <= 0:
        raise ValueError("Solution concentration must be positive")

    reference = get_config_reference()
    transaction = firestore_db.transaction(max_attempts=5)

    @firestore.transactional
    def _update(tx):
        snapshot = reference.get(transaction=tx, timeout=15)
        current = (
            {**DEFAULT_CONFIG, **snapshot.to_dict()}
            if snapshot.exists
            else DEFAULT_CONFIG.copy()
        )
        new_version = str(uuid4())
        next_revision = int(current.get("config_revision") or 0) + 1
        updated = {
            **current,
            "solution_flow_lph": (
                float(solution_flow_lph)
                if solution_flow_lph is not None
                else None
            ),
            "concentration_gpl": (
                float(concentration_gpl)
                if concentration_gpl is not None
                else None
            ),
            "schedule_version": new_version,
            "config_revision": next_revision,
            "physical_operation_enabled": False,
            "updated_at": firestore.SERVER_TIMESTAMP
        }
        tx.set(reference, updated, merge=True)
        return updated

    _update(transaction)
    return get_crop_config()


def update_simulation_automation(
    simulation_execution_enabled=None,
    automatic_irrigation=None,
    automatic_fertigation=None,
    physical_operation_enabled=False,
    max_soil_moisture=None,
    max_runtime_minutes=None
):
    """Transactionally update simulation-only automation settings."""
    if physical_operation_enabled is True:
        raise ValueError("Physical motor operation cannot be enabled")

    if max_soil_moisture is not None and not (0 < float(max_soil_moisture) <= 100):
        raise ValueError("max_soil_moisture must be between 0 and 100")

    if max_runtime_minutes is not None and not (0 < float(max_runtime_minutes) <= 240):
        raise ValueError("max_runtime_minutes must be between 0 and 240")

    reference = get_config_reference()
    transaction = firestore_db.transaction(max_attempts=5)

    @firestore.transactional
    def _update(tx):
        snapshot = reference.get(transaction=tx, timeout=15)
        current = (
            {**DEFAULT_CONFIG, **snapshot.to_dict()}
            if snapshot.exists
            else DEFAULT_CONFIG.copy()
        )

        next_revision = int(current.get("config_revision") or 0) + 1
        updated = {
            **current,
            "config_revision": next_revision,
            "physical_operation_enabled": False,
            "updated_at": firestore.SERVER_TIMESTAMP
        }

        if simulation_execution_enabled is not None:
            updated["simulation_execution_enabled"] = bool(simulation_execution_enabled)
            if not updated["simulation_execution_enabled"]:
                updated["automatic_irrigation"] = False
                updated["automatic_fertigation"] = False

        if automatic_irrigation is not None:
            if automatic_irrigation and not updated.get("simulation_execution_enabled"):
                raise ValueError(
                    "Enable simulation execution mode before enabling automatic irrigation"
                )
            updated["automatic_irrigation"] = bool(automatic_irrigation)

        if automatic_fertigation is not None:
            if automatic_fertigation and not updated.get("simulation_execution_enabled"):
                raise ValueError(
                    "Enable simulation execution mode before enabling automatic fertigation"
                )
            updated["automatic_fertigation"] = bool(automatic_fertigation)

        if max_soil_moisture is not None:
            updated["max_soil_moisture"] = float(max_soil_moisture)

        if max_runtime_minutes is not None:
            updated["max_runtime_minutes"] = float(max_runtime_minutes)

        tx.set(reference, updated, merge=True)
        return updated

    _update(transaction)
    return get_crop_config()
