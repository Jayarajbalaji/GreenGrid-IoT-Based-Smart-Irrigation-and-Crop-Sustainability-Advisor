
from datetime import datetime, timezone
from queue import Queue, Empty

from .activity_logger import log_activity


MOTOR_NAMES = {
    "relay_1": "Irrigation Pump",
    "relay_2": "Fertigation Pump"
}

EVENT_PREFIX = {
    "relay_1": "IRRIGATION",
    "relay_2": "FERTIGATION"
}

activity_queue = Queue(maxsize=1000)


# ==========================================
# 1. PARSE EVENT TIMESTAMP
# ==========================================

def parse_timestamp(value):

    timestamp = datetime.fromisoformat(
        value.replace("Z", "+00:00")
    )

    if timestamp.tzinfo is None:

        raise ValueError(
            "Motor timestamp must include timezone"
        )

    return timestamp.astimezone(timezone.utc)


# ==========================================
# 2. DETECT CONFIRMED MOTOR STATE CHANGES
# ==========================================

def detect_motor_activities(
    previous_statuses,
    current_statuses,
    emergency_active=False
):

    events = []

    for relay_id, name in MOTOR_NAMES.items():

        previous = previous_statuses.get(relay_id) or {}

        current = current_statuses.get(relay_id) or {}

        if previous.get("confirmed") is not True:
            continue

        if current.get("confirmed") is not True:
            continue

        if current.get("simulated") is not True:
            continue

        old_state = previous.get("state")

        new_state = current.get("state")

        if old_state not in ("ON", "OFF"):
            continue

        if new_state not in ("ON", "OFF"):
            continue

        # No duplicate events during polling.
        if old_state == new_state:
            continue

        changed_at = current.get("state_changed_at")

        if not changed_at:
            continue

        occurred_at = parse_timestamp(changed_at)

        event_type = (
            f"{EVENT_PREFIX[relay_id]}_{new_state}"
        )

        source_id = (
            f"{relay_id}:{new_state}:{changed_at}"
        )

        runtime = (
            current.get("runtime_seconds", 0)
            if new_state == "OFF"
            else 0
        )

        description = (
            f"{name} switched {new_state}"
        )

        if new_state == "OFF":

            description += (
                f". Runtime: {runtime} seconds"
            )

        if emergency_active and new_state == "OFF":

            description += ". Emergency stop"

        command_id = current.get("last_command_id")
        command_source = current.get("command_source")
        is_automatic = (
            command_source == "scheduler"
            or str(command_id or "").startswith("AUTO_")
        )
        operation_source = "Automatic" if is_automatic else "Manual"
        activity_source = (
            "Automatic Scheduler"
            if is_automatic
            else "Virtual Motor Controller"
        )

        events.append({
            "event_type": event_type,
            "title": f"{name} {new_state}",
            "source_id": source_id,
            "description": description,
            "pump_id": relay_id,
            "status": (
                "Emergency Stopped"
                if emergency_active and new_state == "OFF"
                else "Completed"
            ),
            "source": activity_source,
            "occurred_at": occurred_at,
            "metadata": {
                "previous_state": old_state,
                "state": new_state,
                "command_id": command_id,
                "command_source": command_source or ("scheduler" if is_automatic else "manual"),
                "operation_source": operation_source,
                "runtime_seconds": runtime,
                "started_at": current.get("started_at"),
                "stopped_at": current.get("stopped_at"),
                "simulated": True,
                "emergency_active": emergency_active
            }
        })

    return events


# ==========================================
# 3. QUEUE MOTOR ACTIVITIES
# ==========================================

def queue_motor_activities(
    previous_statuses,
    current_statuses,
    emergency_active=False
):

    events = detect_motor_activities(
        previous_statuses,
        current_statuses,
        emergency_active
    )

    for event in events:

        try:

            activity_queue.put_nowait(event)

        except Exception as error:

            print(
                "[ACTIVITY QUEUE ERROR]",
                repr(error),
                flush=True
            )

    return len(events)


# ==========================================
# 4. BACKGROUND FIRESTORE LOGGER
# ==========================================

def motor_activity_worker(stop_event):

    print(
        "[ACTIVITY] Motor activity logger started",
        flush=True
    )

    while (
        not stop_event.is_set()
        or not activity_queue.empty()
    ):

        try:

            event = activity_queue.get(timeout=1)

        except Empty:

            continue

        try:

            saved = False

            for attempt in range(3):

                try:

                    result = log_activity(**event)

                    if result.get("success") is not True:

                        raise RuntimeError(
                            "Activity write unsuccessful"
                        )

                    print(
                        "[ACTIVITY]",
                        event["title"],
                        "|",
                        result.get("event_id"),
                        flush=True
                    )

                    saved = True

                    break

                except Exception as error:

                    print(
                        "[ACTIVITY RETRY]",
                        attempt + 1,
                        repr(error),
                        flush=True
                    )

                    stop_event.wait(2)

            if not saved:

                print(
                    "[ACTIVITY NOT SAVED]",
                    event["source_id"],
                    flush=True
                )

        finally:

            activity_queue.task_done()

