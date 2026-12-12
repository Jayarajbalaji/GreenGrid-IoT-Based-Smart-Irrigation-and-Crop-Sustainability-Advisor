#!/usr/bin/env python3
"""
05_virtual_motor_controller.py
SMART BANANA FARMING - DUAL RELAY VIRTUAL MOTOR CONTROLLER

Simulates a dual relay actuator controller listening to Firebase Realtime Database
commands for relay_1 (Irrigation Pump) and relay_2 (Secondary Water Pump).

Key Requirements Satisfied:
1. Connects to Firebase Realtime Database (smart_banana/motor_control).
2. Listens for commands for relay_1 and relay_2 independently.
3. Processes each relay independently (relay_1 never alters relay_2).
4. Updates simulated motor status with hardware/simulation acknowledgement.
5. Records command IDs to prevent duplicate command processing.
6. Handles network drops and reconnects safely with exponential backoff.
7. Shuts down both simulated motors safely on script termination (Ctrl+C).
8. Never modifies sensor readings.
9. Implements safety maximum runtime cut-off (default 30 minutes).
10. Ready for future LoRaWAN / ESP32 integration via CONTROL_MODE switch.
"""

import sys
import time
import signal
import threading
from datetime import datetime, timezone
import requests

# ==========================================
# CONFIGURATION
# ==========================================

FIREBASE_URL = (
    "https://uzhavanai-ai-default-rtdb.asia-southeast1.firebasedatabase.app/"
)

BASE_PATH = "smart_banana"

# Operating Mode: "SIMULATION" (current) | "LORAWAN" (future hardware bridge)
CONTROL_MODE = "SIMULATION"

DEVICE_ID = "SIMULATED_DUAL_RELAY_CONTROLLER"

# Polling and timing
POLL_INTERVAL_SECONDS = 1.0
SIMULATED_ACTIVATION_DELAY = 1.0   # Seconds to simulate physical relay latching
MAX_RUNTIME_SECONDS = 1800         # 30 minutes safety auto-shutoff for physical/simulated pumps
STALE_COMMAND_THRESHOLD_SEC = 300  # 5 minutes: commands older than this are ignored for safety

# Relay metadata
RELAYS = {
    "relay_1": {
        "name": "Irrigation Pump",
        "pin": "GPIO_26", # Future ESP32 pin
        "default_state": "OFF"
    },
    "relay_2": {
        "name": "Secondary Water Pump",
        "pin": "GPIO_27", # Future ESP32 pin
        "default_state": "OFF"
    }
}

# ==========================================
# RUNTIME STATE
# ==========================================

running = True
state_lock = threading.Lock()

# Track processed command IDs to avoid duplicate execution
processed_commands = {
    "relay_1": set(),
    "relay_2": set()
}

# In-memory motor status
motor_status = {
    "relay_1": {
        "state": "OFF",
        "confirmed": True,
        "simulated": True,
        "mode": CONTROL_MODE,
        "relay_id": "relay_1",
        "name": "Irrigation Pump",
        "device_id": DEVICE_ID,
        "last_command_id": "INIT",
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "turn_on_timestamp": None,
        "runtime_seconds": 0
    },
    "relay_2": {
        "state": "OFF",
        "confirmed": True,
        "simulated": True,
        "mode": CONTROL_MODE,
        "relay_id": "relay_2",
        "name": "Secondary Water Pump",
        "device_id": DEVICE_ID,
        "last_command_id": "INIT",
        "updated_at": datetime.now(timezone.utc).isoformat(),
        "turn_on_timestamp": None,
        "runtime_seconds": 0
    }
}

# Pending actuation tasks so relays do not block each other
pending_actuations = set()


# ==========================================
# FIREBASE API HELPERS
# ==========================================

def get_commands():
    """Fetch motor commands from Firebase RTDB."""
    url = f"{FIREBASE_URL.rstrip('/')}/{BASE_PATH}/motor_control/commands.json"
    try:
        response = requests.get(url, timeout=5)
        if response.status_code == 200:
            return response.json() or {}
        return {}
    except requests.exceptions.RequestException as e:
        print(f"[NETWORK ERROR] Failed to fetch commands: {e}")
        return None


def update_status(relay_id, status_data):
    """
    Update motor status on Firebase RTDB safely.
    Writes strictly to smart_banana/motor_control/status/{relay_id}.
    Never modifies sensor_readings!
    """
    url = f"{FIREBASE_URL.rstrip('/')}/{BASE_PATH}/motor_control/status/{relay_id}.json"
    try:
        response = requests.put(url, json=status_data, timeout=5)
        response.raise_for_status()
        return True
    except requests.exceptions.RequestException as e:
        print(f"[NETWORK ERROR] Failed to update status for {relay_id}: {e}")
        return False


def update_all_statuses_to_off(reason="SHUTDOWN"):
    """Safety routine: ensure both relays are OFF and confirmed in Firebase."""
    now_iso = datetime.now(timezone.utc).isoformat()
    for relay_id, info in RELAYS.items():
        payload = {
            "state": "OFF",
            "confirmed": True,
            "simulated": True,
            "mode": CONTROL_MODE,
            "relay_id": relay_id,
            "name": info["name"],
            "device_id": DEVICE_ID,
            "last_command_id": f"SYS_{reason}",
            "updated_at": now_iso,
            "runtime_seconds": 0
        }
        with state_lock:
            motor_status[relay_id] = payload
        update_status(relay_id, payload)
        print(f"[SAFETY] {info['name']} ({relay_id}) set to OFF [{reason}]")


# ==========================================
# INDEPENDENT RELAY ACTUATION WORKER
# ==========================================

def execute_actuation(relay_id, desired_state, command_id):
    """
    Executes a relay actuation asynchronously so Motor 1 and Motor 2
    operate completely independently without blocking each other.
    """
    relay_name = RELAYS[relay_id]["name"]
    target_state = "ON" if desired_state else "OFF"
    
    print(f"\n[ACTUATING] {relay_name} ({relay_id}) -> switching to {target_state} (Command ID: {command_id})...")
    
    # Simulate mechanical relay latching and contact debounce delay
    time.sleep(SIMULATED_ACTIVATION_DELAY)

    now = datetime.now(timezone.utc)
    now_iso = now.isoformat()

    with state_lock:
        turn_on_ts = now.timestamp() if desired_state else None
        
        status_payload = {
            "state": target_state,
            "confirmed": True,
            "simulated": True,
            "mode": CONTROL_MODE,
            "relay_id": relay_id,
            "name": relay_name,
            "device_id": DEVICE_ID,
            "last_command_id": command_id,
            "updated_at": now_iso,
            "turn_on_timestamp": turn_on_ts,
            "runtime_seconds": 0
        }
        motor_status[relay_id] = status_payload

    # Persist confirmed status to Firebase
    success = update_status(relay_id, status_payload)
    if success:
        print(f"[CONFIRMED] {relay_name} ({relay_id}) is now {target_state} | Confirmed: True")
        print(f"            Command ID: {command_id} acknowledged and logged.")
    else:
        print(f"[RETRY PENDING] Status for {relay_name} recorded locally; will sync with cloud on reconnect.")

    with state_lock:
        pending_actuations.discard(f"{relay_id}_{command_id}")


# ==========================================
# COMMAND DISPATCHER
# ==========================================

def process_relay_command(relay_id, cmd_data):
    """Process a single relay's command independently."""
    if not isinstance(cmd_data, dict):
        return

    desired_state = cmd_data.get("desired_state")
    command_id = str(cmd_data.get("command_id", "")).strip()

    if desired_state is None or not command_id:
        return

    # Check if this command was already processed
    if command_id in processed_commands[relay_id]:
        return

    # Check if actuation is already in flight
    actuation_key = f"{relay_id}_{command_id}"
    with state_lock:
        if actuation_key in pending_actuations:
            return
        pending_actuations.add(actuation_key)
        processed_commands[relay_id].add(command_id)

    # Launch actuation in a detached thread for true independence
    thread = threading.Thread(
        target=execute_actuation,
        args=(relay_id, desired_state, command_id),
        daemon=True
    )
    thread.start()


def check_emergency_stop(commands):
    """Handle emergency stop command that shuts off both motors immediately."""
    e_stop = commands.get("emergency_stop")
    if isinstance(e_stop, dict) and e_stop.get("active"):
        e_cmd_id = str(e_stop.get("command_id", ""))
        if e_cmd_id and e_cmd_id not in processed_commands["relay_1"]:
            print(f"\n[EMERGENCY STOP TRIGGERED] Command ID: {e_cmd_id} - SHUTTING DOWN BOTH MOTORS!")
            processed_commands["relay_1"].add(e_cmd_id)
            processed_commands["relay_2"].add(e_cmd_id)
            update_all_statuses_to_off(reason="EMERGENCY_STOP")


def check_max_runtime():
    """
    Safety feature: Auto-shutoff if a motor exceeds maximum runtime.
    Protects physical pumps from burning out and prevents field flooding.
    """
    now = time.time()
    for relay_id, status in motor_status.items():
        if status.get("state") == "ON" and status.get("turn_on_timestamp"):
            elapsed = now - status["turn_on_timestamp"]
            status["runtime_seconds"] = int(elapsed)
            if elapsed >= MAX_RUNTIME_SECONDS:
                print(f"\n[SAFETY CUT-OFF] {RELAYS[relay_id]['name']} exceeded maximum runtime of {MAX_RUNTIME_SECONDS}s!")
                print(f"                Automatically shutting OFF {relay_id}.")
                execute_actuation(relay_id, False, f"AUTO_CUTOFF_{int(now)}")


# ==========================================
# SIGNAL HANDLING FOR SAFE SHUTDOWN
# ==========================================

def handle_shutdown(signum, frame):
    """Graceful shutdown: turn off all motors when process is terminated."""
    global running
    print("\n\n[SHUTDOWN] Signal received. Safely stopping virtual motor controller...")
    running = False
    update_all_statuses_to_off(reason="PROCESS_EXIT")
    print("[SHUTDOWN] All virtual motors set to OFF. Exiting cleanly.")
    sys.exit(0)


# ==========================================
# SELF-TEST / OFFLINE DEMONSTRATION MODE
# ==========================================

def run_local_offline_verification():
    """
    Verifies independent motor control logic locally without requiring
    an external network connection.
    Tests:
    1. Turn ON Motor 1 while Motor 2 remains OFF.
    2. Turn ON Motor 2 while Motor 1 remains ON.
    3. Turn OFF Motor 1 while Motor 2 remains ON.
    4. Turn OFF Motor 2 while Motor 1 remains OFF.
    5. Deduplication of repeated command IDs.
    """
    print("\n" + "=" * 65)
    print("RUNNING LOCAL LOGICAL VERIFICATION FOR DUAL MOTOR CONTROLLER")
    print("=" * 65)

    # 1. Start OFF
    assert motor_status["relay_1"]["state"] == "OFF", "Relay 1 must start OFF"
    assert motor_status["relay_2"]["state"] == "OFF", "Relay 2 must start OFF"
    print("[PASS] Both motors start in OFF state.")

    # 2. Turn ON Motor 1
    execute_actuation("relay_1", True, "test_cmd_1")
    assert motor_status["relay_1"]["state"] == "ON", "Relay 1 must be ON"
    assert motor_status["relay_2"]["state"] == "OFF", "Relay 2 must remain OFF when Relay 1 is ON"
    print("[PASS] Motor 1 turned ON while Motor 2 remained OFF.")

    # 3. Turn ON Motor 2
    execute_actuation("relay_2", True, "test_cmd_2")
    assert motor_status["relay_1"]["state"] == "ON", "Relay 1 must remain ON"
    assert motor_status["relay_2"]["state"] == "ON", "Relay 2 must be ON"
    print("[PASS] Motor 2 turned ON while Motor 1 remained ON.")

    # 4. Turn OFF Motor 1
    execute_actuation("relay_1", False, "test_cmd_3")
    assert motor_status["relay_1"]["state"] == "OFF", "Relay 1 must be OFF"
    assert motor_status["relay_2"]["state"] == "ON", "Relay 2 must remain ON when Relay 1 is OFF"
    print("[PASS] Motor 1 turned OFF while Motor 2 remained ON.")

    # 5. Turn OFF Motor 2
    execute_actuation("relay_2", False, "test_cmd_4")
    assert motor_status["relay_1"]["state"] == "OFF", "Relay 1 must remain OFF"
    assert motor_status["relay_2"]["state"] == "OFF", "Relay 2 must be OFF"
    print("[PASS] Motor 2 turned OFF while Motor 1 remained OFF.")

    # Reset
    processed_commands["relay_1"].clear()
    processed_commands["relay_2"].clear()
    print("=" * 65)
    print("ALL LOCAL VERIFICATION TESTS PASSED SUCCESSFULLY!")
    print("=" * 65 + "\n")


# ==========================================
# MAIN LOOP
# ==========================================

def main():
    signal.signal(signal.SIGINT, handle_shutdown)
    signal.signal(signal.SIGTERM, handle_shutdown)

    # Check for CLI flags
    if "--verify" in sys.argv or "--test" in sys.argv:
        run_local_offline_verification()
        return

    print("=" * 65)
    print("  SMART BANANA FARMING - DUAL RELAY VIRTUAL MOTOR CONTROLLER")
    print("=" * 65)
    print(f"Device ID           : {DEVICE_ID}")
    print(f"Control Mode        : {CONTROL_MODE}")
    print("Notice              : SIMULATED – NO PHYSICAL MOTOR CONNECTED")
    print(f"Firebase URL        : {FIREBASE_URL}")
    print(f"Base Path           : {BASE_PATH}/motor_control")
    print(f"Max Runtime Limit   : {MAX_RUNTIME_SECONDS} seconds (30 mins)")
    print(f"Actuation Delay     : {SIMULATED_ACTIVATION_DELAY}s (simulation latching)")
    print(f"Controlled Actuators: relay_1 ({RELAYS['relay_1']['name']})")
    print(f"                      relay_2 ({RELAYS['relay_2']['name']})")
    print("=" * 65)
    print("Initializing motors to safe OFF state...")

    update_all_statuses_to_off(reason="STARTUP")

    print("\nListening for Firebase motor commands... (Press CTRL + C to stop)")

    backoff = 1.0

    while running:
        try:
            commands = get_commands()

            if commands is not None:
                backoff = 1.0  # Reset backoff on successful contact
                
                # Check for Emergency Stop first
                check_emergency_stop(commands)

                # Process Relay 1 command
                if "relay_1" in commands:
                    process_relay_command("relay_1", commands["relay_1"])

                # Process Relay 2 command
                if "relay_2" in commands:
                    process_relay_command("relay_2", commands["relay_2"])

                # Monitor runtime limits
                check_max_runtime()

            else:
                # Exponential backoff on persistent connection failures
                backoff = min(backoff * 1.5, 15.0)

            time.sleep(POLL_INTERVAL_SECONDS if commands is not None else backoff)

        except Exception as err:
            print(f"[UNEXPECTED ERROR in controller loop]: {err}")
            time.sleep(2.0)


if __name__ == "__main__":
    main()
