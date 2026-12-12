
import json

from backend.services.crop_lifecycle import (
    calculate_crop_lifecycle
)

from backend.services.irrigation import (
    calculate_irrigation
)

from backend.services.fertigation import (
    calculate_fertigation
)


PLANTING_DATE = "2026-11-01"
SELECTED_DATE = "2026-11-29"


def display(title, result):
    print("\n" + "=" * 50)
    print(title)
    print("=" * 50)
    print(json.dumps(result, indent=4))


display(
    "CROP LIFECYCLE",
    calculate_crop_lifecycle(
        PLANTING_DATE,
        SELECTED_DATE
    )
)

display(
    "IRRIGATION SCHEDULE",
    calculate_irrigation(
        PLANTING_DATE,
        SELECTED_DATE
    )
)

display(
    "FERTIGATION SCHEDULE",
    calculate_fertigation(
        PLANTING_DATE,
        SELECTED_DATE
    )
)

print("\nCALCULATION TEST COMPLETED")
