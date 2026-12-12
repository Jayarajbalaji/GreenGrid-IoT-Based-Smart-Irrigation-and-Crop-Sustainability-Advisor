
from copy import deepcopy
from datetime import datetime, timedelta, timezone

from backend.services.background_scheduler import (
    evaluate_schedule,
    is_fresh,
    IST
)


NOW = datetime(
    2026, 11, 26, 6, 0,
    tzinfo=IST
).astimezone(timezone.utc)


BASE_CONFIG = {
    "planting_date": "2026-11-01",
    "harvest_date": "2027-10-27",
    "schedule_version": "TEST_VERSION",
    "automatic_irrigation": True,
    "automatic_fertigation": True,
    "physical_operation_enabled": False,
    "max_soil_moisture": 80,
    "max_runtime_minutes": 150
}


BASE_SCHEDULE = {
    "schedule_version": "TEST_VERSION",
    "pump_id": "relay_1",
    "operation": "Irrigation",
    "status": "Scheduled",
    "scheduled_start": NOW,
    "planned_runtime_minutes": 37.5,
    "execution_approved": True,
    "calibration_required": False
}


BASE_STATE = {
    "device_online": True,
    "status_fresh": True,
    "sensor_fresh": True,
    "soil_moisture": 45,

    "commands": {
        "emergency_stop": {
            "active": False
        },
        "relay_1": {
            "command_id": "OFF_1",
            "desired_state": False
        },
        "relay_2": {
            "command_id": "OFF_2",
            "desired_state": False
        }
    },

    "statuses": {
        "relay_1": {
            "state": "OFF",
            "confirmed": True,
            "simulated": True,
            "last_command_id": "OFF_1"
        },
        "relay_2": {
            "state": "OFF",
            "confirmed": True,
            "simulated": True,
            "last_command_id": "OFF_2"
        }
    }
}


def run_test(
    name,
    expected,
    schedule_changes=None,
    config_changes=None,
    state_changes=None,
    modifier=None
):

    schedule = deepcopy(BASE_SCHEDULE)

    config = deepcopy(BASE_CONFIG)

    state = deepcopy(BASE_STATE)

    schedule.update(schedule_changes or {})

    config.update(config_changes or {})

    state.update(state_changes or {})

    if modifier:

        modifier(schedule, config, state)

    result = evaluate_schedule(
        schedule,
        config,
        state,
        now=NOW
    )

    assert result["state"] == expected, result

    assert result["command_allowed"] is False

    print(
        name,
        "- PASSED |",
        result["reason"]
    )


print("=" * 65)
print("BACKGROUND FARM SCHEDULER TEST")
print("=" * 65)


run_test(
    "TEST 1: Valid simulated operation",
    "Ready"
)


run_test(
    "TEST 2: Future schedule",
    "Upcoming",
    schedule_changes={
        "scheduled_start":
            NOW + timedelta(hours=1)
    }
)


run_test(
    "TEST 3: Missed schedule",
    "Missed",
    schedule_changes={
        "scheduled_start":
            NOW - timedelta(minutes=10)
    }
)


run_test(
    "TEST 4: Emergency stop",
    "Blocked",
    modifier=lambda s, c, f:
        f["commands"]["emergency_stop"].update(
            {"active": True}
        )
)


run_test(
    "TEST 5: Other pump running",
    "Blocked",
    modifier=lambda s, c, f:
        f["statuses"]["relay_2"].update(
            {"state": "ON"}
        )
)


run_test(
    "TEST 6: Controller disconnected",
    "Blocked",
    state_changes={
        "device_online": False
    }
)


run_test(
    "TEST 7: Stale sensor",
    "Blocked",
    state_changes={
        "sensor_fresh": False
    }
)


run_test(
    "TEST 8: Waterlogging protection",
    "Blocked",
    state_changes={
        "soil_moisture": 90
    }
)


run_test(
    "TEST 9: Maximum runtime",
    "Blocked",
    schedule_changes={
        "planned_runtime_minutes": 200
    }
)


run_test(
    "TEST 10: Automatic operation disabled",
    "Blocked",
    config_changes={
        "automatic_irrigation": False
    }
)


run_test(
    "TEST 11: Outdated schedule version",
    "Blocked",
    schedule_changes={
        "schedule_version": "OLD_VERSION"
    }
)


run_test(
    "TEST 12: Harvest completed",
    "Blocked",
    config_changes={
        "harvest_date": "2026-11-26"
    }
)


run_test(
    "TEST 13: Fertigation calibration missing",
    "Blocked",
    schedule_changes={
        "pump_id": "relay_2",
        "calibration_required": True
    }
)


run_test(
    "TEST 14: Physical operation protection",
    "Blocked",
    config_changes={
        "physical_operation_enabled": True
    }
)


run_test(
    "TEST 15: Execution approval missing",
    "Blocked",
    schedule_changes={
        "execution_approved": False
    }
)


run_test(
    "TEST 16: Pending manual command",
    "Blocked",
    modifier=lambda s, c, f:
        f["commands"]["relay_2"].update(
            {"desired_state": True}
        )
)


assert is_fresh(
    NOW - timedelta(seconds=5),
    10,
    NOW
)

assert not is_fresh(
    NOW - timedelta(seconds=30),
    10,
    NOW
)

assert not is_fresh(
    NOW + timedelta(seconds=30),
    10,
    NOW
)

print("TEST 17: Timestamp freshness - PASSED")


print("\n" + "=" * 65)
print("ALL 17 BACKGROUND SCHEDULER TESTS PASSED")
print("MOTOR COMMANDS SENT: NONE")
print("=" * 65)
