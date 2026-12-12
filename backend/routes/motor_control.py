from datetime import datetime, timezone
from uuid import uuid4

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

try:
    from backend.auth import verify_api_access
    from backend.firebase_config import rtdb
    from backend.services.background_scheduler import read_farm_state
    from backend.services.motor_safety import validate_motor_command
except ModuleNotFoundError as exc:
    if exc.name != "backend":
        raise
    from auth import verify_api_access
    from firebase_config import rtdb
    from services.background_scheduler import read_farm_state
    from services.motor_safety import validate_motor_command


MOTOR_COMMAND_PATH = "smart_banana/motor_control/commands"

router = APIRouter(
    prefix="/api/motor",
    tags=["Motor Control"]
)


class MotorCommandRequest(BaseModel):
    relay_id: str
    desired_state: bool


@router.get("/status")
def get_motor_status():
    try:
        data = rtdb.child("smart_banana/motor_control").get() or {}
        return {
            "status": data.get("status") or {},
            "commands": data.get("commands") or {},
            "controller_heartbeat": data.get("controller_heartbeat") or {},
            "simulated": True,
            "physical_operation_enabled": False
        }
    except Exception as exc:
        raise HTTPException(
            status_code=503,
            detail="Unable to read motor control state"
        ) from exc


@router.post("/command")
def send_protected_motor_command(
    request: MotorCommandRequest,
    _auth=Depends(verify_api_access)
):
    """Protected backend endpoint to validate and dispatch manual simulated motor commands."""
    farm_state = read_farm_state()
    safety = validate_motor_command(
        relay_id=request.relay_id,
        desired_state=request.desired_state,
        commands=farm_state["commands"],
        statuses=farm_state["statuses"],
        device_online=farm_state["device_online"],
        status_fresh=farm_state["status_fresh"],
        automatic=False
    )

    if not safety["allowed"]:
        raise HTTPException(
            status_code=409,
            detail=safety["reason"]
        )

    now = datetime.now(timezone.utc)
    command_id = f"API_{request.relay_id.upper()}_{int(now.timestamp())}_{uuid4().hex[:6]}"
    payload = {
        "desired_state": bool(request.desired_state),
        "command_id": command_id,
        "source": "manual_api",
        "simulated": True,
        "updated_at": now.isoformat()
    }

    rtdb.child(MOTOR_COMMAND_PATH).child(request.relay_id).set(payload)
    return {
        "success": True,
        "command_id": command_id,
        "relay_id": request.relay_id,
        "desired_state": bool(request.desired_state),
        "safety_reason": safety["reason"]
    }


@router.post("/emergency-stop")
def trigger_emergency_stop(_auth=Depends(verify_api_access)):
    now = datetime.now(timezone.utc)
    timestamp = now.isoformat()
    command_id = f"ESTOP_API_{int(now.timestamp())}_{uuid4().hex[:6]}"

    updates = {
        f"{MOTOR_COMMAND_PATH}/emergency_stop": {
            "active": True,
            "command_id": command_id,
            "timestamp": timestamp
        },
        f"{MOTOR_COMMAND_PATH}/relay_1": {
            "desired_state": False,
            "command_id": f"{command_id}_R1",
            "updated_at": timestamp
        },
        f"{MOTOR_COMMAND_PATH}/relay_2": {
            "desired_state": False,
            "command_id": f"{command_id}_R2",
            "updated_at": timestamp
        }
    }
    rtdb.update(updates)
    return {
        "success": True,
        "command_id": command_id,
        "emergency_active": True,
        "timestamp": timestamp
    }


@router.post("/emergency-reset")
def reset_emergency_lockout(_auth=Depends(verify_api_access)):
    farm_state = read_farm_state()
    statuses = farm_state.get("statuses") or {}
    for relay_id in ("relay_1", "relay_2"):
        status = statuses.get(relay_id) or {}
        if status.get("confirmed") is not True or status.get("state") != "OFF":
            raise HTTPException(
                status_code=409,
                detail=f"Cannot reset emergency stop until {relay_id} is confirmed OFF"
            )

    now = datetime.now(timezone.utc)
    timestamp = now.isoformat()
    command_id = f"RESET_API_{int(now.timestamp())}_{uuid4().hex[:6]}"

    updates = {
        f"{MOTOR_COMMAND_PATH}/emergency_stop": {
            "active": False,
            "command_id": command_id,
            "timestamp": timestamp
        },
        f"{MOTOR_COMMAND_PATH}/relay_1": {
            "desired_state": False,
            "command_id": f"{command_id}_R1",
            "updated_at": timestamp
        },
        f"{MOTOR_COMMAND_PATH}/relay_2": {
            "desired_state": False,
            "command_id": f"{command_id}_R2",
            "updated_at": timestamp
        }
    }
    rtdb.update(updates)
    return {
        "success": True,
        "command_id": command_id,
        "emergency_active": False,
        "timestamp": timestamp
    }
