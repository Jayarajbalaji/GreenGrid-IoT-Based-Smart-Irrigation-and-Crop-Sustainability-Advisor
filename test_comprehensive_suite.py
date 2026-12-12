"""
Comprehensive isolated unit & integration test suite for UzhavanAI Smart Banana Farming.
Uses in-memory Firestore and Firebase RTDB fakes so live Firebase data is never modified.
"""

import os
import threading
import unittest
from copy import deepcopy
from datetime import datetime, timedelta, timezone
from unittest.mock import patch
from zoneinfo import ZoneInfo

from fastapi import HTTPException
from google.api_core.exceptions import AlreadyExists

from backend.services.crop_lifecycle import (
    calculate_crop_lifecycle,
    calculate_harvest_date,
)
from backend.services.irrigation import calculate_irrigation
from backend.services.fertigation import calculate_fertigation
from backend.services.motor_safety import validate_motor_command
from backend.services.motor_activity import detect_motor_activities
from backend.services.daily_statistics import (
    calculate_ai_summary,
    calculate_motor_statistics,
    calculate_overlap_seconds,
    calculate_sensor_statistics,
    get_daily_statistics,
    get_day_range,
)
from backend.services import (
    activity_logger,
    background_scheduler,
    crop_config,
    daily_statistics,
    farm_scheduler,
    schedule_lifecycle,
    scheduler_status,
)
from backend.routes import farm_calendar as farm_calendar_route
from backend.routes import motor_control as motor_control_route
from backend import main as backend_main
from backend.main import app
import virtual_sensor

IST = ZoneInfo("Asia/Kolkata")


# ============================================================
# IN-MEMORY ISOLATED FIRESTORE & RTDB FAKES
# ============================================================

class FakeSnapshot:
    def __init__(self, doc_id, data):
        self.id = doc_id
        self._data = deepcopy(data) if data is not None else None
        self.reference = None

    @property
    def exists(self):
        return self._data is not None

    def to_dict(self):
        return deepcopy(self._data) if self._data is not None else None


class FakeDocumentRef:
    def __init__(self, db, col_name, doc_id):
        self._db = db
        self._col_name = col_name
        self.id = doc_id

    def get(self, transaction=None, retry=None, timeout=None, field_paths=None):
        with self._db._lock:
            col = self._db._collections.setdefault(self._col_name, {})
            snap = FakeSnapshot(self.id, col.get(self.id))
            snap.reference = self
            return snap

    def create(self, data, retry=None, timeout=None):
        with self._db._lock:
            col = self._db._collections.setdefault(self._col_name, {})
            if self.id in col:
                raise AlreadyExists(f"{self._col_name}/{self.id} already exists")
            col[self.id] = self._db._materialize(data)

    def set(self, data, merge=False, retry=None, timeout=None):
        with self._db._lock:
            col = self._db._collections.setdefault(self._col_name, {})
            mat = self._db._materialize(data)
            if merge and self.id in col:
                col[self.id] = {**col[self.id], **mat}
            else:
                col[self.id] = mat

    def update(self, data, retry=None, timeout=None):
        with self._db._lock:
            col = self._db._collections.setdefault(self._col_name, {})
            if self.id not in col:
                raise KeyError(f"Missing doc {self._col_name}/{self.id}")
            col[self.id] = {**col[self.id], **self._db._materialize(data)}

    def delete(self):
        with self._db._lock:
            col = self._db._collections.setdefault(self._col_name, {})
            col.pop(self.id, None)


class FakeQuery:
    def __init__(self, db, col_name, filters=None):
        self._db = db
        self._col_name = col_name
        self._filters = list(filters or [])

    def where(self, filter=None):
        return FakeQuery(self._db, self._col_name, self._filters + [filter])

    def stream(self, retry=None, timeout=None):
        with self._db._lock:
            col = self._db._collections.setdefault(self._col_name, {})
            results = []
            for doc_id, data in list(col.items()):
                if self._matches(data):
                    snap = FakeSnapshot(doc_id, data)
                    snap.reference = FakeDocumentRef(self._db, self._col_name, doc_id)
                    results.append(snap)
            return results

    def _matches(self, data):
        for f in self._filters:
            if f is None:
                continue
            val = data.get(f.field_path)
            op = f.op_string
            target = f.value
            if op == "==":
                if val != target:
                    return False
            elif op == ">=":
                if val is None or val < target:
                    return False
            elif op == "<=":
                if val is None or val > target:
                    return False
            elif op == "<":
                if val is None or val >= target:
                    return False
            elif op == ">":
                if val is None or val <= target:
                    return False
        return True


class FakeCollectionRef:
    def __init__(self, db, name):
        self._db = db
        self._name = name

    def document(self, doc_id=None):
        if doc_id is None:
            self._db._auto_seq += 1
            doc_id = f"auto_{self._db._auto_seq}"
        return FakeDocumentRef(self._db, self._name, doc_id)

    def add(self, data):
        ref = self.document()
        ref.set(data)
        return (None, ref)

    def where(self, filter=None):
        return FakeQuery(self._db, self._name, [filter])

    def stream(self, retry=None, timeout=None):
        return FakeQuery(self._db, self._name).stream()


class FakeTransaction:
    def __init__(self, db):
        self._db = db
        self._ops = []

    def set(self, ref, data, merge=False):
        self._ops.append(("set", ref, deepcopy(data), merge))

    def update(self, ref, data):
        self._ops.append(("update", ref, deepcopy(data), False))

    def delete(self, ref):
        self._ops.append(("delete", ref, None, False))

    def commit(self):
        for kind, ref, data, merge in self._ops:
            if kind == "set":
                ref.set(data, merge=merge)
            elif kind == "update":
                ref.update(data)
            elif kind == "delete":
                ref.delete()


class FakeFirestoreDB:
    def __init__(self):
        self._collections = {}
        self._lock = threading.RLock()
        self._auto_seq = 0

    def _materialize(self, value):
        from firebase_admin import firestore as fb_fs

        if isinstance(value, dict):
            out = {}
            for k, v in value.items():
                if v is fb_fs.SERVER_TIMESTAMP:
                    out[k] = datetime.now(timezone.utc)
                else:
                    out[k] = self._materialize(v)
            return out
        if isinstance(value, list):
            return [self._materialize(v) for v in value]
        return deepcopy(value)

    def collection(self, name):
        return FakeCollectionRef(self, name)

    def transaction(self, max_attempts=3):
        return FakeTransaction(self)

    def get_all(self, references, field_paths=None, retry=None, timeout=None):
        return [ref.get() for ref in references]


def _run_fake_transaction(to_wrap):
    def _wrapper(tx, *args, **kwargs):
        with tx._db._lock:
            result = to_wrap(tx, *args, **kwargs)
            tx.commit()
            return result
    return _wrapper


class FakeRTDBQuery:
    def __init__(self, root_data, path_parts):
        self._root = root_data
        self._parts = path_parts
        self._start = None
        self._end = None

    def order_by_child(self, _field):
        return self

    def start_at(self, val):
        self._start = val
        return self

    def end_at(self, val):
        self._end = val
        return self

    def get(self):
        node = self._root
        for part in self._parts:
            if not isinstance(node, dict):
                return None
            node = node.get(part)
        if not isinstance(node, dict):
            return deepcopy(node)
        filtered = {}
        for k, v in node.items():
            if isinstance(v, dict) and "timestamp" in v:
                ts = v["timestamp"]
                if self._start and ts < self._start:
                    continue
                if self._end and ts > self._end:
                    continue
            filtered[k] = deepcopy(v)
        return filtered


class FakeRTDBRef:
    def __init__(self, root_data=None, path_parts=None, lock=None):
        self._root = root_data if root_data is not None else {}
        self._parts = list(path_parts or [])
        self._lock = lock or threading.RLock()

    def child(self, path):
        extra = [p for p in path.split("/") if p]
        return FakeRTDBRef(self._root, self._parts + extra, self._lock)

    def get(self):
        with self._lock:
            node = self._root
            for part in self._parts:
                if not isinstance(node, dict):
                    return None
                node = node.get(part)
            return deepcopy(node)

    def set(self, value):
        with self._lock:
            if not self._parts:
                self._root.clear()
                if isinstance(value, dict):
                    self._root.update(deepcopy(value))
                return
            node = self._root
            for part in self._parts[:-1]:
                if part not in node or not isinstance(node[part], dict):
                    node[part] = {}
                node = node[part]
            node[self._parts[-1]] = deepcopy(value)

    def update(self, updates):
        with self._lock:
            for path, value in updates.items():
                self.child(path).set(value)

    def push(self, value):
        with self._lock:
            self._auto_id = getattr(self, "_auto_id", 0) + 1
            key = f"-push_{self._auto_id}"
            self.child(key).set(value)
            return self.child(key)

    def transaction(self, fn):
        with self._lock:
            cur = self.get()
            res = fn(cur)
            self.set(res)
            return deepcopy(res)

    def order_by_child(self, field):
        return FakeRTDBQuery(self._root, self._parts).order_by_child(field)


# ============================================================
# TEST CASES
# ============================================================

class TestAgronomyCalculations(unittest.TestCase):
    def test_verification_fixture_june_4_2026(self):
        """Section 15 verification fixture: Planting 2026-06-04 -> Harvest 2027-05-30."""
        harvest = calculate_harvest_date("2026-06-04")
        self.assertEqual(harvest.isoformat(), "2027-05-30")

        lifecycle = calculate_crop_lifecycle("2026-06-04", "2026-12-06")
        self.assertEqual(lifecycle["harvest_date"], "2027-05-30")
        self.assertEqual(lifecycle["current_month"], 7)
        self.assertEqual(lifecycle["growth_stage"], "Peak Vegetative")

        irrigation = calculate_irrigation(
            planting_date="2026-06-04",
            selected_date="2026-12-06",
            plant_count=1200,
            drippers_per_plant=2,
            flow_per_dripper=4.0,
        )
        self.assertTrue(irrigation["scheduled"])
        self.assertEqual(irrigation["crop_month"], 7)
        self.assertEqual(irrigation["water_per_plant"], 17.5)
        self.assertEqual(irrigation["total_water_litres"], 21000.0)
        self.assertEqual(irrigation["runtime_minutes"], 131.25)

        start_ist = datetime.fromisoformat("2026-12-06T06:00:00+05:30")
        end_ist = start_ist + timedelta(minutes=irrigation["runtime_minutes"])
        self.assertEqual(end_ist.strftime("%H:%M:%S"), "08:11:15")

    def test_irrigation_all_stages_and_validation(self):
        # Month 1-2: midpoint 5 L -> 37.5 min
        m1 = calculate_irrigation("2026-06-04", "2026-06-10")
        self.assertEqual(m1["runtime_minutes"], 37.5)
        # Month 3-4: midpoint 10 L -> 75 min
        m3 = calculate_irrigation("2026-06-04", "2026-08-15")
        self.assertEqual(m3["runtime_minutes"], 75.0)
        # Month 9-12: midpoint 13.5 L -> 101.25 min
        m9 = calculate_irrigation("2026-06-04", "2027-03-01")
        self.assertEqual(m9["runtime_minutes"], 101.25)
        # After harvest
        after = calculate_irrigation("2026-06-04", "2027-05-30")
        self.assertFalse(after["scheduled"])

    def test_fertigation_weekly_and_calibration(self):
        # Day 7 (week 1): NPK 19:19:19 2.5g + MAP 12:61:0 2.5g = 6kg total
        uncal = calculate_fertigation("2026-06-04", "2026-06-11", plant_count=1200)
        self.assertTrue(uncal["scheduled"])
        self.assertTrue(uncal["calibration_required"])
        self.assertIsNone(uncal["runtime_minutes"])
        self.assertEqual(uncal["total_fertilizer_kg"], 6.0)
        self.assertEqual(uncal["next_fertigation_date"], "2026-06-18")

        # Non-7th day -> not scheduled
        non_day = calculate_fertigation("2026-06-04", "2026-06-12", plant_count=1200)
        self.assertFalse(non_day["scheduled"])
        self.assertEqual(non_day["next_fertigation_date"], "2026-06-18")

        # Calibrated: 6000g / 20 g/L = 300 L; at 120 L/hr = 150 min
        cal = calculate_fertigation(
            "2026-06-04",
            "2026-06-11",
            plant_count=1200,
            solution_flow_lph=120,
            concentration_gpl=20,
        )
        self.assertFalse(cal["calibration_required"])
        self.assertEqual(cal["solution_litres"], 300.0)
        self.assertEqual(cal["runtime_minutes"], 150.0)

        # Week 39+ -> plain water / completed
        late = calculate_fertigation("2026-06-04", "2027-03-11", plant_count=1200)
        self.assertFalse(late["scheduled"])
        self.assertEqual(late["fertilizers"], [])


class TestMotorSafetyAndController(unittest.TestCase):
    def test_controller_interlocking_estop_stale_and_watchdog(self):
        now = datetime(2026, 12, 1, 6, 0, tzinfo=timezone.utc)
        base_state = {
            "commands": {
                "emergency_stop": {"active": False, "command_id": "RST1"},
                "relay_1": {"command_id": "INIT_1", "desired_state": False},
                "relay_2": {"command_id": "INIT_2", "desired_state": False},
            },
            "status": {
                "relay_1": {
                    "state": "OFF",
                    "confirmed": True,
                    "simulated": True,
                    "last_command_id": "INIT_1",
                },
                "relay_2": {
                    "state": "OFF",
                    "confirmed": True,
                    "simulated": True,
                    "last_command_id": "INIT_2",
                },
            },
        }

        # 1. Stale ON command rejected (no replay after restart)
        stale_state = deepcopy(base_state)
        stale_state["commands"]["relay_1"] = {
            "desired_state": True,
            "command_id": "STALE_CMD",
            "updated_at": (now - timedelta(minutes=10)).isoformat(),
        }
        res = virtual_sensor.apply_motor_commands_state(stale_state, now=now)
        self.assertEqual(res["status"]["relay_1"]["state"], "OFF")
        self.assertTrue(res["status"]["relay_1"]["rejected"])
        self.assertFalse(res["commands"]["relay_1"]["desired_state"])

        # 2. Valid scheduler ON command accepted in SIMULATION mode
        sched_state = deepcopy(base_state)
        sched_state["commands"]["relay_1"] = {
            "desired_state": True,
            "command_id": "AUTO_R1_1",
            "source": "scheduler",
            "mode": "SIMULATION",
            "simulated": True,
            "max_runtime_seconds": 120,
            "expires_at": (now + timedelta(seconds=60)).isoformat(),
            "updated_at": now.isoformat(),
        }
        res = virtual_sensor.apply_motor_commands_state(sched_state, now=now)
        self.assertEqual(res["status"]["relay_1"]["state"], "ON")
        self.assertFalse(res["status"]["relay_1"]["rejected"])
        self.assertEqual(res["status"]["relay_1"]["command_source"], "scheduler")

        # 3. Interlocking: relay_2 ON rejected while relay_1 is ON
        res["commands"]["relay_2"] = {
            "desired_state": True,
            "command_id": "MANUAL_R2_1",
            "updated_at": now.isoformat(),
        }
        res2 = virtual_sensor.apply_motor_commands_state(res, now=now + timedelta(seconds=10))
        self.assertEqual(res2["status"]["relay_1"]["state"], "ON")
        self.assertEqual(res2["status"]["relay_2"]["state"], "OFF")
        self.assertTrue(res2["status"]["relay_2"]["rejected"])

        # 4. Runtime watchdog cut-off after max_runtime_seconds (120s)
        res3 = virtual_sensor.apply_motor_commands_state(res2, now=now + timedelta(seconds=125))
        self.assertEqual(res3["status"]["relay_1"]["state"], "OFF")
        self.assertTrue(res3["status"]["relay_1"]["rejected"])
        self.assertIn("watchdog", res3["status"]["relay_1"]["rejection_reason"].lower())
        self.assertFalse(res3["commands"]["relay_1"]["desired_state"])

        # 5. Emergency stop forces both OFF and reset leaves both OFF
        res3["commands"]["emergency_stop"] = {"active": True, "command_id": "ESTOP_1"}
        res3["commands"]["relay_2"] = {
            "desired_state": True,
            "command_id": "CMD_R2_DURING_ESTOP",
            "updated_at": (now + timedelta(seconds=130)).isoformat(),
        }
        res4 = virtual_sensor.apply_motor_commands_state(res3, now=now + timedelta(seconds=130))
        self.assertEqual(res4["status"]["relay_1"]["state"], "OFF")
        self.assertEqual(res4["status"]["relay_2"]["state"], "OFF")
        self.assertFalse(res4["commands"]["relay_2"]["desired_state"])

        res4["commands"]["emergency_stop"] = {"active": False, "command_id": "RESET_1"}
        res5 = virtual_sensor.apply_motor_commands_state(res4, now=now + timedelta(seconds=135))
        self.assertEqual(res5["status"]["relay_1"]["state"], "OFF")
        self.assertEqual(res5["status"]["relay_2"]["state"], "OFF")

    def test_motor_activity_detection_source(self):
        prev = {
            "relay_1": {
                "state": "OFF",
                "confirmed": True,
                "simulated": True,
                "state_changed_at": "2026-12-01T00:29:00+00:00",
            }
        }
        curr = {
            "relay_1": {
                "state": "ON",
                "confirmed": True,
                "simulated": True,
                "last_command_id": "AUTO_RELAY_1_123",
                "command_source": "scheduler",
                "state_changed_at": "2026-12-01T00:30:00+00:00",
            }
        }
        events = detect_motor_activities(prev, curr)
        self.assertEqual(len(events), 1)
        self.assertEqual(events[0]["event_type"], "IRRIGATION_ON")
        self.assertEqual(events[0]["metadata"]["operation_source"], "Automatic")


class TestConcurrencySimulationAndAPI(unittest.TestCase):
    def setUp(self):
        self.fake_fs = FakeFirestoreDB()
        self.fake_rtdb = FakeRTDBRef()
        self.patches = [
            patch("firebase_admin.firestore.transactional", _run_fake_transaction),
            patch.object(activity_logger, "firestore_db", self.fake_fs),
            patch.object(crop_config, "firestore_db", self.fake_fs),
            patch.object(farm_scheduler, "firestore_db", self.fake_fs),
            patch.object(schedule_lifecycle, "firestore_db", self.fake_fs),
            patch.object(scheduler_status, "firestore_db", self.fake_fs),
            patch.object(scheduler_status, "rtdb", self.fake_rtdb),
            patch.object(daily_statistics, "firestore_db", self.fake_fs),
            patch.object(daily_statistics, "rtdb", self.fake_rtdb),
            patch.object(background_scheduler, "firestore_db", self.fake_fs),
            patch.object(background_scheduler, "rtdb", self.fake_rtdb),
            patch.object(farm_calendar_route, "firestore_db", self.fake_fs),
            patch.object(motor_control_route, "rtdb", self.fake_rtdb),
            patch.object(motor_control_route, "read_farm_state", background_scheduler.read_farm_state),
            patch.object(backend_main, "rtdb", self.fake_rtdb),
            patch.object(backend_main, "firestore_db", self.fake_fs),
        ]
        for p in self.patches:
            p.start()

    def tearDown(self):
        for p in reversed(self.patches):
            p.stop()

    def test_concurrent_planting_date_and_stale_writer_protection(self):
        # 1. Set initial planting date
        cfg1 = crop_config.update_planting_date("2026-11-01", confirmed=True)
        res1 = farm_scheduler.synchronize_schedules(days=10)
        self.assertTrue(res1["success"])
        self.assertGreater(res1["created"], 0)
        v1 = cfg1["schedule_version"]

        # 2. Change planting date -> old upcoming schedules cancelled, new ones created
        cfg2 = crop_config.update_planting_date("2026-11-15", confirmed=True)
        v2 = cfg2["schedule_version"]
        self.assertNotEqual(v1, v2)
        res2 = farm_scheduler.synchronize_schedules(days=10)
        self.assertTrue(res2["success"])
        self.assertGreater(res2["cancelled"], 0)

        # Verify no Scheduled docs from v1 remain in the future
        all_docs = [d.to_dict() for d in self.fake_fs.collection("farm_schedules").stream()]
        future_v1_scheduled = [
            d for d in all_docs
            if d.get("schedule_version") == v1 and d.get("status") == "Scheduled"
        ]
        self.assertEqual(future_v1_scheduled, [])

        # 3. Stale writer protection: generate schedules for v2, bump to v3 mid-flight -> save aborts
        stale_schedules = farm_scheduler.generate_upcoming_schedules(days=5, config=cfg2)
        crop_config.update_planting_date("2026-11-20", confirmed=True)
        stale_save = farm_scheduler.save_schedules(
            stale_schedules,
            expected_version=v2,
            expected_revision=cfg2["config_revision"],
        )
        self.assertTrue(stale_save["aborted_stale"])

        # 4. Distributed lock contention check
        self.assertTrue(farm_scheduler.acquire_sync_lock("proc_A", lease_seconds=30, wait_timeout=0))
        self.assertFalse(farm_scheduler.acquire_sync_lock("proc_B", lease_seconds=30, wait_timeout=0))
        self.assertFalse(farm_scheduler.release_sync_lock("proc_B"))
        self.assertTrue(farm_scheduler.release_sync_lock("proc_A"))
        self.assertTrue(farm_scheduler.acquire_sync_lock("proc_B", lease_seconds=30, wait_timeout=0))
        farm_scheduler.release_sync_lock("proc_B")

    def test_automatic_irrigation_and_fertigation_simulation_and_recovery(self):
        now = datetime.now(timezone.utc)
        today_str = now.astimezone(IST).date().isoformat()
        planting_str = (now.astimezone(IST).date() - timedelta(days=14)).isoformat()

        cfg = crop_config.update_planting_date(planting_str, confirmed=True)
        cfg = crop_config.update_calibration(120.0, 20.0)
        cfg = crop_config.update_simulation_automation(
            simulation_execution_enabled=True,
            automatic_irrigation=True,
            automatic_fertigation=True,
        )

        # Seed healthy fresh RTDB farm state
        self.fake_rtdb.child("smart_banana/sensor_readings/latest").set({
            "Moisture_Percentage": 55.0,
            "Temperature_C": 28.0,
            "EC_Value": 1.0,
            "pH_Level": 6.5,
            "Nitrogen_mg_kg": 150.0,
            "Phosphorus_mg_kg": 35.0,
            "Potassium_mg_kg": 250.0,
            "timestamp": now.isoformat(),
        })
        self.fake_rtdb.child("smart_banana/motor_control").set({
            "controller_heartbeat": {
                "device_id": "SIMULATED_DUAL_RELAY_CONTROLLER",
                "timestamp": now.isoformat(),
                "mode": "SIMULATION",
                "simulated": True,
                "state": "Running",
            },
            "commands": {
                "emergency_stop": {"active": False, "command_id": "RST"},
                "relay_1": {"desired_state": False, "command_id": "OFF_1"},
                "relay_2": {"desired_state": False, "command_id": "OFF_2"},
            },
            "status": {
                "relay_1": {
                    "state": "OFF",
                    "confirmed": True,
                    "simulated": True,
                    "mode": "SIMULATION",
                    "last_command_id": "OFF_1",
                    "updated_at": now.isoformat(),
                },
                "relay_2": {
                    "state": "OFF",
                    "confirmed": True,
                    "simulated": True,
                    "mode": "SIMULATION",
                    "last_command_id": "OFF_2",
                    "updated_at": now.isoformat(),
                },
            },
        })

        # Create approved Irrigation and Fertigation schedules due RIGHT NOW
        irr_id = farm_scheduler.create_schedule_id(cfg["schedule_version"], today_str, "relay_1")
        fert_id = farm_scheduler.create_schedule_id(cfg["schedule_version"], today_str, "relay_2")

        self.fake_fs.collection("farm_schedules").document(irr_id).set({
            "schedule_id": irr_id,
            "schedule_version": cfg["schedule_version"],
            "date": today_str,
            "pump_id": "relay_1",
            "operation": "Irrigation",
            "scheduled_start": now - timedelta(seconds=5),
            "scheduled_end": now + timedelta(minutes=1),
            "planned_runtime_minutes": 1.0,
            "actual_start": None,
            "actual_end": None,
            "actual_runtime_seconds": None,
            "status": "Scheduled",
            "execution_approved": True,
            "calibration_required": False,
        })
        self.fake_fs.collection("farm_schedules").document(fert_id).set({
            "schedule_id": fert_id,
            "schedule_version": cfg["schedule_version"],
            "date": today_str,
            "pump_id": "relay_2",
            "operation": "Fertigation",
            "scheduled_start": now - timedelta(seconds=5),
            "scheduled_end": now + timedelta(minutes=1),
            "planned_runtime_minutes": 1.0,
            "actual_start": None,
            "actual_end": None,
            "actual_runtime_seconds": None,
            "status": "Scheduled",
            "execution_approved": True,
            "calibration_required": False,
            "plan": {
                "fertilizers": [{"name": "NPK 19:19:19", "dose_per_plant_g": 2.5, "total_kg": 3.0}],
                "total_fertilizer_kg": 3.0,
                "solution_litres": 150.0,
            },
        })

        # Background controller thread simulates controller ACKs in real time
        stop_ctrl = threading.Event()
        sim_clock = [now]

        def sim_ctrl():
            while not stop_ctrl.is_set():
                self.fake_rtdb.child("smart_banana/motor_control").transaction(
                    lambda d: virtual_sensor.apply_motor_commands_state(d, now=sim_clock[0])
                )
                stop_ctrl.wait(0.02)

        t = threading.Thread(target=sim_ctrl, daemon=True)
        t.start()
        try:
            sched = background_scheduler.BackgroundFarmScheduler(ack_timeout=3)
            sched.last_refresh = now
            sched.last_date = today_str

            # Step 1: Irrigation starts, while Fertigation is deferred due to overlap!
            run1 = sched.run_once(now=now)
            self.assertEqual(run1["mode"], "AUTOMATIC_SIMULATION")
            irr_doc = self.fake_fs.collection("farm_schedules").document(irr_id).get().to_dict()
            self.assertEqual(irr_doc["status"], "Running")
            self.assertIsNotNone(irr_doc["actual_start"])

            # Duplicate claim must fail
            self.assertFalse(
                background_scheduler.claim_schedule_atomically(
                    irr_id, cfg["schedule_version"], "DUP_CMD", "other_sched", now=now
                )
            )

            # Step 2: Advance time past 1.0 min -> Irrigation completes, Fertigation starts cleanly!
            t_done = now + timedelta(seconds=65)
            sim_clock[0] = t_done
            s_lat = self.fake_rtdb.child("smart_banana/sensor_readings/latest").get()
            s_lat["timestamp"] = t_done.isoformat()
            self.fake_rtdb.child("smart_banana/sensor_readings/latest").set(s_lat)
            threading.Event().wait(0.06)

            sched.run_once(now=t_done)
            irr_done = self.fake_fs.collection("farm_schedules").document(irr_id).get().to_dict()
            self.assertEqual(irr_done["status"], "Completed")
            self.assertIsNotNone(irr_done["actual_end"])
            self.assertGreaterEqual(irr_done["actual_runtime_seconds"], 60)

            fert_doc = self.fake_fs.collection("farm_schedules").document(fert_id).get().to_dict()
            self.assertEqual(fert_doc["status"], "Running")

            # Step 3: Advance time past Fertigation 1.0 min -> Fertigation completes & logs history
            t_fert_done = t_done + timedelta(seconds=65)
            sim_clock[0] = t_fert_done
            s_lat["timestamp"] = t_fert_done.isoformat()
            self.fake_rtdb.child("smart_banana/sensor_readings/latest").set(s_lat)
            threading.Event().wait(0.06)

            sched.run_once(now=t_fert_done)
            fert_done = self.fake_fs.collection("farm_schedules").document(fert_id).get().to_dict()
            self.assertEqual(fert_done["status"], "Completed")
            hist = self.fake_fs.collection("fertigation_history").document(fert_id).get().to_dict()
            self.assertIsNotNone(hist)
            self.assertTrue(hist["simulated"])
            self.assertEqual(hist["total_fertilizer_kg"], 3.0)

            # Step 4: Crash / Restart recovery stops an interrupted Running schedule safely without resuming
            crashed_id = "crashed_sched_1"
            self.fake_fs.collection("farm_schedules").document(crashed_id).set({
                "schedule_id": crashed_id,
                "schedule_version": cfg["schedule_version"],
                "date": today_str,
                "pump_id": "relay_1",
                "operation": "Irrigation",
                "status": "Running",
                "actual_start": t_fert_done,
                "execution_approved": True,
            })
            # Force relay_1 ON in RTDB as if scheduler crashed mid-run
            mc = self.fake_rtdb.child("smart_banana/motor_control").get()
            mc["commands"]["relay_1"] = {
                "desired_state": True,
                "command_id": "CRASH_ON",
                "updated_at": t_fert_done.isoformat(),
            }
            mc["status"]["relay_1"]["state"] = "ON"
            self.fake_rtdb.child("smart_banana/motor_control").set(mc)

            recovered = background_scheduler.recover_unfinished_schedules(ack_timeout=3)
            self.assertEqual(recovered, 1)
            crashed_after = self.fake_fs.collection("farm_schedules").document(crashed_id).get().to_dict()
            self.assertEqual(crashed_after["status"], "Failed")
            self.assertFalse(crashed_after["execution_approved"])
            self.assertTrue(crashed_after["requires_manual_approval"])
        finally:
            stop_ctrl.set()
            t.join(timeout=2)

    def test_daily_statistics_and_api_auth(self):
        today_str = datetime.now(IST).date().isoformat()
        day_start, day_end = get_day_range(today_str)
        self.assertEqual(
            calculate_overlap_seconds(
                day_start - timedelta(minutes=10),
                day_start + timedelta(minutes=15),
                day_start,
                day_end,
            ),
            900,
        )

        # Daily stats on Future date -> no fabricated data
        future_str = (datetime.now(IST).date() + timedelta(days=5)).isoformat()
        fut = get_daily_statistics(future_str)
        self.assertEqual(fut["date_type"], "Future")
        self.assertFalse(fut["actual_data_available"])
        self.assertIsNone(fut["sensor_statistics"])

        # FastAPI route, Pydantic validation, auth dependency, and ML /predict testing
        from backend.auth import verify_api_access

        route_paths = {getattr(r, "path", None) for r in app.routes}
        for expected_path in (
            "/health",
            "/predict",
            "/api/farm-calendar/planting-date",
            "/api/farm-calendar/calibration",
            "/api/farm-calendar/automation",
            "/api/motor/command",
            "/api/motor/emergency-stop",
            "/api/motor/emergency-reset",
        ):
            self.assertIn(expected_path, route_paths)

        with patch.dict(os.environ, {"UZHAVANAI_API_KEY": "secret-test-key"}):
            # Health endpoint
            h = backend_main.health_check()
            self.assertEqual(h["status"], "healthy")
            self.assertTrue(h["model_loaded"])

            # Auth rejects missing/wrong key
            with self.assertRaises(HTTPException) as unauth_ctx:
                verify_api_access(authorization=None, x_api_key=None)
            self.assertEqual(unauth_ctx.exception.status_code, 401)

            with self.assertRaises(HTTPException) as bad_ctx:
                verify_api_access(authorization="Bearer wrong", x_api_key=None)
            self.assertEqual(bad_ctx.exception.status_code, 401)

            auth_ok = verify_api_access(authorization=None, x_api_key="secret-test-key")
            self.assertTrue(auth_ok["authenticated"])

            # Authorized planting-date update succeeds
            ok = farm_calendar_route.set_planting_date(
                farm_calendar_route.PlantingDateRequest(
                    planting_date="2026-06-04",
                    confirmed=True,
                ),
                _auth=auth_ok,
            )
            self.assertEqual(ok["harvest_date"], "2027-05-30")

            # Second change without confirmation returns 400
            with self.assertRaises(HTTPException) as unconf_ctx:
                farm_calendar_route.set_planting_date(
                    farm_calendar_route.PlantingDateRequest(
                        planting_date="2026-06-10",
                        confirmed=False,
                    ),
                    _auth=auth_ok,
                )
            self.assertEqual(unconf_ctx.exception.status_code, 400)

            # Attempting to enable physical_operation_enabled=True is blocked (400)
            with self.assertRaises(HTTPException) as phys_ctx:
                farm_calendar_route.set_simulation_automation(
                    farm_calendar_route.AutomationSettingsRequest(
                        physical_operation_enabled=True,
                    ),
                    _auth=auth_ok,
                )
            self.assertEqual(phys_ctx.exception.status_code, 400)

            # Daily calendar & statistics endpoints return expected structures
            cal = farm_calendar_route.daily_calendar(datetime.now(IST).date())
            self.assertEqual(cal["date_type"], "Today")

            stats = farm_calendar_route.read_daily_statistics(
                (datetime.now(IST).date() + timedelta(days=5))
            )
            self.assertEqual(stats["date_type"], "Future")

            # Motor command fails closed when controller offline (409)
            with self.assertRaises(HTTPException) as motor_off_ctx:
                motor_control_route.send_protected_motor_command(
                    motor_control_route.MotorCommandRequest(
                        relay_id="relay_1",
                        desired_state=True,
                    ),
                    _auth=auth_ok,
                )
            self.assertEqual(motor_off_ctx.exception.status_code, 409)

            # OFF command always allowed even when controller offline
            motor_off = motor_control_route.send_protected_motor_command(
                motor_control_route.MotorCommandRequest(
                    relay_id="relay_1",
                    desired_state=False,
                ),
                _auth=auth_ok,
            )
            self.assertTrue(motor_off["success"])

            # POST /predict runs ML model, saves RTDB/Firestore, and logs low-moisture alert
            pred = backend_main.predict_soil(
                backend_main.SoilReading(
                    device_id="TEST_VIRTUAL_ESP32",
                    Moisture_Percentage=25.0,
                    Temperature_C=30.0,
                    EC_Value=1.0,
                    pH_Level=6.5,
                    Nitrogen_mg_kg=140.0,
                    Phosphorus_mg_kg=35.0,
                    Potassium_mg_kg=250.0,
                )
            )
            self.assertEqual(pred["status"], "success")
            self.assertIn("prediction", pred)
            self.assertEqual(pred["database"]["realtime_database"], "saved")
            self.assertEqual(pred["database"]["cloud_firestore"], "saved")
            activities = [
                d.to_dict() for d in self.fake_fs.collection("farm_activities").stream()
            ]
            self.assertTrue(
                any(a.get("event_type") == "LOW_SOIL_MOISTURE" for a in activities)
            )


if __name__ == "__main__":
    unittest.main(verbosity=2)
