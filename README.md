# UzhavanAI — Smart Banana Farming Platform

AI-powered precision irrigation, fertigation, soil health monitoring, and dual-relay actuator simulation platform for banana cultivation (`Asia/Kolkata`).

> **Safety Notice**: Physical hardware operation is **disabled** (`physical_operation_enabled: false`). All scheduling and motor execution operate in **SIMULATION** mode only, with `MONITOR_ONLY` enabled by default. All agronomic irrigation and fertilizer tables are project simulation assumptions requiring agricultural validation before physical field deployment.

---

## Architecture Overview

- **Frontend (`Dashboard/`)**: React 19 + Vite dashboard with real-time Firebase RTDB telemetry, Recharts soil charts, AI soil diagnosis, dual-relay manual motor controls with E-stop/reset, system connectivity monitor, and Farm Activity Calendar.
- **Backend (`backend/`)**: Python + FastAPI API serving Random Forest soil health predictions (`banana_soil_model.pkl`), Farm Activity Calendar endpoints, daily statistics, concurrency-safe schedule synchronization, and authenticated motor/automation endpoints.
- **Background Scheduler (`run_farm_scheduler.py`)**: Independent process (`BackgroundFarmScheduler`) with Firestore heartbeat monitoring, cross-process distributed sync locking, crash/restart recovery, and simulation-only automatic irrigation & fertigation execution.
- **Virtual IoT Node (`virtual_sensor.py`)**: Seven-parameter soil sensor simulator + atomic dual-relay virtual motor controller (`SIMULATED_DUAL_RELAY_CONTROLLER`) with mutual pump interlocking, runtime watchdog, stale ON rejection, and activity logging.
- **Future Hardware (`firmware/`, `ESP32_LORAWAN_INTEGRATION.md`)**: Hardware-independent architecture ready for ESP32 + 7-in-1 RS485/Modbus soil sensor + LoRaWAN Class C dual-relay hardware.

---

## Project Folder Structure

```text
CRF_banana_dataset/
├── backend/
│   ├── auth.py                      # API key / Firebase ID token access control
│   ├── firebase_config.py           # Firebase Admin RTDB + Firestore initialization
│   ├── main.py                      # FastAPI app, /predict, /health, router wiring
│   ├── routes/
│   │   ├── farm_calendar.py         # Farm calendar, crop config, schedules, stats, connectivity
│   │   └── motor_control.py         # Protected /api/motor/* endpoints
│   └── services/
│       ├── activity_logger.py       # Deduplicated Firestore farm_activities logger
│       ├── background_scheduler.py  # Scheduler loop, 20-step auto simulation, crash recovery
│       ├── crop_config.py           # Transactional crop config, version/revision management
│       ├── crop_lifecycle.py        # 360-day / 30-day month lifecycle & growth stage logic
│       ├── daily_statistics.py      # Past/Today/Future stats, 7-param min/max/avg/latest
│       ├── farm_scheduler.py        # Distributed Firestore lock, idempotent schedule sync
│       ├── fertigation.py           # 7-day fertigation & calibration-based runtime logic
│       ├── irrigation.py            # Stage-based irrigation water & 8 LPH runtime logic
│       ├── motor_activity.py        # Confirmed motor ON/OFF activity detection & worker
│       ├── motor_safety.py          # Fail-closed interlocking, E-stop, moisture & runtime rules
│       ├── schedule_lifecycle.py    # Missed schedule expiration & lifecycle refresh
│       └── scheduler_status.py      # Scheduler heartbeat & full system connectivity checks
├── Dashboard/
│   ├── src/
│   │   ├── components/              # Header, SoilHealthCard, MotorControlSection, FarmActivityCalendar, etc.
│   │   ├── services/farmCalendarApi.js
│   │   ├── App.jsx
│   │   └── firebase.js
│   ├── .env.example
│   ├── package.json
│   └── vite.config.js
├── firmware/
│   └── esp32_smart_banana_node.ino
├── banana_soil_model.pkl            # Calibrated Random Forest classifier
├── virtual_sensor.py                # Virtual 7-in-1 ESP32 + simulated dual-relay controller
├── run_farm_scheduler.py            # Standalone background scheduler runner
├── test_comprehensive_suite.py      # Isolated full-stack unit & integration test suite
├── test_*.py                        # Module test scripts
├── database.rules.json              # Current RTDB rules
├── database.rules.production.json   # Restricted production RTDB rules template
├── firestore.rules                  # Restricted production Firestore rules template
├── firebase.json                    # Firebase Hosting & rules configuration
├── requirements.txt                 # Pinned Python dependencies
├── .env.example                     # Backend environment variable template
├── .gitignore
├── ESP32_LORAWAN_INTEGRATION.md     # Hardware protocol & migration guide
└── README.md
```

---

## API Endpoint Documentation

### Core & AI Prediction
| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `GET` | `/` | Public | API metadata and loaded ML model info |
| `GET` | `/health` | Public | Backend, model, RTDB, and Firestore health status |
| `GET` | `/api/info` | Public | Model classes, features, and hardware mode metadata |
| `POST` | `/predict` | Public | Run Random Forest prediction on 7 soil parameters, update RTDB/Firestore, log deduplicated alerts |

### Farm Activity Calendar (`/api/farm-calendar`)
| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `GET` | `/api/farm-calendar/config` | Public | Current crop configuration + `current_lifecycle` |
| `PUT` | `/api/farm-calendar/planting-date` | Protected | Update planting date (requires `confirmed: true` if already set), bump `schedule_version`, resync schedules |
| `PUT` | `/api/farm-calendar/calibration` | Protected | Update `solution_flow_lph` & `concentration_gpl`, bump `schedule_version`, resync schedules |
| `PUT` | `/api/farm-calendar/automation` | Protected | Update simulation-only automation flags (`physical_operation_enabled` cannot be set `true`) |
| `GET` | `/api/farm-calendar/monthly?year=&month=` | Public | Monthly calendar day indicators (irrigation, fertigation, planting, harvest) |
| `GET` | `/api/farm-calendar/daily/{selected_date}` | Public | Selected date type (`Past`/`Today`/`Future`), plan (not fabricated for Past), and activities |
| `GET` | `/api/farm-calendar/statistics/{selected_date}` | Public | Daily sensor stats (min/max/avg/latest for 7 parameters), AI summary, actual pump runtime/start/stop/source |
| `GET` | `/api/farm-calendar/schedules/daily/{selected_date}` | Public | Saved Firestore schedules for date |
| `GET` | `/api/farm-calendar/schedules/monthly?year=&month=` | Public | Saved schedules grouped by date |
| `POST` | `/api/farm-calendar/schedules/sync` | Protected | Synchronize upcoming schedules with distributed lock |
| `POST` | `/api/farm-calendar/schedules/refresh` | Protected | Mark missed schedules and synchronize upcoming schedules |
| `POST` | `/api/farm-calendar/schedules/{schedule_id}/approve` | Protected | Approve or revoke simulation execution on a schedule |
| `GET` | `/api/farm-calendar/scheduler/status` | Public | Background scheduler heartbeat and mode status |
| `GET` | `/api/farm-calendar/connectivity` | Public | Live health of backend, RTDB, Firestore, scheduler, motor controller, and virtual sensor |

### Protected Motor Control (`/api/motor`)
| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `GET` | `/api/motor/status` | Public | Read RTDB motor status, commands, and controller heartbeat |
| `POST` | `/api/motor/command` | Protected | Safety-validated simulated motor command dispatch (`validate_motor_command`) |
| `POST` | `/api/motor/emergency-stop` | Protected | Trigger emergency lockout and force both relays OFF |
| `POST` | `/api/motor/emergency-reset` | Protected | Release emergency lockout only when both relays are confirmed OFF (never auto-starts pumps) |

> **Authentication**: Set `UZHAVANAI_API_KEY=<strong-secret>` (send via `X-API-Key` or `Authorization: Bearer`) or set `UZHAVANAI_AUTH_MODE=firebase` for Firebase ID token verification.

---

## Firebase Database Structure

### Firebase Realtime Database (`smart_banana/`)
- `smart_banana/sensor_readings/latest` — Latest 7-parameter reading, AI prediction, soil health score, timestamp
- `smart_banana/sensor_readings/history/{pushId}` — Historical sensor & prediction snapshots
- `smart_banana/predictions/latest` — Latest AI prediction record
- `smart_banana/motor_control/commands/{relay_1|relay_2}` — Desired state, `command_id`, `source`, `expires_at`, `max_runtime_seconds`, `updated_at`
- `smart_banana/motor_control/commands/emergency_stop` — `{ active, command_id, timestamp }`
- `smart_banana/motor_control/status/{relay_1|relay_2}` — Confirmed state (`ON`/`OFF`), `confirmed`, `simulated`, `last_command_id`, `command_source`, `started_at`, `stopped_at`, `runtime_seconds`, `updated_at`
- `smart_banana/motor_control/controller_heartbeat` — `{ device_id, timestamp, mode, simulated, state }`

### Cloud Firestore Collections
- `crop_config/banana_crop` — Planting/harvest dates, dripper/calibration parameters, `config_revision`, `schedule_version`, automation flags (`physical_operation_enabled: false`)
- `farm_schedules/{schedule_id}` — Deterministic SHA-256 ID (`version:date:pump_id`), status (`Scheduled`, `Running`, `Completed`, `Skipped`, `Cancelled`, `Failed`, `Emergency Stopped`), planned/actual timestamps, `execution_approved`
- `farm_activities/{event_id}` — Deterministic deduplicated activity timeline (`IRRIGATION_ON/OFF`, `FERTIGATION_ON/OFF`, `AI_PREDICTION`, `SENSOR_ALERT`, `LOW_SOIL_MOISTURE`, `EMERGENCY_STOP`, `EMERGENCY_RESET`, `SCHEDULE_SKIPPED/FAILED/CANCELLED`, `PLANTING_DATE_UPDATED`, `CROP_COMPLETED`)
- `farm_system_status/background_scheduler` — Scheduler heartbeat, mode, and cycle decisions
- `farm_system_status/schedule_sync_lock` — Distributed cross-process lease lock for concurrent schedule synchronization
- `fertigation_history/{schedule_id}` — Completed fertigation simulation records
- `predictions/` & `devices/{device_id}` — Persistent AI prediction history and latest device telemetry

---

## Startup Commands (Local Development)

Run each component in its own terminal from the project root (`C:\Users\jayar\Desktop\CRF_banana_dataset`):

1. **FastAPI Backend**:
   ```powershell
   .\backend\venv\Scripts\python.exe -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
   ```
2. **Background Farm Scheduler** (defaults to `MONITOR_ONLY`):
   ```powershell
   .\backend\venv\Scripts\python.exe run_farm_scheduler.py
   ```
3. **Virtual Sensor & Simulated Dual-Relay Controller**:
   ```powershell
   .\backend\venv\Scripts\python.exe virtual_sensor.py
   ```
4. **React Dashboard**:
   ```powershell
   cd Dashboard
   npm run dev
   ```

---

## Simulation Testing Instructions

Run the isolated automated tests (safe offline mocks — never touches live Firebase):

```powershell
# Comprehensive unit, concurrency, simulation, safety, recovery & API suite
.\backend\venv\Scripts\python.exe test_comprehensive_suite.py

# Existing module verification suites
.\backend\venv\Scripts\python.exe test_motor_safety.py
.\backend\venv\Scripts\python.exe test_background_scheduler.py
.\backend\venv\Scripts\python.exe test_farm_calendar.py
.\backend\venv\Scripts\python.exe test_motor_activity.py

# Python compilation check
.\backend\venv\Scripts\python.exe -m py_compile backend\main.py backend\auth.py backend\firebase_config.py backend\routes\farm_calendar.py backend\routes\motor_control.py backend\services\*.py virtual_sensor.py run_farm_scheduler.py

# Frontend lint and production build
cd Dashboard
npm run lint
npm run build
```

---

## Deployment Instructions

1. **Configure Environment Variables**:
   - Copy `.env.example` to `.env` for the backend/scheduler. Set a strong `UZHAVANAI_API_KEY`, set `UZHAVANAI_REQUIRE_AUTH=true`, and configure `CORS_ORIGINS` to your hosted frontend origin.
   - Copy `Dashboard/.env.example` to `Dashboard/.env.production` with your hosted backend `VITE_API_BASE_URL` and matching `VITE_API_KEY` (or Firebase Auth).
   - Never commit `backend/serviceAccountKey.json` or `.env*` files.
2. **Build Frontend & Deploy Hosting** (only when ready and approved):
   ```powershell
   cd Dashboard
   npm run build
   cd ..
   firebase deploy --only hosting
   ```
3. **Apply Restricted Firebase Security Rules** (when approved):
   - Review `database.rules.production.json` and `firestore.rules` before applying via `firebase deploy --only database,firestore:rules`.
4. **Host Backend & Independent Scheduler**:
   - Deploy FastAPI (`uvicorn backend.main:app --host 0.0.0.0 --port 8000`) on a cloud VM/container service.
   - Run `python run_farm_scheduler.py` as an independent always-on worker/systemd service (`Restart=always`) so scheduled operations do not depend on the browser remaining open.

---

## Future ESP32 Integration

See [ESP32_LORAWAN_INTEGRATION.md](ESP32_LORAWAN_INTEGRATION.md) for GPIO pinouts, 7-in-1 RS485/Modbus RTU telemetry, LoRaWAN Class C payload encoding, controller heartbeat contract, command acknowledgement schema, and hardware fail-safe rules.
