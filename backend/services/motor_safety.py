
from math import isfinite


RELAYS = ("relay_1", "relay_2")


def decision(allowed, reason):
    return {
        "allowed": allowed,
        "reason": reason
    }


def confirmed_off(status):
    return (
        isinstance(status, dict)
        and status.get("confirmed") is True
        and status.get("state") == "OFF"
    )


def validate_motor_command(
    relay_id,
    desired_state,
    commands,
    statuses,
    device_online=False,
    status_fresh=False,
    automatic=False,
    sensor_fresh=False,
    soil_moisture=None,
    max_moisture=None,
    runtime_minutes=None,
    max_runtime_minutes=None,
    operation_approved=False
):

    if relay_id not in RELAYS:
        return decision(False, "Invalid relay ID")

    if type(desired_state) is not bool:
        return decision(False, "Invalid desired state")

    # OFF requests must never be blocked
    if desired_state is False:
        return decision(True, "Stop request allowed")

    if not isinstance(commands, dict):
        return decision(False, "Commands unavailable")

    if not isinstance(statuses, dict):
        return decision(False, "Motor status unavailable")

    emergency = commands.get("emergency_stop")

    # Fail closed if emergency status is unknown
    if (
        not isinstance(emergency, dict)
        or emergency.get("active") is not False
    ):
        return decision(
            False,
            "Emergency stop active or unknown"
        )

    if not device_online:
        return decision(False, "Device disconnected")

    if not status_fresh:
        return decision(False, "Motor status is stale")

    other_relay = (
        "relay_2"
        if relay_id == "relay_1"
        else "relay_1"
    )

    # Verify other pump is actually OFF
    if not confirmed_off(statuses.get(other_relay)):
        return decision(
            False,
            "Other pump is not confirmed OFF"
        )

    # Check for pending conflicting ON command
    other_command = commands.get(other_relay)

    if (
        not isinstance(other_command, dict)
        or other_command.get("desired_state") is not False
    ):
        return decision(
            False,
            "Conflicting or unknown pump command"
        )

    other_status = statuses.get(other_relay, {})

    command_id = other_command.get("command_id")

    if (
        not command_id
        or other_status.get("last_command_id") != command_id
    ):
        return decision(
            False,
            "Other pump OFF confirmation pending"
        )

    # Additional automatic operation checks
    if automatic:

        if not operation_approved:
            return decision(
                False,
                "Automatic operation not approved"
            )

        if not sensor_fresh:
            return decision(
                False,
                "Sensor readings are stale"
            )

        values = (
            soil_moisture,
            max_moisture,
            runtime_minutes,
            max_runtime_minutes
        )

        if any(
            type(value) not in (int, float)
            or not isfinite(value)
            for value in values
        ):
            return decision(
                False,
                "Missing or invalid safety configuration"
            )

        if not 0 <= soil_moisture <= 100:
            return decision(
                False,
                "Invalid soil moisture"
            )

        if not 0 < max_moisture <= 100:
            return decision(
                False,
                "Invalid moisture threshold"
            )

        if soil_moisture >= max_moisture:
            return decision(
                False,
                "Waterlogging prevention"
            )

        if not 0 < runtime_minutes <= max_runtime_minutes:
            return decision(
                False,
                "Unsafe pump runtime"
            )

    return decision(
        True,
        "Motor safety validation passed"
    )
