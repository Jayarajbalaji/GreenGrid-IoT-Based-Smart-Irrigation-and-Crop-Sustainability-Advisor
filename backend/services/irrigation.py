
from .crop_lifecycle import calculate_crop_lifecycle


IRRIGATION_STAGES = [
    {
        "name": "Root Establishment",
        "start_day": 1,
        "end_day": 60,
        "min_water": 4,
        "max_water": 6
    },
    {
        "name": "Early Vegetative",
        "start_day": 61,
        "end_day": 120,
        "min_water": 8,
        "max_water": 12
    },
    {
        "name": "Peak Vegetative",
        "start_day": 121,
        "end_day": 240,
        "min_water": 15,
        "max_water": 20
    },
    {
        "name": "Maturation",
        "start_day": 241,
        "end_day": 360,
        "min_water": 12,
        "max_water": 15
    }
]


def calculate_irrigation(
    planting_date,
    selected_date=None,
    plant_count=1200,
    drippers_per_plant=2,
    flow_per_dripper=4,
    target_water=None
):

    lifecycle = calculate_crop_lifecycle(
        planting_date,
        selected_date
    )

    if not lifecycle["is_active"]:
        return {
            "scheduled": False,
            "reason": "Outside active crop lifecycle",
            "water_per_plant": 0,
            "runtime_minutes": 0
        }

    crop_day = lifecycle["crop_day"]

    stage = next(
        stage for stage in IRRIGATION_STAGES
        if stage["start_day"]
        <= crop_day
        <= stage["end_day"]
    )

    if plant_count <= 0:
        raise ValueError("Plant count must be positive")

    if drippers_per_plant <= 0 or flow_per_dripper <= 0:
        raise ValueError("Dripper flow must be positive")

    total_flow = drippers_per_plant * flow_per_dripper

    if target_water is None:
        target_water = (
            stage["min_water"] + stage["max_water"]
        ) / 2

    if not (
        stage["min_water"]
        <= target_water
        <= stage["max_water"]
    ):
        raise ValueError(
            "Water target is outside the stage range"
        )

    runtime = (target_water / total_flow) * 60

    return {
        "scheduled": True,
        "pump_id": "relay_1",
        "operation": "Irrigation",

        "crop_day": crop_day,
        "crop_month": lifecycle["current_month"],
        "growth_stage": stage["name"],

        "min_water_per_plant": stage["min_water"],
        "max_water_per_plant": stage["max_water"],
        "water_per_plant": target_water,

        "plant_count": plant_count,
        "total_water_litres": round(
            target_water * plant_count, 2
        ),

        "drippers_per_plant": drippers_per_plant,
        "flow_per_dripper": flow_per_dripper,
        "total_flow_per_plant": total_flow,

        "runtime_minutes": round(runtime, 2),

        "requires_safety_validation": True,
        "automatic_execution_approved": False
    }
