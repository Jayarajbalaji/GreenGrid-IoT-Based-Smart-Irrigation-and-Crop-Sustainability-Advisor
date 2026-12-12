
from backend.services.motor_activity import (
    detect_motor_activities
)


def make_status(state, runtime=0):

    return {
        "state": state,
        "confirmed": True,
        "simulated": True,
        "runtime_seconds": runtime,
        "state_changed_at":
            "2026-11-26T05:30:00+00:00",
        "last_command_id": "TEST_COMMAND"
    }


print("=" * 65)
print("MOTOR ACTIVITY LOGGER TEST")
print("=" * 65)


# TEST 1: Irrigation starts

events = detect_motor_activities(
    {"relay_1": make_status("OFF")},
    {"relay_1": make_status("ON")}
)

assert len(events) == 1
assert events[0]["event_type"] == "IRRIGATION_ON"

print("TEST 1: Irrigation ON - PASSED")


# TEST 2: Irrigation stops

events = detect_motor_activities(
    {"relay_1": make_status("ON")},
    {"relay_1": make_status("OFF", 120)}
)

assert len(events) == 1

assert events[0]["event_type"] == "IRRIGATION_OFF"

assert events[0]["metadata"]["runtime_seconds"] == 120

print("TEST 2: Irrigation OFF and runtime - PASSED")


# TEST 3: Fertigation starts

events = detect_motor_activities(
    {"relay_2": make_status("OFF")},
    {"relay_2": make_status("ON")}
)

assert len(events) == 1

assert events[0]["event_type"] == "FERTIGATION_ON"

print("TEST 3: Fertigation ON - PASSED")


# TEST 4: Fertigation stops

events = detect_motor_activities(
    {"relay_2": make_status("ON")},
    {"relay_2": make_status("OFF", 60)}
)

assert len(events) == 1

assert events[0]["event_type"] == "FERTIGATION_OFF"

print("TEST 4: Fertigation OFF - PASSED")


# TEST 5: Duplicate polling protection

events = detect_motor_activities(
    {"relay_1": make_status("ON")},
    {"relay_1": make_status("ON")}
)

assert len(events) == 0

print("TEST 5: Duplicate protection - PASSED")


# TEST 6: Emergency stop

events = detect_motor_activities(
    {"relay_1": make_status("ON")},
    {"relay_1": make_status("OFF", 30)},
    emergency_active=True
)

assert len(events) == 1

assert events[0]["status"] == "Emergency Stopped"

print("TEST 6: Emergency stop activity - PASSED")


# TEST 7: Startup baseline protection

events = detect_motor_activities(
    {},
    {"relay_1": make_status("OFF")}
)

assert len(events) == 0

print("TEST 7: No fabricated startup events - PASSED")


print("=" * 65)
print("ALL 7 MOTOR ACTIVITY TESTS PASSED")
print("=" * 65)
