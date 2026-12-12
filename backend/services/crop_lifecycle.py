
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

CROP_DURATION = 360
MONTH_DURATION = 30
TIMEZONE = "Asia/Kolkata"


def today_ist():
    return datetime.now(ZoneInfo(TIMEZONE)).date()


def parse_date(value):
    if isinstance(value, datetime):
        return value.date()

    if isinstance(value, date):
        return value

    return date.fromisoformat(value)


def calculate_harvest_date(planting_date):
    planting = parse_date(planting_date)

    return planting + timedelta(days=CROP_DURATION)


def get_growth_stage(crop_day, elapsed):
    if elapsed < 0:
        return "Not Planted"
    if elapsed >= CROP_DURATION:
        return "Harvest / Completed"
    if crop_day <= 60:
        return "Root Establishment"
    if crop_day <= 120:
        return "Early Vegetative"
    if crop_day <= 240:
        return "Peak Vegetative"
    return "Maturation"


def calculate_crop_lifecycle(
    planting_date,
    selected_date=None
):
    planting = parse_date(planting_date)

    selected = (
        parse_date(selected_date)
        if selected_date
        else today_ist()
    )

    harvest = calculate_harvest_date(planting)

    elapsed = (selected - planting).days

    active = 0 <= elapsed < CROP_DURATION

    completed_days = min(
        CROP_DURATION,
        max(0, elapsed)
    )

    if elapsed < 0:
        status = "Not Planted"
        crop_day = 0
        current_month = 0
        current_week = 0

    elif elapsed >= CROP_DURATION:
        status = "Completed"
        crop_day = CROP_DURATION
        current_month = 12
        current_week = 52

    else:
        status = "Growing"
        crop_day = elapsed + 1
        current_month = (elapsed // 30) + 1
        current_week = (elapsed // 7) + 1

    return {
        "planting_date": planting.isoformat(),
        "harvest_date": harvest.isoformat(),
        "selected_date": selected.isoformat(),

        "crop_duration": CROP_DURATION,
        "elapsed_days": completed_days,
        "crop_day": crop_day,

        "completed_months": completed_days // 30,
        "current_month": current_month,

        "completed_weeks": completed_days // 7,
        "current_week": current_week,

        "remaining_days": max(
            0,
            CROP_DURATION - completed_days
        ),

        "progress_percentage": round(
            completed_days / CROP_DURATION * 100,
            2
        ),

        "is_active": active,
        "is_planting_day": elapsed == 0,
        "is_harvest_day": elapsed == CROP_DURATION,

        "growth_stage": get_growth_stage(crop_day, elapsed),
        "status": status
    }
