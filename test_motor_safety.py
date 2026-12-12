
from copy import deepcopy

from backend.services.motor_safety import (
    validate_motor_command
)


COMMANDS = {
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
}


STATUSES = {
    "relay_1": {
        "state": "OFF",
        "confirmed": True,
        "last_command_id": "OFF_1"
    },
    "relay_2": {
        "state": "OFF",
        "confirmed": True,
        "last_command_id": "OFF_2"
    }
}


def run_test(name, expected, **changes):

    settings = {
        "relay_id": "relay_1",
        "desired_state": True,
        "commands": deepcopy(COMMANDS),
        "statuses": deepcopy(STATUSES),
        "device_online": True,
        "status_fresh": True
    }

    settings.update(changes)

    result = validate_motor_command(**settings)

    assert result["allowed"] == expected, result

    print(f"[PASSED] {name}")
    print(f"         {result['reason']}")


print("=" * 55)
print("MOTOR SAFETY VALIDATION TEST")
print("=" * 55)


run_test(
    "Normal pump ON",
    True
)


emergency_commands = deepcopy(COMMANDS)
emergency_commands["emergency_stop"]["active"] = True

run_test(
    "Emergency stop blocks ON",
    False,
    commands=emergency_commands
)


run_test(
    "OFF allowed during emergency",
    True,
    desired_state=False,
    commands=emergency_commands
)


running_status = deepcopy(STATUSES)
running_status["relay_2"]["state"] = "ON"

run_test(
    "Pump interlocking",
    False,
    statuses=running_status
)


pending_commands = deepcopy(COMMANDS)
pending_commands["relay_2"]["desired_state"] = True

run_test(
    "Conflicting ON command",
    False,
    commands=pending_commands
)


unconfirmed_status = deepcopy(STATUSES)
unconfirmed_status["relay_2"]["confirmed"] = False

run_test(
    "Unconfirmed motor status",
    False,
    statuses=unconfirmed_status
)


run_test(
    "Device disconnected",
    False,
    device_online=False
)


run_test(
    "Stale motor status",
    False,
    status_fresh=False
)


run_test(
    "Automatic operation not approved",
    False,
    automatic=True
)


run_test(
    "Stale sensor data",
    False,
    automatic=True,
    operation_approved=True,
    sensor_fresh=False
)


auto_settings = {
    "automatic": True,
    "operation_approved": True,
    "sensor_fresh": True,
    "soil_moisture": 45,
    "max_moisture": 80,
    "runtime_minutes": 37.5,
    "max_runtime_minutes": 60
}


run_test(
    "Waterlogging prevention",
    False,
    **{
        **auto_settings,
        "soil_moisture": 90
    }
)


run_test(
    "Maximum runtime protection",
    False,
    **{
        **auto_settings,
        "runtime_minutes": 120
    }
)


run_test(
    "Valid automatic operation",
    True,
    **auto_settings
)


print("\nALL 13 MOTOR SAFETY TESTS PASSED")
