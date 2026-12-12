
import json
import requests

from datetime import datetime
from zoneinfo import ZoneInfo


BASE_URL = (
    "http://127.0.0.1:8000"
    "/api/farm-calendar"
)

today = datetime.now(
    ZoneInfo("Asia/Kolkata")
).date()


def get(endpoint):

    response = requests.get(
        BASE_URL + endpoint,
        timeout=30
    )

    response.raise_for_status()

    return response.json()


print("=" * 65)
print("DASHBOARD CONNECTIVITY TEST")
print("=" * 65)


# TEST 1

print("\nTEST 1: Crop configuration")

config = get("/config")

assert "planting_date" in config

print("Planting:", config["planting_date"])
print("Harvest :", config["harvest_date"])
print("PASSED")


# TEST 2

print("\nTEST 2: Monthly calendar")

monthly = get(
    f"/monthly?year={today.year}"
    f"&month={today.month}"
)

assert "days" in monthly

print("Calendar days:", len(monthly["days"]))
print("PASSED")


# TEST 3

print("\nTEST 3: Daily calendar")

daily = get(
    f"/daily/{today.isoformat()}"
)

assert daily["date"] == today.isoformat()

print("PASSED")


# TEST 4

print("\nTEST 4: Daily statistics")

statistics = get(
    f"/statistics/{today.isoformat()}"
)

assert "sensor_reading_count" in statistics

print(
    "Sensor readings:",
    statistics["sensor_reading_count"]
)

print("PASSED")


# TEST 5

print("\nTEST 5: Saved schedules")

schedules = get(
    f"/schedules/daily/{today.isoformat()}"
)

assert "schedules" in schedules

print("Schedules:", schedules["total"])
print("PASSED")


# TEST 6

print("\nTEST 6: Scheduler status")

scheduler = get("/scheduler/status")

print(
    json.dumps(
        scheduler,
        indent=4,
        default=str
    )
)

assert scheduler["online"] is True

assert scheduler["state"] == "Running"

assert scheduler["automatic_execution"] is False

print("PASSED")


# TEST 7

print("\nTEST 7: System connectivity")

connectivity = get("/connectivity")

for key in (
    "backend",
    "realtime_database",
    "firestore",
    "scheduler",
    "motor_controller",
    "sensor"
):

    online = connectivity[key]["online"]

    print(
        key,
        ":",
        "CONNECTED" if online else "OFFLINE"
    )

    assert online is True, (
        f"{key} is not connected"
    )

assert connectivity["all_connected"] is True

print("PASSED")


print("\n" + "=" * 65)
print("ALL 7 DASHBOARD CONNECTIVITY TESTS PASSED")
print("=" * 65)
