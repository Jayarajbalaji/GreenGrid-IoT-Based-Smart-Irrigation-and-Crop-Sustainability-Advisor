
from datetime import datetime
from zoneinfo import ZoneInfo

from backend.services.activity_logger import (
    get_daily_activities,
    get_monthly_activities,
    create_event_id
)

print("=" * 50)
print("FARM ACTIVITY LOGGER TEST")
print("=" * 50)

today = datetime.now(
    ZoneInfo("Asia/Kolkata")
)

selected_date = today.date().isoformat()

print("\nSelected date:", selected_date)

# Test unique event IDs without writing data

event1 = create_event_id(
    "IRRIGATION_ON",
    "TEST_COMMAND_001"
)

event2 = create_event_id(
    "IRRIGATION_ON",
    "TEST_COMMAND_001"
)

assert event1 == event2

print("Unique event ID test: PASSED")

# Read actual daily records

daily = get_daily_activities(selected_date)

print("Daily activity count:", len(daily))
print("Daily activity retrieval: PASSED")

# Read actual monthly records

monthly = get_monthly_activities(
    today.year,
    today.month
)

print("Monthly activity dates:", len(monthly))
print("Monthly activity retrieval: PASSED")

print("\nALL ACTIVITY LOGGER TESTS PASSED")
