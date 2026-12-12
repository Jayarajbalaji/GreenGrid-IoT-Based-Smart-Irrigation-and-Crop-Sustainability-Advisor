
import json

from backend.services.farm_scheduler import (
    synchronize_schedules,
    get_daily_schedules,
    get_monthly_schedules
)

from backend.services.crop_lifecycle import today_ist


print("=" * 65)
print("PERSISTENT FARM SCHEDULER TEST")
print("=" * 65)


print("\nTEST 1: Generate and save schedules")

first = synchronize_schedules(days=30)

print(json.dumps(first, indent=4, default=str))

assert first["success"] is True


print("\nTEST 2: Duplicate prevention")

second = synchronize_schedules(days=30)

print(json.dumps(second, indent=4, default=str))

assert second["created"] == 0


print("\nTEST 3: Daily schedules")

today = today_ist()

daily = get_daily_schedules(
    today.isoformat()
)

print("Date:", today)
print("Daily schedules:", len(daily))


print("\nTEST 4: Monthly schedules")

monthly = get_monthly_schedules(
    today.year,
    today.month
)

for day, schedules in sorted(monthly.items()):

    operations = [
        schedule["operation"]
        for schedule in schedules
    ]

    print(day, "|", ", ".join(operations))


print("\nTEST 5: Automatic execution protection")

for schedules in monthly.values():

    for schedule in schedules:

        assert schedule["execution_approved"] is False


print("\n" + "=" * 65)
print("ALL 5 PERSISTENT SCHEDULER TESTS PASSED")
print("=" * 65)
