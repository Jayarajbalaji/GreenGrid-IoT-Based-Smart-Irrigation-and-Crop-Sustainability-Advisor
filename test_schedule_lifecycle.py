
import json

from backend.services.crop_config import get_crop_config

from backend.services.schedule_lifecycle import (
    refresh_schedule_lifecycle
)


print("=" * 65)
print("FARM SCHEDULE LIFECYCLE TEST")
print("=" * 65)


before = get_crop_config()

print("\nPlanting date:", before["planting_date"])
print("Harvest date :", before["harvest_date"])


print("\nTEST 1: Refresh schedule lifecycle")

first = refresh_schedule_lifecycle()

print(json.dumps(first, indent=4, default=str))

assert first["success"] is True


print("\nTEST 2: Duplicate protection")

second = refresh_schedule_lifecycle()

assert second["created"] == 0

print("Duplicate protection: PASSED")


print("\nTEST 3: Automatic execution protection")

assert second["automatic_execution"] is False

print("Automatic execution: DISABLED")


print("\nTEST 4: Crop configuration preservation")

after = get_crop_config()

assert before["planting_date"] == after["planting_date"]

assert before["harvest_date"] == after["harvest_date"]

print("Crop configuration: PRESERVED")


print("\n" + "=" * 65)
print("ALL 4 SCHEDULE LIFECYCLE TESTS PASSED")
print("=" * 65)
