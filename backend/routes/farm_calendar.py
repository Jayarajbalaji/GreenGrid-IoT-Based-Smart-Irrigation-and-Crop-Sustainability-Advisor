
from datetime import date
from calendar import monthrange
from typing import Optional

from fastapi import APIRouter, Depends, HTTPException, Query
from firebase_admin import firestore
from pydantic import BaseModel

try:
    from backend.auth import verify_api_access
    from backend.firebase_config import firestore_db
    from backend.services.crop_config import (
        get_crop_config,
        update_calibration,
        update_planting_date,
        update_simulation_automation
    )
    from backend.services.crop_lifecycle import (
        calculate_crop_lifecycle,
        today_ist
    )
    from backend.services.irrigation import calculate_irrigation
    from backend.services.fertigation import calculate_fertigation
    from backend.services.activity_logger import (
        get_daily_activities,
        get_monthly_activities
    )
    from backend.services.farm_scheduler import (
        synchronize_schedules,
        get_daily_schedules,
        get_monthly_schedules
    )
    from backend.services.schedule_lifecycle import (
        refresh_schedule_lifecycle
    )
    from backend.services.scheduler_status import (
        get_scheduler_status,
        get_system_connectivity
    )
    from backend.services.daily_statistics import (
        get_daily_statistics
    )
except ModuleNotFoundError as exc:
    if exc.name != "backend":
        raise
    from auth import verify_api_access
    from firebase_config import firestore_db
    from services.crop_config import (
        get_crop_config,
        update_calibration,
        update_planting_date,
        update_simulation_automation
    )
    from services.crop_lifecycle import (
        calculate_crop_lifecycle,
        today_ist
    )
    from services.irrigation import calculate_irrigation
    from services.fertigation import calculate_fertigation
    from services.activity_logger import (
        get_daily_activities,
        get_monthly_activities
    )
    from services.farm_scheduler import (
        synchronize_schedules,
        get_daily_schedules,
        get_monthly_schedules
    )
    from services.schedule_lifecycle import (
        refresh_schedule_lifecycle
    )
    from services.scheduler_status import (
        get_scheduler_status,
        get_system_connectivity
    )
    from services.daily_statistics import (
        get_daily_statistics
    )

router = APIRouter(
    prefix="/api/farm-calendar",
    tags=["Farm Activity Calendar"]
)


class PlantingDateRequest(BaseModel):
    planting_date: date
    confirmed: bool = False


class CalibrationRequest(BaseModel):
    solution_flow_lph: Optional[float] = None
    concentration_gpl: Optional[float] = None


class AutomationSettingsRequest(BaseModel):
    simulation_execution_enabled: Optional[bool] = None
    automatic_irrigation: Optional[bool] = None
    automatic_fertigation: Optional[bool] = None
    physical_operation_enabled: bool = False
    max_soil_moisture: Optional[float] = None
    max_runtime_minutes: Optional[float] = None


class ScheduleApprovalRequest(BaseModel):
    approved: bool = True


# ==========================================
# CROP CONFIGURATION
# ==========================================

@router.get("/config")
def crop_configuration():
    config = get_crop_config()
    planting = config.get("planting_date")
    return {
        **config,
        "current_lifecycle": (
            calculate_crop_lifecycle(planting)
            if planting
            else None
        )
    }


# ==========================================
# UPDATE PLANTING DATE
# ==========================================


@router.put("/planting-date")
def set_planting_date(
    request: PlantingDateRequest,
    _auth=Depends(verify_api_access)
):

    try:

        config = update_planting_date(
            request.planting_date.isoformat(),
            request.confirmed
        )

    except ValueError as error:

        raise HTTPException(
            status_code=400,
            detail=str(error)
        )

    try:

        schedule_result = refresh_schedule_lifecycle()

    except Exception as error:

        print(
            "[SCHEDULE SYNC ERROR]",
            repr(error)
        )

        return {
            **config,
            "schedule_sync": {
                "success": False,
                "message":
                    "Planting date saved. Schedule synchronization must be retried."
            }
        }

    return {
        **config,
        "schedule_sync": schedule_result
    }


# ==========================================
# DAILY PLAN
# ==========================================

def build_daily_plan(config, selected_date):

    planting = config.get("planting_date")

    if not planting:
        return {
            "lifecycle": None,
            "irrigation": None,
            "fertigation": None
        }

    lifecycle = calculate_crop_lifecycle(
        planting,
        selected_date
    )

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

    return {
        "lifecycle": lifecycle,
        "irrigation": irrigation,
        "fertigation": fertigation
    }


# ==========================================
# DAILY CALENDAR
# ==========================================

@router.get("/daily/{selected_date}")
def daily_calendar(selected_date: date):

    config = get_crop_config()

    selected = selected_date.isoformat()

    today = today_ist()

    if selected_date < today:
        date_type = "Past"

    elif selected_date == today:
        date_type = "Today"

    else:
        date_type = "Future"

    activities = get_daily_activities(selected)

    plan = (
        build_daily_plan(config, selected)
        if date_type != "Past"
        else None
    )

    return {
        "date": selected,
        "date_type": date_type,

        "configured": bool(
            config.get("planting_date")
        ),

        "crop_config": config,
        "plan": plan,

        "activities": activities,
        "activity_count": len(activities)
    }


# ==========================================
# MONTHLY CALENDAR
# ==========================================

@router.get("/monthly")
def monthly_calendar(
    year: int = Query(..., ge=1900, le=9998),
    month: int = Query(..., ge=1, le=12)
):

    config = get_crop_config()

    today = today_ist()

    historical = get_monthly_activities(
        year,
        month
    )

    monthly_schedules = get_monthly_schedules(
        year,
        month
    )

    number_of_days = monthrange(
        year,
        month
    )[1]

    calendar_days = []

    for day in range(1, number_of_days + 1):

        selected = date(year, month, day)

        date_key = selected.isoformat()

        activities = historical.get(
            date_key,
            []
        )

        day_schedules = monthly_schedules.get(
            date_key,
            []
        )

        indicators = set()

        for activity in activities:

            event_type = activity.get(
                "event_type",
                ""
            )

            if event_type in {
                "IRRIGATION_ON",
                "IRRIGATION_OFF"
            }:
                indicators.add("irrigation")

            elif event_type in {
                "FERTIGATION_ON",
                "FERTIGATION_OFF"
            }:
                indicators.add("fertigation")

        for sched in day_schedules:
            sched_status = sched.get("status")
            if selected < today and sched_status not in (
                "Completed",
                "Running",
                "Emergency Stopped"
            ):
                continue
            if selected >= today and sched_status == "Cancelled":
                continue
            pump_id = sched.get("pump_id")
            if pump_id == "relay_1":
                indicators.add("irrigation")
            elif pump_id == "relay_2":
                indicators.add("fertigation")

        if date_key == config.get("planting_date"):
            indicators.add("planting")

        if date_key == config.get("harvest_date"):
            indicators.add("harvest")

        if (
            selected >= today
            and config.get("planting_date")
        ):

            plan = build_daily_plan(
                config,
                date_key
            )

            if plan["irrigation"]["scheduled"]:
                indicators.add("irrigation")

            if plan["fertigation"]["scheduled"]:
                indicators.add("fertigation")

        calendar_days.append({
            "date": date_key,
            "day": day,

            "is_today": selected == today,
            "is_past": selected < today,
            "is_future": selected > today,

            "indicators": sorted(indicators),

            "activity_count": len(activities)
        })

    return {
        "year": year,
        "month": month,
        "today": today.isoformat(),

        "configured": bool(
            config.get("planting_date")
        ),

        "days": calendar_days
    }


# ==========================================
# GENERATE AND SAVE UPCOMING SCHEDULES
# ==========================================

@router.put("/calibration")
def set_fertigation_calibration(
    request: CalibrationRequest,
    _auth=Depends(verify_api_access)
):
    try:
        config = update_calibration(
            request.solution_flow_lph,
            request.concentration_gpl
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))

    try:
        schedule_result = refresh_schedule_lifecycle()
    except Exception as error:
        print("[CALIBRATION SYNC ERROR]", repr(error))
        return {
            **config,
            "schedule_sync": {
                "success": False,
                "message": "Calibration saved. Schedule synchronization must be retried."
            }
        }

    return {
        **config,
        "schedule_sync": schedule_result
    }


@router.put("/automation")
def set_simulation_automation(
    request: AutomationSettingsRequest,
    _auth=Depends(verify_api_access)
):
    try:
        return update_simulation_automation(
            simulation_execution_enabled=request.simulation_execution_enabled,
            automatic_irrigation=request.automatic_irrigation,
            automatic_fertigation=request.automatic_fertigation,
            physical_operation_enabled=request.physical_operation_enabled,
            max_soil_moisture=request.max_soil_moisture,
            max_runtime_minutes=request.max_runtime_minutes
        )
    except ValueError as error:
        raise HTTPException(status_code=400, detail=str(error))


@router.post("/schedules/{schedule_id}/approve")
def set_schedule_approval(
    schedule_id: str,
    request: ScheduleApprovalRequest,
    _auth=Depends(verify_api_access)
):
    config = get_crop_config()
    doc_ref = firestore_db.collection("farm_schedules").document(schedule_id)
    snapshot = doc_ref.get(timeout=15)
    if not snapshot.exists:
        raise HTTPException(status_code=404, detail="Schedule not found")

    sched = snapshot.to_dict() or {}
    if sched.get("schedule_version") != config.get("schedule_version"):
        raise HTTPException(
            status_code=409,
            detail="Cannot approve outdated schedule version"
        )
    if sched.get("status") not in ("Scheduled", "Failed", "Emergency Stopped"):
        raise HTTPException(
            status_code=409,
            detail=f"Schedule in status '{sched.get('status')}' cannot be approved"
        )
    if request.approved and sched.get("calibration_required"):
        raise HTTPException(
            status_code=400,
            detail="Cannot approve fertigation schedule while calibration is required"
        )

    updates = {
        "execution_approved": bool(request.approved),
        "requires_manual_approval": False if request.approved else sched.get("requires_manual_approval", False),
        "updated_at": firestore.SERVER_TIMESTAMP
    }
    if request.approved and sched.get("status") in ("Failed", "Emergency Stopped"):
        updates["status"] = "Scheduled"
        updates["actual_start"] = None
        updates["actual_end"] = None
        updates["actual_runtime_seconds"] = None
        updates["failure_reason"] = None

    doc_ref.update(updates)
    return {
        "success": True,
        "schedule_id": schedule_id,
        "execution_approved": bool(request.approved)
    }


@router.post("/schedules/sync")
def sync_farm_schedules(
    days: int = Query(default=360, ge=1, le=360),
    _auth=Depends(verify_api_access)
):

    try:

        return synchronize_schedules(days)

    except Exception as error:

        print("[SCHEDULER ERROR]", repr(error))

        raise HTTPException(
            status_code=500,
            detail="Schedule synchronization failed"
        )


# ==========================================
# GET DAILY SAVED SCHEDULES
# ==========================================

@router.get("/schedules/daily/{selected_date}")
def read_daily_schedules(selected_date: date):

    schedules = get_daily_schedules(
        selected_date.isoformat()
    )

    return {
        "date": selected_date.isoformat(),
        "total": len(schedules),
        "schedules": schedules
    }


# ==========================================
# GET MONTHLY SAVED SCHEDULES
# ==========================================

@router.get("/schedules/monthly")
def read_monthly_schedules(
    year: int = Query(ge=1900, le=9998),
    month: int = Query(ge=1, le=12)
):

    schedules = get_monthly_schedules(
        year,
        month
    )

    return {
        "year": year,
        "month": month,
        "total": sum(
            len(items)
            for items in schedules.values()
        ),
        "schedules": schedules
    }


@router.post("/schedules/refresh")
def refresh_farm_schedules(_auth=Depends(verify_api_access)):

    try:

        return refresh_schedule_lifecycle()

    except Exception as error:

        print(
            "[SCHEDULE REFRESH ERROR]",
            repr(error)
        )

        raise HTTPException(
            status_code=500,
            detail="Schedule refresh failed"
        )


# ==========================================
# DAILY FARM STATISTICS API
# ==========================================

@router.get("/statistics/{selected_date}")
def read_daily_statistics(selected_date: date):

    try:

        return get_daily_statistics(
            selected_date.isoformat()
        )

    except Exception as error:

        print(
            "[DAILY STATISTICS ERROR]",
            repr(error)
        )

        raise HTTPException(
            status_code=500,
            detail="Unable to retrieve daily farm statistics"
        )


# ==========================================
# BACKGROUND SCHEDULER STATUS API
# ==========================================

@router.get("/scheduler/status")
def read_scheduler_status():

    try:

        return get_scheduler_status()

    except Exception as error:

        print(
            "[SCHEDULER STATUS ERROR]",
            repr(error)
        )

        raise HTTPException(
            status_code=503,
            detail="Scheduler status unavailable"
        )


# ==========================================
# SYSTEM CONNECTIVITY API
# ==========================================

@router.get("/connectivity")
def read_system_connectivity():

    return get_system_connectivity()
