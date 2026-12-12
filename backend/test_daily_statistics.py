
import json

from datetime import timedelta

from backend.services.crop_lifecycle import today_ist

from backend.services.daily_statistics import (
    get_daily_statistics,
    get_day_range,
    calculate_overlap_seconds
)


print("=" * 65)
print("DAILY FARM STATISTICS TEST")
print("=" * 65)


today = today_ist()

yesterday = today - timedelta(days=1)

tomorrow = today + timedelta(days=1)


# TEST 1: Today's statistics

print("\nTEST 1: Today's statistics")

result = get_daily_statistics(
    today.isoformat()
)

assert result["date_type"] == "Today"

print("Date:", result["date"])

print(
    "Sensor readings:",
    result["sensor_reading_count"]
)

print(
    "Irrigation runtime:",
    result["motor_statistics"]["relay_1"][
        "total_runtime_seconds"
    ],
    "seconds"
)

print(
    "Fertigation runtime:",
    result["motor_statistics"]["relay_2"][
        "total_runtime_seconds"
    ],
    "seconds"
)

print(
    "AI summary:",
    json.dumps(
        result["ai_summary"],
        indent=4,
        default=str
    )
)

print("Alerts:", result["alert_count"])

print("Activities:", result["activity_count"])

print("PASSED")


# TEST 2: Historical date

print("\nTEST 2: Historical statistics")

past = get_daily_statistics(
    yesterday.isoformat()
)

assert past["date_type"] == "Past"

assert past["motor_statistics"]["relay_1"][
    "live_state"
] is None

print("Historical date:", past["date"])

print("PASSED")


# TEST 3: Future date

print("\nTEST 3: Future date protection")

future = get_daily_statistics(
    tomorrow.isoformat()
)

assert future["date_type"] == "Future"

assert future["sensor_reading_count"] is None

assert future["motor_statistics"] is None

assert future["actual_data_available"] is False

print("No fabricated future data")

print("PASSED")


# TEST 4: Runtime date boundary

print("\nTEST 4: Cross-midnight interval calculation")

start, end = get_day_range(
    today.isoformat()
)

runtime = calculate_overlap_seconds(
    start - timedelta(minutes=10),
    start + timedelta(minutes=20),
    start,
    end
)

assert runtime == 1200

print("Correct daily overlap: 20 minutes")

print("PASSED")


# TEST 5: Runtime validation

print("\nTEST 5: Runtime validation")

for motor in result["motor_statistics"].values():

    assert motor["total_runtime_seconds"] >= 0

print("PASSED")


print("\n" + "=" * 65)
print("ALL 5 DAILY STATISTICS TESTS PASSED")
print("=" * 65)
