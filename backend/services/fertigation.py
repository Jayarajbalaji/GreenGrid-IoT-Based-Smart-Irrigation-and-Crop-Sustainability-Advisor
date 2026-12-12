
from datetime import timedelta

from .crop_lifecycle import (
    calculate_crop_lifecycle,
    parse_date
)


FERTIGATION_STAGES = [
    {
        "name": "Root Establishment",
        "start_week": 1,
        "end_week": 4,
        "fertilizers": {
            "NPK 19:19:19": 2.5,
            "MAP 12:61:0": 2.5
        }
    },
    {
        "name": "Early Vegetative",
        "start_week": 5,
        "end_week": 12,
        "fertilizers": {
            "NPK 19:19:19": 4,
            "Urea 46:0:0": 4
        }
    },
    {
        "name": "Peak Vegetative",
        "start_week": 13,
        "end_week": 22,
        "fertilizers": {
            "Urea": 6,
            "SOP 0:0:50": 5,
            "MAP": 1.5
        }
    },
    {
        "name": "Shooting / Flowering",
        "start_week": 23,
        "end_week": 30,
        "fertilizers": {
            "Urea": 4,
            "SOP": 8
        }
    },
    {
        "name": "Bunch Development",
        "start_week": 31,
        "end_week": 38,
        "fertilizers": {
            "SOP": 10
        }
    }
]


def calculate_fertigation(
    planting_date,
    selected_date=None,
    plant_count=1200,
    solution_flow_lph=None,
    concentration_gpl=None
):

    if plant_count <= 0:
        raise ValueError("Plant count must be positive")

    lifecycle = calculate_crop_lifecycle(
        planting_date,
        selected_date
    )

    elapsed = lifecycle["elapsed_days"]
    week = lifecycle["completed_weeks"]

    if not lifecycle["is_active"]:
        return {
            "scheduled": False,
            "reason": "Outside active crop lifecycle"
        }

    if week >= 39:
        return {
            "scheduled": False,
            "reason": "Fertilizer application completed",
            "growth_stage": "Maturation / Harvest",
            "fertilizers": [],
            "next_fertigation_date": None
        }

    next_week = week + 1

    next_date = (
        parse_date(planting_date)
        + timedelta(days=next_week * 7)
        if next_week <= 38
        else None
    )

    scheduled = (
        elapsed > 0
        and elapsed % 7 == 0
        and 1 <= week <= 38
    )

    if not scheduled:
        return {
            "scheduled": False,
            "reason": "No fertigation scheduled today",
            "next_fertigation_date": (
                next_date.isoformat()
                if next_date else None
            )
        }

    stage = next(
        stage for stage in FERTIGATION_STAGES
        if stage["start_week"]
        <= week
        <= stage["end_week"]
    )

    fertilizers = []

    for name, dose in stage["fertilizers"].items():

        total_grams = dose * plant_count

        fertilizers.append({
            "name": name,
            "dose_per_plant_g": dose,
            "total_grams": total_grams,
            "total_kg": round(total_grams / 1000, 3)
        })

    total_grams = sum(
        item["total_grams"]
        for item in fertilizers
    )

    runtime = None
    solution_litres = None

    if (
        solution_flow_lph is not None
        and concentration_gpl is not None
    ):
        if (
            solution_flow_lph <= 0
            or concentration_gpl <= 0
        ):
            raise ValueError(
                "Calibration values must be positive"
            )

        solution_litres = (
            total_grams / concentration_gpl
        )

        runtime = (
            solution_litres / solution_flow_lph
        ) * 60

    return {
        "scheduled": True,
        "pump_id": "relay_2",
        "operation": "Fertigation",

        "completed_week": week,
        "growth_stage": stage["name"],

        "plant_count": plant_count,
        "fertilizers": fertilizers,
        "total_fertilizer_kg": round(
            total_grams / 1000, 3
        ),

        "solution_litres": solution_litres,

        "runtime_minutes": (
            round(runtime, 2)
            if runtime is not None else None
        ),

        "calibration_required": runtime is None,

        "next_fertigation_date": (
            next_date.isoformat()
            if next_date else None
        ),

        "automatic_execution_approved": False
    }
