
from backend.services.farm_scheduler import (
    generate_upcoming_schedules
)


print("=" * 65)
print("SMART BANANA FARM - SCHEDULER TEST")
print("=" * 65)


schedules = generate_upcoming_schedules(days=30)

irrigation_count = 0
fertigation_count = 0

for schedule in schedules:

    operation = schedule["operation"]

    if operation == "Irrigation":
        irrigation_count += 1

    elif operation == "Fertigation":
        fertigation_count += 1

    print(
        schedule["date"],
        "|",
        operation,
        "|",
        schedule["scheduled_start"].strftime("%H:%M"),
        "|",
        schedule["planned_runtime_minutes"],
        "minutes",
        "|",
        schedule["status"]
    )

    assert schedule["execution_approved"] is False


ids = [
    schedule["schedule_id"]
    for schedule in schedules
]

assert len(ids) == len(set(ids))


print("\n" + "=" * 65)

print("Irrigation schedules :", irrigation_count)
print("Fertigation schedules:", fertigation_count)
print("Total schedules      :", len(schedules))

print("Duplicate IDs        : NONE")
print("Automatic execution  : DISABLED")

print("=" * 65)

print("FARM SCHEDULER TEST PASSED")
