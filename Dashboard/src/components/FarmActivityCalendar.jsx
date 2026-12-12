
import React, { useState, useEffect, useCallback, useRef } from "react";

import {
    getCropConfig,
    getMonthlyCalendar,
    getSelectedDateData,
    setScheduleApproval,
    updateCalibration,
    updatePlantingDate,
    updateSimulationAutomation
} from "../services/farmCalendarApi";

import "./FarmActivityCalendar.css";

const WEEKDAYS = [
    "Sun", "Mon", "Tue", "Wed",
    "Thu", "Fri", "Sat"
];

const LEGEND = [
    { name: "Irrigation", color: "#0284c7" },
    { name: "Fertigation", color: "#d97706" },
    { name: "Planting", color: "#059669" },
    { name: "Harvest", color: "#9333ea" }
];

const SOIL_PARAMETERS = [
    { key: "Moisture_Percentage", label: "Soil Moisture", unit: "%" },
    { key: "Temperature_C", label: "Soil Temperature", unit: "°C" },
    { key: "EC_Value", label: "Electrical Conductivity", unit: "mS/cm" },
    { key: "pH_Level", label: "Soil pH", unit: "pH" },
    { key: "Nitrogen_mg_kg", label: "Nitrogen (N)", unit: "mg/kg" },
    { key: "Phosphorus_mg_kg", label: "Phosphorus (P)", unit: "mg/kg" },
    { key: "Potassium_mg_kg", label: "Potassium (K)", unit: "mg/kg" }
];

function getTodayIST() {
    const parts = new Intl.DateTimeFormat("en-GB", {
        timeZone: "Asia/Kolkata",
        year: "numeric",
        month: "2-digit",
        day: "2-digit"
    }).formatToParts(new Date());

    const value = type =>
        parts.find(part => part.type === type)?.value;

    return `${value("year")}-${value("month")}-${value("day")}`;
}

function formatDate(value) {
    if (!value) return "Not configured";

    return new Date(`${value}T00:00:00Z`)
        .toLocaleDateString("en-GB", {
            day: "2-digit",
            month: "short",
            year: "numeric",
            timeZone: "UTC"
        });
}

function formatTimeIST(value) {
    if (!value) return "—";
    const parsed = new Date(value);
    if (Number.isNaN(parsed.getTime())) return "—";
    return parsed.toLocaleTimeString("en-IN", {
        timeZone: "Asia/Kolkata",
        hour: "2-digit",
        minute: "2-digit",
        second: "2-digit",
        hour12: true
    }) + " IST";
}

function formatMinutesAsDuration(minutes) {
    if (minutes === null || minutes === undefined || Number.isNaN(Number(minutes))) {
        return "—";
    }
    const mins = Number(minutes);
    const totalSeconds = Math.round(mins * 60);
    const hrs = Math.floor(totalSeconds / 3600);
    const remMins = Math.floor((totalSeconds % 3600) / 60);
    const secs = totalSeconds % 60;
    const parts = [];
    if (hrs > 0) parts.push(`${hrs}h`);
    if (remMins > 0 || hrs > 0) parts.push(`${remMins}m`);
    if (secs > 0 || parts.length === 0) parts.push(`${secs}s`);
    return `${mins} min (${parts.join(" ")})`;
}

function formatSecondsAsDuration(seconds) {
    if (seconds === null || seconds === undefined || Number.isNaN(Number(seconds))) {
        return "0s";
    }
    const total = Math.max(0, Math.round(Number(seconds)));
    const hrs = Math.floor(total / 3600);
    const mins = Math.floor((total % 3600) / 60);
    const secs = total % 60;
    if (hrs > 0) return `${hrs}h ${mins}m ${secs}s`;
    if (mins > 0) return `${mins}m ${secs}s`;
    return `${secs}s`;
}

function computePlannedTimes(selectedDate, startTimeStr, runtimeMinutes) {
    if (!selectedDate || !startTimeStr || runtimeMinutes == null) {
        return { start: null, end: null };
    }
    const startIso = `${selectedDate}T${startTimeStr}:00+05:30`;
    const startDate = new Date(startIso);
    if (Number.isNaN(startDate.getTime())) {
        return { start: null, end: null };
    }
    const endDate = new Date(startDate.getTime() + Number(runtimeMinutes) * 60000);
    return {
        start: startDate.toISOString(),
        end: endDate.toISOString()
    };
}

function getGrowthStageLocal(cropDay, elapsed) {
    if (elapsed < 0) return "Not Planted";
    if (elapsed >= 360) return "Harvest / Completed";
    if (cropDay <= 60) return "Root Establishment";
    if (cropDay <= 120) return "Early Vegetative";
    if (cropDay <= 240) return "Peak Vegetative";
    return "Maturation";
}

function getCropProgress(config, today) {
    if (!config?.planting_date) return null;

    if (config.current_lifecycle) {
        const lc = config.current_lifecycle;
        return {
            age: lc.elapsed_days,
            cropDay: lc.crop_day,
            currentMonth: lc.current_month,
            completedMonths: lc.completed_months,
            remaining: lc.remaining_days,
            percentage: lc.progress_percentage,
            growthStage: lc.growth_stage,
            status: lc.status
        };
    }

    const duration = config.crop_duration || 360;

    const elapsed = Math.floor(
        (
            Date.parse(today) -
            Date.parse(config.planting_date)
        ) / 86400000
    );

    const age = Math.min(
        duration,
        Math.max(0, elapsed)
    );

    const cropDay = elapsed < 0 ? 0 : elapsed >= duration ? duration : elapsed + 1;
    const currentMonth = elapsed < 0 ? 0 : elapsed >= duration ? 12 : Math.floor(elapsed / 30) + 1;

    return {
        age,
        cropDay,
        currentMonth,
        completedMonths: Math.floor(age / 30),
        remaining: duration - age,
        percentage: (age / duration) * 100,
        growthStage: getGrowthStageLocal(cropDay, elapsed),
        status: elapsed < 0
            ? "Not planted"
            : elapsed >= duration
                ? "Completed"
                : "Growing"
    };
}

function getEventBadgeClass(eventType) {
    if (!eventType) return "fac-badge-neutral";
    if (eventType.startsWith("IRRIGATION")) return "fac-badge-irrigation";
    if (eventType.startsWith("FERTIGATION")) return "fac-badge-fertigation";
    if (eventType === "PLANTING_DATE_UPDATED" || eventType === "CROP_COMPLETED") return "fac-badge-crop";
    if (
        eventType === "EMERGENCY_STOP" ||
        eventType === "SCHEDULE_FAILED" ||
        eventType === "LOW_SOIL_MOISTURE" ||
        eventType === "SENSOR_ALERT"
    ) {
        return "fac-badge-danger";
    }
    if (
        eventType === "SCHEDULE_SKIPPED" ||
        eventType === "SCHEDULE_CANCELLED" ||
        eventType === "EMERGENCY_RESET"
    ) {
        return "fac-badge-warning";
    }
    return "fac-badge-neutral";
}

function getScheduleStatusClass(status) {
    switch (status) {
        case "Completed":
            return "fac-status-completed";
        case "Running":
            return "fac-status-running";
        case "Scheduled":
            return "fac-status-scheduled";
        case "Skipped":
        case "Cancelled":
            return "fac-status-warning";
        case "Failed":
        case "Emergency Stopped":
            return "fac-status-danger";
        default:
            return "";
    }
}

export default function FarmActivityCalendar() {

    const [today, setToday] = useState(getTodayIST);

    const [selectedDate, setSelectedDate] =
        useState(getTodayIST);

    const [month, setMonth] = useState(() => {
        const [year, month] = getTodayIST().split("-");

        return {
            year: Number(year),
            month: Number(month)
        };
    });

    const [config, setConfig] = useState(null);
    const [days, setDays] = useState([]);
    const [loading, setLoading] = useState(true);
    const [error, setError] = useState("");
    const [refreshKey, setRefreshKey] = useState(0);
    const [editingPlanting, setEditingPlanting] = useState(false);
    const [newPlantingDate, setNewPlantingDate] = useState("");
    const [savingPlanting, setSavingPlanting] = useState(false);
    const [plantingError, setPlantingError] = useState("");
    const [plantingSuccess, setPlantingSuccess] = useState("");

    const [selectedData, setSelectedData] = useState(null);
    const [selectedLoading, setSelectedLoading] = useState(true);
    const [selectedError, setSelectedError] = useState("");
    const [lastSelectedSync, setLastSelectedSync] = useState(null);

    const [showControls, setShowControls] = useState(false);
    const [flowInput, setFlowInput] = useState("");
    const [concInput, setConcInput] = useState("");
    const [savingControls, setSavingControls] = useState(false);
    const [controlNotice, setControlNotice] = useState({ type: "", message: "" });
    const [approvingId, setApprovingId] = useState(null);

    const selectedControllerRef = useRef(null);
    const selectedInFlightRef = useRef(false);

    // Update the farm date using Indian Standard Time.
    useEffect(() => {
        const timer = setInterval(() => {
            setToday(getTodayIST());
        }, 30000);

        return () => clearInterval(timer);
    }, []);

    // Load crop configuration and monthly calendar.
    useEffect(() => {

        const controller = new AbortController();

        async function loadCalendar() {

            setLoading(true);
            setError("");
            setDays([]);

            try {

                const [crop, calendar] =
                    await Promise.all([
                        getCropConfig({
                            signal: controller.signal
                        }),

                        getMonthlyCalendar(
                            month.year,
                            month.month,
                            {
                                signal: controller.signal
                            }
                        )
                    ]);

                if (controller.signal.aborted) return;

                setConfig(crop);
                setDays(calendar.days || []);
                setFlowInput(
                    crop?.solution_flow_lph != null
                        ? String(crop.solution_flow_lph)
                        : ""
                );
                setConcInput(
                    crop?.concentration_gpl != null
                        ? String(crop.concentration_gpl)
                        : ""
                );

            } catch (err) {

                if (!controller.signal.aborted) {
                    setError(
                        err.message || "Unable to load calendar"
                    );
                }

            } finally {

                if (!controller.signal.aborted) {
                    setLoading(false);
                }
            }
        }

        loadCalendar();

        return () => controller.abort();

    }, [month.year, month.month, refreshKey, today]);

    // Fetch selected-date details with request cancellation and overlap prevention.
    const loadSelectedDate = useCallback(async (targetDate, { background = false } = {}) => {
        if (background && selectedInFlightRef.current) {
            return;
        }

        if (selectedControllerRef.current) {
            selectedControllerRef.current.abort();
        }

        const controller = new AbortController();
        selectedControllerRef.current = controller;
        selectedInFlightRef.current = true;

        if (!background) {
            setSelectedLoading(true);
            setSelectedError("");
        }

        try {
            const data = await getSelectedDateData(targetDate, {
                signal: controller.signal
            });

            if (controller.signal.aborted) return;

            setSelectedData(data);
            setSelectedError("");
            setLastSelectedSync(new Date().toISOString());
        } catch (err) {
            if (controller.signal.aborted) return;
            setSelectedError(err.message || "Unable to load selected date details.");
            if (!background) {
                setSelectedData(null);
            }
        } finally {
            if (selectedControllerRef.current === controller) {
                selectedControllerRef.current = null;
                selectedInFlightRef.current = false;
                setSelectedLoading(false);
            }
        }
    }, []);

    useEffect(() => {
        loadSelectedDate(selectedDate);
        return () => {
            if (selectedControllerRef.current) {
                selectedControllerRef.current.abort();
                selectedControllerRef.current = null;
                selectedInFlightRef.current = false;
            }
        };
    }, [selectedDate, refreshKey, loadSelectedDate]);

    // Refresh today's data automatically every 30 seconds.
    useEffect(() => {
        if (selectedDate !== today) return;

        const timer = setInterval(() => {
            loadSelectedDate(selectedDate, { background: true });
        }, 30000);

        return () => clearInterval(timer);
    }, [selectedDate, today, loadSelectedDate]);

    const progress = getCropProgress(config, today);

    const monthTitle = new Date(
        Date.UTC(month.year, month.month - 1, 1)
    ).toLocaleDateString("en-GB", {
        month: "long",
        year: "numeric",
        timeZone: "UTC"
    });

    const firstWeekday = new Date(
        Date.UTC(month.year, month.month - 1, 1)
    ).getUTCDay();

    const totalDays = new Date(
        Date.UTC(month.year, month.month, 0)
    ).getUTCDate();

    const calendarCells = [
        ...Array(firstWeekday).fill(null),

        ...Array.from({ length: totalDays }, (_, i) => {

            const date = [
                month.year,
                String(month.month).padStart(2, "0"),
                String(i + 1).padStart(2, "0")
            ].join("-");

            return {
                date,
                day: i + 1,
                data: days.find(item => item.date === date)
            };
        })
    ];

    while (calendarCells.length % 7 !== 0) {
        calendarCells.push(null);
    }

function calculateHarvestDate(plantingDate) {

    if (!plantingDate) return null;

    const date = new Date(
        `${plantingDate}T00:00:00Z`
    );

    if (Number.isNaN(date.getTime())) return null;

    date.setUTCDate(date.getUTCDate() + 360);

    return date.toISOString().slice(0, 10);
}

function openPlantingEditor() {

    setNewPlantingDate(
        config?.planting_date || today
    );

    setPlantingError("");
    setPlantingSuccess("");
    setEditingPlanting(true);
}

async function savePlantingDate() {

    if (savingPlanting) return;

    if (!newPlantingDate) {
        setPlantingError("Please select a planting date.");
        return;
    }

    if (newPlantingDate === config?.planting_date) {
        setEditingPlanting(false);
        return;
    }

    const confirmed = window.confirm(
        "Changing the planting date will recalculate " +
        "the harvest date and upcoming farm schedules. " +
        "Do you want to continue?"
    );

    if (!confirmed) return;

    setSavingPlanting(true);
    setPlantingError("");
    setPlantingSuccess("");

    try {

        const result = await updatePlantingDate(
            newPlantingDate,
            true
        );

        if (result?.success === false) {
            throw new Error(
                result.message || "Planting date update failed"
            );
        }

        setEditingPlanting(false);

        if (result?.schedule_sync?.success === false) {

            setPlantingError(
                "Planting date updated, but schedule " +
                "synchronization failed. Check the backend."
            );

        } else {

            setPlantingSuccess(
                "Planting date updated successfully."
            );
        }

    } catch (error) {

        setPlantingError(
            `${error.message}. Refresh and verify the saved date before retrying.`
        );

    } finally {

        setSavingPlanting(false);

        setRefreshKey(value => value + 1);
    }
}


    function changeMonth(direction) {

        const next = new Date(Date.UTC(
            month.year,
            month.month - 1 + direction,
            1
        ));

        setMonth({
            year: next.getUTCFullYear(),
            month: next.getUTCMonth() + 1
        });

        setSelectedDate(
            next.toISOString().slice(0, 10)
        );
    }

    function goToToday() {

        const current = getTodayIST();

        const [year, month] = current.split("-");

        setMonth({
            year: Number(year),
            month: Number(month)
        });

        setSelectedDate(current);
    }

    const dateType = selectedDate === today
        ? "Today"
        : selectedDate < today
            ? "Past"
            : "Future";

    const selectedCalendar = selectedData?.calendar || null;
    const selectedStats = selectedData?.statistics || null;
    const selectedSchedules = selectedData?.schedules?.schedules || [];

    const irrigationSchedule =
        selectedSchedules.find(s => s.pump_id === "relay_1" && s.status !== "Cancelled") ||
        selectedSchedules.find(s => s.pump_id === "relay_1") ||
        null;
    const fertigationSchedule =
        selectedSchedules.find(s => s.pump_id === "relay_2" && s.status !== "Cancelled") ||
        selectedSchedules.find(s => s.pump_id === "relay_2") ||
        null;

    const irrigationPlan = dateType !== "Past"
        ? (selectedCalendar?.plan?.irrigation || null)
        : null;
    const fertigationPlan = dateType !== "Past"
        ? (selectedCalendar?.plan?.fertigation || null)
        : null;

    const irrigationStats = selectedStats?.motor_statistics?.relay_1 || null;
    const fertigationStats = selectedStats?.motor_statistics?.relay_2 || null;
    const aiSummary = selectedStats?.ai_summary || null;
    const sensorStats = selectedStats?.sensor_statistics || null;
    const activities = selectedStats?.activities ?? selectedCalendar?.activities ?? [];

    const irrigationPlannedWindow = irrigationSchedule?.scheduled_start
        ? {
            start: irrigationSchedule.scheduled_start,
            end: irrigationSchedule.scheduled_end
        }
        : computePlannedTimes(
            selectedDate,
            config?.irrigation_start_time,
            irrigationPlan?.runtime_minutes
        );

    const fertigationPlannedWindow = fertigationSchedule?.scheduled_start
        ? {
            start: fertigationSchedule.scheduled_start,
            end: fertigationSchedule.scheduled_end
        }
        : computePlannedTimes(
            selectedDate,
            config?.fertigation_start_time,
            fertigationPlan?.runtime_minutes
        );

    const irrigationSourcePlan = irrigationPlan || irrigationSchedule?.plan || null;
    const fertigationSourcePlan = fertigationPlan || fertigationSchedule?.plan || null;

    const irrigationCalibrationOk = config?.drippers_per_plant > 0 && config?.flow_per_dripper > 0;
    const fertigationCalibrationRequired =
        fertigationSourcePlan?.scheduled === true &&
        (
            fertigationSourcePlan?.calibration_required === true ||
            fertigationSchedule?.calibration_required === true ||
            fertigationSourcePlan?.runtime_minutes == null
        );

    const isAutoSimActive =
        config?.simulation_execution_enabled === true &&
        config?.physical_operation_enabled !== true;

    async function handleSaveCalibration(event) {
        event.preventDefault();
        if (savingControls) return;
        const flow = Number(flowInput);
        const conc = Number(concInput);
        if (!flow || flow <= 0 || !conc || conc <= 0) {
            setControlNotice({
                type: "error",
                message: "Enter positive values for solution flow (LPH) and concentration (g/L)."
            });
            return;
        }
        setSavingControls(true);
        setControlNotice({ type: "", message: "" });
        try {
            const updated = await updateCalibration(flow, conc);
            setConfig(updated);
            setControlNotice({
                type: "success",
                message: "Fertigation calibration saved and upcoming schedules synchronized."
            });
            setRefreshKey(v => v + 1);
        } catch (err) {
            setControlNotice({
                type: "error",
                message: err.message || "Failed to update calibration."
            });
        } finally {
            setSavingControls(false);
        }
    }

    async function handleToggleAutomation(field, nextValue) {
        if (savingControls) return;
        if (nextValue === true) {
            const confirmed = window.confirm(
                "Enable simulation-only scheduling control? Physical motor hardware remains permanently disabled."
            );
            if (!confirmed) return;
        }
        setSavingControls(true);
        setControlNotice({ type: "", message: "" });
        try {
            const payload = { [field]: nextValue };
            if (field === "simulation_execution_enabled" && !nextValue) {
                payload.automatic_irrigation = false;
                payload.automatic_fertigation = false;
            }
            const updated = await updateSimulationAutomation(payload);
            setConfig(updated);
            setControlNotice({
                type: "success",
                message: "Simulation automation settings updated."
            });
        } catch (err) {
            setControlNotice({
                type: "error",
                message: err.message || "Unable to update automation settings."
            });
        } finally {
            setSavingControls(false);
        }
    }

    async function handleScheduleApproval(schedule, approve) {
        if (!schedule?.id || approvingId) return;
        if (approve) {
            const confirmed = window.confirm(
                `Approve ${schedule.operation} simulation schedule for ${formatDate(schedule.date)}?`
            );
            if (!confirmed) return;
        }
        setApprovingId(schedule.id);
        setControlNotice({ type: "", message: "" });
        try {
            await setScheduleApproval(schedule.id, approve);
            await loadSelectedDate(selectedDate);
        } catch (err) {
            setControlNotice({
                type: "error",
                message: err.message || "Unable to update schedule approval."
            });
        } finally {
            setApprovingId(null);
        }
    }

    return (

        <section
            className="fac"
            aria-labelledby="farm-calendar-heading"
        >

            {/* HEADER */}

            <div className="fac-header">

                <div>
                    <h2 id="farm-calendar-heading">
                        Farm Activity Calendar
                    </h2>

                    <p>
                        Banana crop lifecycle, irrigation
                        and fertigation management
                    </p>
                </div>

                <button
                    className="fac-button"
                    disabled={loading}
                    onClick={() =>
                        setRefreshKey(value => value + 1)
                    }
                >
                    {loading ? "Loading..." : "Refresh"}
                </button>

            </div>

            {error && (
                <div className="fac-error" role="alert">
                    {error}
                </div>
            )}

            {/* OPERATION MODE & SAFETY STATUS */}
            <div className="fac-mode-bar">
                <div className="fac-mode-pills">
                    <span className="fac-pill fac-pill-muted">
                        Manual Control: Available
                    </span>
                    <span className={`fac-pill ${isAutoSimActive ? "fac-pill-on" : "fac-pill-off"}`}>
                        Scheduler: {isAutoSimActive ? "Automatic Simulation Mode" : "Monitor-Only Mode"}
                    </span>
                    <span className="fac-pill fac-pill-danger">
                        Physical Operation: Disabled
                    </span>
                </div>
                <button
                    type="button"
                    className="fac-button"
                    onClick={() => setShowControls(v => !v)}
                >
                    {showControls ? "Hide Calibration & Simulation Controls" : "Calibration & Simulation Settings"}
                </button>
            </div>

            {controlNotice.message && (
                <div
                    className={controlNotice.type === "error" ? "fac-error" : "fac-success"}
                    role={controlNotice.type === "error" ? "alert" : "status"}
                >
                    {controlNotice.message}
                </div>
            )}

            {showControls && (
                <div className="fac-panel fac-controls-panel">
                    <div className="fac-panel-heading">
                        <div>
                            <h3>Simulation Scheduling &amp; Fertigation Calibration</h3>
                            <p className="fac-label">
                                Simulation-only automation settings. Physical hardware relays are permanently locked off.
                            </p>
                        </div>
                        <span className="fac-pill fac-pill-danger">Physical Hardware Locked</span>
                    </div>

                    <div className="fac-date-grid">
                        <form className="fac-calibration-form" onSubmit={handleSaveCalibration}>
                            <h4>Fertigation Tank Calibration</h4>
                            <div className="fac-kv-grid">
                                <div>
                                    <label className="fac-label" htmlFor="fac-flow-lph">
                                        Solution Flow Rate (LPH)
                                    </label>
                                    <input
                                        id="fac-flow-lph"
                                        type="number"
                                        min="0.1"
                                        step="0.1"
                                        className="fac-date-input"
                                        placeholder="e.g. 120"
                                        value={flowInput}
                                        disabled={savingControls}
                                        onChange={e => setFlowInput(e.target.value)}
                                    />
                                </div>
                                <div>
                                    <label className="fac-label" htmlFor="fac-conc-gpl">
                                        Concentration (g/L)
                                    </label>
                                    <input
                                        id="fac-conc-gpl"
                                        type="number"
                                        min="0.1"
                                        step="0.1"
                                        className="fac-date-input"
                                        placeholder="e.g. 20"
                                        value={concInput}
                                        disabled={savingControls}
                                        onChange={e => setConcInput(e.target.value)}
                                    />
                                </div>
                            </div>
                            <button
                                type="submit"
                                className="fac-save-button"
                                disabled={savingControls}
                            >
                                {savingControls ? "Saving..." : "Save Calibration & Sync"}
                            </button>
                        </form>

                        <div className="fac-automation-toggles">
                            <h4>Simulation Execution Controls</h4>
                            <label className="fac-toggle-row">
                                <span>
                                    <strong>Simulation Execution Mode</strong>
                                    <small className="fac-label">Switch between Monitor-Only and Automatic Simulation</small>
                                </span>
                                <input
                                    type="checkbox"
                                    checked={config?.simulation_execution_enabled === true}
                                    disabled={savingControls}
                                    onChange={e => handleToggleAutomation("simulation_execution_enabled", e.target.checked)}
                                />
                            </label>
                            <label className="fac-toggle-row">
                                <span>
                                    <strong>Automatic Irrigation (Relay 1 Sim)</strong>
                                    <small className="fac-label">Requires Simulation Execution Mode enabled</small>
                                </span>
                                <input
                                    type="checkbox"
                                    checked={config?.automatic_irrigation === true}
                                    disabled={savingControls || config?.simulation_execution_enabled !== true}
                                    onChange={e => handleToggleAutomation("automatic_irrigation", e.target.checked)}
                                />
                            </label>
                            <label className="fac-toggle-row">
                                <span>
                                    <strong>Automatic Fertigation (Relay 2 Sim)</strong>
                                    <small className="fac-label">Requires Simulation Mode + Tank Calibration</small>
                                </span>
                                <input
                                    type="checkbox"
                                    checked={config?.automatic_fertigation === true}
                                    disabled={savingControls || config?.simulation_execution_enabled !== true}
                                    onChange={e => handleToggleAutomation("automatic_fertigation", e.target.checked)}
                                />
                            </label>
                        </div>
                    </div>
                </div>
            )}

            {/* CROP CONFIGURATION */}

            <div className="fac-date-grid">

                <div className="fac-panel fac-planting">

    <div className="fac-panel-heading">

        <span className="fac-label">
            Planting Date
        </span>

        <button
            type="button"
            className="fac-edit-button"
            disabled={loading || savingPlanting}
            onClick={openPlantingEditor}
        >
            ✎ Edit
        </button>

    </div>

    <h3>
        {formatDate(config?.planting_date)}
    </h3>

    <span className="fac-label">
        Banana crop establishment
    </span>

</div>

                <div className="fac-panel fac-harvest">
                    <span className="fac-label">
                        Expected Harvest
                    </span>

                    <h3>
                        {formatDate(config?.harvest_date)}
                    </h3>

                    <span className="fac-label">
                        360-day crop lifecycle
                    </span>
                </div>

            </div>

		
            {plantingError && (
    <div className="fac-error" role="alert">
        {plantingError}
    </div>
)}

{plantingSuccess && (
    <div className="fac-success" role="status">
        {plantingSuccess}
    </div>
)}

{editingPlanting && (

    <div className="fac-panel fac-editor">

        <h3>Update Planting Date</h3>

        <p className="fac-label">
            Select the actual banana planting date.
            The harvest date will be calculated
            automatically after 360 days.
        </p>

        <div className="fac-date-grid">

            <div>

                <label
                    className="fac-label"
                    htmlFor="fac-planting-input"
                >
                    New Planting Date
                </label>

                <input
                    id="fac-planting-input"
                    type="date"
                    className="fac-date-input"
                    value={newPlantingDate}
                    disabled={savingPlanting}
                    onChange={event =>
                        setNewPlantingDate(event.target.value)
                    }
                />

            </div>

            <div>

                <span className="fac-label">
                    New Expected Harvest
                </span>

                <div className="fac-harvest-preview">

                    {formatDate(
                        calculateHarvestDate(newPlantingDate)
                    )}

                </div>

            </div>

        </div>

        <div className="fac-editor-notice">

            Updating the planting date will recalculate
            upcoming irrigation and fertigation schedules.
            Existing operation history will be preserved.

        </div>

        <div className="fac-editor-actions">

            <button
                className="fac-button"
                disabled={savingPlanting}
                onClick={() => setEditingPlanting(false)}
            >
                Cancel
            </button>

            <button
                className="fac-save-button"
                disabled={
                    savingPlanting ||
                    !newPlantingDate
                }
                onClick={savePlantingDate}
            >
                {savingPlanting
                    ? "Updating schedules..."
                    : "Confirm & Update"}
            </button>

        </div>

    </div>

)}



            {/* CROP LIFECYCLE */}

            <div className="fac-panel">

                <div className="fac-panel-heading">
                    <div>
                        <h3>Crop Lifecycle</h3>
                        <p className="fac-label">
                            Growth Stage: <strong>{progress?.growthStage || "Not configured"}</strong>
                        </p>
                    </div>

                    <span className="fac-status">
                        {progress?.status || "Not configured"}
                    </span>
                </div>

                <div className="fac-metrics fac-metrics-5">

                    <div>
                        <span>Crop age</span>
                        <strong>
                            {progress ? `${progress.age} days` : "—"}
                        </strong>
                    </div>

                    <div>
                        <span>Current crop month</span>
                        <strong>
                            {progress?.currentMonth != null
                                ? `Month ${progress.currentMonth} / 12`
                                : "—"}
                        </strong>
                    </div>

                    <div>
                        <span>Completed months</span>
                        <strong>
                            {progress?.completedMonths ?? "—"}
                        </strong>
                    </div>

                    <div>
                        <span>Remaining days</span>
                        <strong>
                            {progress?.remaining ?? "—"}
                        </strong>
                    </div>

                    <div>
                        <span>Growth stage</span>
                        <strong className="fac-metric-sm">
                            {progress?.growthStage || "—"}
                        </strong>
                    </div>

                </div>

                <div className="fac-progress-label">
                    <span>Lifecycle progress (360-day cycle)</span>

                    <strong>
                        {progress
                            ? `${progress.percentage.toFixed(2)}%`
                            : "—"}
                    </strong>
                </div>

                <progress
                    className="fac-progress"
                    max="100"
                    value={progress?.percentage || 0}
                    aria-label="Crop lifecycle progress"
                />

            </div>

            {/* MONTHLY CALENDAR */}

            <div className="fac-panel">

                <div className="fac-calendar-header">

                    <h3>{monthTitle}</h3>

                    <div className="fac-navigation">

                        <button
                            className="fac-button"
                            aria-label="Previous month"
                            onClick={() => changeMonth(-1)}
                        >
                            ‹
                        </button>

                        <button
                            className="fac-button"
                            onClick={goToToday}
                        >
                            Today
                        </button>

                        <button
                            className="fac-button"
                            aria-label="Next month"
                            onClick={() => changeMonth(1)}
                        >
                            ›
                        </button>

                    </div>

                </div>

                {loading && (
                    <p className="fac-label" role="status">
                        Loading calendar records...
                    </p>
                )}

                <div className="fac-calendar-grid">

                    {WEEKDAYS.map(day => (
                        <div
                            className="fac-weekday"
                            key={day}
                        >
                            {day}
                        </div>
                    ))}

                    {calendarCells.map((cell, index) => {

                        if (!cell) {
                            return (
                                <div
                                    key={`empty-${index}`}
                                    className="fac-empty"
                                />
                            );
                        }

                        const indicators =
                            cell.data?.indicators || [];

                        const isSelected =
                            cell.date === selectedDate;

                        return (

                            <button
                                key={cell.date}
                                type="button"
                                aria-pressed={isSelected}
                                aria-label={[
                                    formatDate(cell.date),
                                    ...indicators
                                ].join(", ")}
                                className={[
                                    "fac-day",
                                    cell.date === today
                                        ? "fac-today" : "",
                                    isSelected
                                        ? "fac-selected" : "",
                                    cell.date < today
                                        ? "fac-past" : ""
                                ].join(" ")}
                                onClick={() =>
                                    setSelectedDate(cell.date)
                                }
                            >

                                <span>{cell.day}</span>

                                <div className="fac-indicators">

                                    {LEGEND.filter(item =>
                                        indicators.some(value =>
                                            String(value)
                                                .toLowerCase() ===
                                            item.name.toLowerCase()
                                        )
                                    ).map(item => (

                                        <span
                                            key={item.name}
                                            className="fac-dot"
                                            title={item.name}
                                            style={{
                                                backgroundColor:
                                                    item.color
                                            }}
                                        />

                                    ))}

                                </div>

                            </button>
                        );
                    })}

                </div>

                <div className="fac-legend">

                    {LEGEND.map(item => (

                        <div key={item.name}>

                            <span
                                className="fac-dot"
                                style={{
                                    backgroundColor: item.color
                                }}
                            />

                            {item.name}

                        </div>
                    ))}

                </div>

                <p className="fac-label">
                    Past dates show recorded activities.
                    Future dates show planned operations.
                </p>

            </div>

            {/* SELECTED DATE */}

            <div className="fac-panel-heading fac-selected-header">

                <div>
                    <h3>{formatDate(selectedDate)}</h3>
                    <p className="fac-label">
                        {dateType === "Past"
                            ? "Historical farm records only"
                            : dateType === "Today"
                                ? `Live telemetry + today's schedule${lastSelectedSync ? ` · Synced ${formatTimeIST(lastSelectedSync)}` : ""}`
                                : "Planned operations and upcoming schedule"}
                    </p>
                </div>

                <div className="fac-navigation">
                    <button
                        type="button"
                        className="fac-button"
                        disabled={selectedLoading}
                        onClick={() => loadSelectedDate(selectedDate)}
                    >
                        {selectedLoading ? "Syncing..." : "Sync Date"}
                    </button>

                    <span className={`fac-status ${dateType === "Today" ? "fac-status-running" : ""}`}>
                        {dateType}
                    </span>
                </div>

            </div>

            {selectedError && (
                <div className="fac-error" role="alert">
                    Unable to load details for {formatDate(selectedDate)}: {selectedError}
                </div>
            )}

            {selectedLoading && !selectedData && (
                <div className="fac-panel" role="status">
                    <p className="fac-label">Loading pump details, daily statistics, and activity timeline for {formatDate(selectedDate)}...</p>
                </div>
            )}

            {/* PUMP DETAILS */}

            <div className="fac-date-grid">

                {/* RELAY 1: IRRIGATION PUMP CARD */}
                <div className="fac-panel fac-irrigation">

                    <div className="fac-panel-heading">
                        <div>
                            <span className="fac-label">Relay 1 · Primary Water Line</span>
                            <h3>Irrigation Pump</h3>
                        </div>

                        <span className={`fac-status ${getScheduleStatusClass(irrigationSchedule?.status)}`}>
                            {irrigationSchedule?.status || (dateType === "Past" ? "Historical Only" : irrigationPlan?.scheduled ? "Planned" : "Not Scheduled")}
                        </span>
                    </div>

                    <div className="fac-pump-badges">
                        {dateType === "Today" && (
                            <span className={`fac-pill ${irrigationStats?.live_state === "ON" ? "fac-pill-on" : irrigationStats?.live_state === "OFF" ? "fac-pill-off" : "fac-pill-muted"}`}>
                                Live: {irrigationStats?.live_state || "Unavailable"}
                            </span>
                        )}
                        <span className="fac-pill fac-pill-muted">
                            Last Recorded: {dateType === "Future" ? "—" : (irrigationStats?.last_recorded_state || "None")}
                        </span>
                        <span className="fac-pill fac-pill-muted">
                            Source: {irrigationStats?.operation_source || irrigationSchedule?.execution_source || (dateType === "Future" ? "Scheduled" : "—")}
                        </span>
                    </div>

                    <div className="fac-kv-grid">
                        <div>
                            <span>Growth Stage</span>
                            <strong>{irrigationSourcePlan?.growth_stage || "—"}</strong>
                        </div>
                        <div>
                            <span>Water / Plant</span>
                            <strong>
                                {irrigationSourcePlan?.water_per_plant != null
                                    ? `${irrigationSourcePlan.water_per_plant} L/day`
                                    : "—"}
                            </strong>
                        </div>
                        <div>
                            <span>Total Plants</span>
                            <strong>
                                {irrigationSourcePlan?.plant_count != null
                                    ? Number(irrigationSourcePlan.plant_count).toLocaleString()
                                    : (config?.plant_count != null ? Number(config.plant_count).toLocaleString() : "—")}
                            </strong>
                        </div>
                        <div>
                            <span>Total Planned Water</span>
                            <strong>
                                {irrigationSourcePlan?.total_water_litres != null
                                    ? `${Number(irrigationSourcePlan.total_water_litres).toLocaleString()} L`
                                    : "—"}
                            </strong>
                        </div>
                        <div>
                            <span>Planned Runtime</span>
                            <strong>
                                {formatMinutesAsDuration(
                                    irrigationSchedule?.planned_runtime_minutes ?? irrigationSourcePlan?.runtime_minutes
                                )}
                            </strong>
                        </div>
                        <div>
                            <span>Actual Completed Runtime</span>
                            <strong>
                                {dateType === "Future"
                                    ? "—"
                                    : formatSecondsAsDuration(irrigationStats?.completed_runtime_seconds ?? 0)}
                            </strong>
                        </div>
                        <div>
                            <span>Scheduled Window</span>
                            <strong>
                                {irrigationPlannedWindow.start
                                    ? `${formatTimeIST(irrigationPlannedWindow.start)} – ${formatTimeIST(irrigationPlannedWindow.end)}`
                                    : "—"}
                            </strong>
                        </div>
                        <div>
                            <span>Actual Start / Stop</span>
                            <strong>
                                {dateType === "Future"
                                    ? "—"
                                    : (irrigationStats?.actual_start || irrigationStats?.actual_end)
                                        ? `${formatTimeIST(irrigationStats?.actual_start)} – ${formatTimeIST(irrigationStats?.actual_end)}`
                                        : "No recorded run"}
                            </strong>
                        </div>
                    </div>

                    {!irrigationCalibrationOk && (
                        <div className="fac-warning-note">
                            Dripper flow calibration missing.
                        </div>
                    )}

                    {dateType !== "Past" && irrigationPlan && !irrigationPlan.scheduled && (
                        <p className="fac-label">{irrigationPlan.reason || "Outside active crop lifecycle."}</p>
                    )}

                    {dateType !== "Past" && irrigationSchedule && ["Scheduled", "Failed", "Emergency Stopped"].includes(irrigationSchedule.status) && (
                        <div className="fac-card-actions">
                            <span className="fac-label">
                                Simulation Approval: <strong>{irrigationSchedule.execution_approved ? "Approved" : "Not Approved"}</strong>
                            </span>
                            <button
                                type="button"
                                className="fac-button"
                                disabled={approvingId === irrigationSchedule.id}
                                onClick={() => handleScheduleApproval(irrigationSchedule, !irrigationSchedule.execution_approved)}
                            >
                                {approvingId === irrigationSchedule.id
                                    ? "Updating..."
                                    : irrigationSchedule.execution_approved
                                        ? "Revoke Approval"
                                        : irrigationSchedule.status === "Scheduled"
                                            ? "Approve Simulation"
                                            : "Re-approve Interrupted"}
                            </button>
                        </div>
                    )}

                </div>

                {/* RELAY 2: FERTIGATION PUMP CARD */}
                <div className="fac-panel fac-fertigation">

                    <div className="fac-panel-heading">
                        <div>
                            <span className="fac-label">Relay 2 · Nutrient Injection Line</span>
                            <h3>Fertigation Pump</h3>
                        </div>

                        <span className={`fac-status ${getScheduleStatusClass(fertigationSchedule?.status)}`}>
                            {fertigationSchedule?.status || (
                                dateType === "Past"
                                    ? "Historical Only"
                                    : fertigationPlan?.scheduled
                                        ? "Scheduled"
                                        : "Not Scheduled"
                            )}
                        </span>
                    </div>

                    <div className="fac-pump-badges">
                        {dateType === "Today" && (
                            <span className={`fac-pill ${fertigationStats?.live_state === "ON" ? "fac-pill-on" : fertigationStats?.live_state === "OFF" ? "fac-pill-off" : "fac-pill-muted"}`}>
                                Live: {fertigationStats?.live_state || "Unavailable"}
                            </span>
                        )}
                        <span className="fac-pill fac-pill-muted">
                            Last Recorded: {dateType === "Future" ? "—" : (fertigationStats?.last_recorded_state || "None")}
                        </span>
                        {fertigationCalibrationRequired && (
                            <span className="fac-pill fac-pill-warn">
                                Calibration Required
                            </span>
                        )}
                    </div>

                    {fertigationSourcePlan?.scheduled ? (
                        <div className="fac-fertilizer-box">
                            <span className="fac-label">Scheduled Fertilizers ({fertigationSourcePlan.growth_stage})</span>
                            <ul className="fac-fertilizer-list">
                                {(fertigationSourcePlan.fertilizers || []).map((item) => (
                                    <li key={item.name}>
                                        <strong>{item.name}</strong>
                                        <span>{item.dose_per_plant_g} g/plant · {item.total_kg} kg total</span>
                                    </li>
                                ))}
                            </ul>
                        </div>
                    ) : (
                        <div className="fac-empty-note">
                            {dateType === "Past"
                                ? "No fertigation schedule record for this past date."
                                : (fertigationPlan?.reason || "No fertigation scheduled for this date.")}
                        </div>
                    )}

                    <div className="fac-kv-grid">
                        <div>
                            <span>Total Fertilizer Quantity</span>
                            <strong>
                                {fertigationSourcePlan?.total_fertilizer_kg != null
                                    ? `${fertigationSourcePlan.total_fertilizer_kg} kg`
                                    : "—"}
                            </strong>
                        </div>
                        <div>
                            <span>Calibration Status</span>
                            <strong>
                                {config?.solution_flow_lph > 0 && config?.concentration_gpl > 0
                                    ? `${config.solution_flow_lph} LPH · ${config.concentration_gpl} g/L`
                                    : "Calibration Required"}
                            </strong>
                        </div>
                        <div>
                            <span>Planned Runtime</span>
                            <strong>
                                {fertigationCalibrationRequired
                                    ? "Calibration Required"
                                    : formatMinutesAsDuration(
                                        fertigationSchedule?.planned_runtime_minutes ?? fertigationSourcePlan?.runtime_minutes
                                    )}
                            </strong>
                        </div>
                        <div>
                            <span>Actual Recorded Runtime</span>
                            <strong>
                                {dateType === "Future"
                                    ? "—"
                                    : formatSecondsAsDuration(fertigationStats?.completed_runtime_seconds ?? 0)}
                            </strong>
                        </div>
                        <div>
                            <span>Scheduled Window</span>
                            <strong>
                                {fertigationSourcePlan?.scheduled && fertigationPlannedWindow.start
                                    ? `${formatTimeIST(fertigationPlannedWindow.start)} – ${formatTimeIST(fertigationPlannedWindow.end)}`
                                    : fertigationSourcePlan?.scheduled && config?.fertigation_start_time
                                        ? `${config.fertigation_start_time} IST (Calibration Required for end time)`
                                        : "—"}
                            </strong>
                        </div>
                        <div>
                            <span>Next Fertigation Date</span>
                            <strong>
                                {fertigationSourcePlan?.next_fertigation_date
                                    ? formatDate(fertigationSourcePlan.next_fertigation_date)
                                    : "—"}
                            </strong>
                        </div>
                    </div>

                    {dateType !== "Past" && fertigationSchedule && ["Scheduled", "Failed", "Emergency Stopped"].includes(fertigationSchedule.status) && (
                        <div className="fac-card-actions">
                            <span className="fac-label">
                                Simulation Approval: <strong>{fertigationSchedule.execution_approved ? "Approved" : "Not Approved"}</strong>
                            </span>
                            <button
                                type="button"
                                className="fac-button"
                                disabled={approvingId === fertigationSchedule.id || fertigationCalibrationRequired}
                                onClick={() => handleScheduleApproval(fertigationSchedule, !fertigationSchedule.execution_approved)}
                            >
                                {approvingId === fertigationSchedule.id
                                    ? "Updating..."
                                    : fertigationSchedule.execution_approved
                                        ? "Revoke Approval"
                                        : fertigationSchedule.status === "Scheduled"
                                            ? "Approve Simulation"
                                            : "Re-approve Interrupted"}
                            </button>
                        </div>
                    )}

                </div>

            </div>

            {/* DAILY STATISTICS */}

            <div className="fac-panel">

                <div className="fac-panel-heading">
                    <div>
                        <h3>Daily Sensor &amp; AI Statistics</h3>
                        <p className="fac-label">
                            {dateType === "Future"
                                ? "Upcoming date — actual measurements will be recorded on this date"
                                : "Recorded sensor readings, AI predictions, and actual pump runtimes"}
                        </p>
                    </div>
                    <span className="fac-status">
                        {selectedStats?.actual_data_available ? "Data Recorded" : dateType === "Future" ? "Upcoming" : "No Data"}
                    </span>
                </div>

                {dateType === "Future" ? (
                    <p className="fac-placeholder">
                        {selectedStats?.message || "Upcoming date. No actual sensor readings, AI predictions, or completed pump runtimes yet."}
                    </p>
                ) : (
                    <>
                        <div className="fac-metrics fac-metrics-5">
                            <div>
                                <span>Sensor readings</span>
                                <strong>{selectedStats?.sensor_reading_count ?? 0}</strong>
                            </div>
                            <div>
                                <span>AI predictions</span>
                                <strong>{aiSummary?.prediction_count ?? 0}</strong>
                            </div>
                            <div>
                                <span>Latest soil health</span>
                                <strong>
                                    {aiSummary?.soil_health_score != null
                                        ? `${aiSummary.soil_health_score}/100 (${aiSummary.soil_health_status})`
                                        : "—"}
                                </strong>
                            </div>
                            <div>
                                <span>Average soil health</span>
                                <strong>
                                    {aiSummary?.average_soil_health_score != null
                                        ? `${aiSummary.average_soil_health_score}/100`
                                        : "—"}
                                </strong>
                            </div>
                            <div>
                                <span>Alerts</span>
                                <strong>{selectedStats?.alert_count ?? 0}</strong>
                            </div>
                        </div>

                        <div className="fac-kv-grid fac-ai-summary">
                            <div>
                                <span>Latest AI Prediction</span>
                                <strong>
                                    {aiSummary?.latest_prediction
                                        ? `${aiSummary.latest_prediction.replaceAll("_", " ")} (${aiSummary.confidence ?? "—"}%)`
                                        : "—"}
                                </strong>
                            </div>
                            <div>
                                <span>Actual Irrigation Runtime</span>
                                <strong>{formatSecondsAsDuration(irrigationStats?.total_runtime_seconds ?? 0)}</strong>
                            </div>
                            <div>
                                <span>Actual Fertigation Runtime</span>
                                <strong>{formatSecondsAsDuration(fertigationStats?.total_runtime_seconds ?? 0)}</strong>
                            </div>
                            <div>
                                <span>AI Recommendation</span>
                                <strong>{aiSummary?.recommendation || "No AI recommendation recorded for this date."}</strong>
                            </div>
                        </div>

                        {sensorStats && selectedStats?.sensor_reading_count > 0 ? (
                            <div className="fac-table-wrap">
                                <table className="fac-table">
                                    <thead>
                                        <tr>
                                            <th>Soil Parameter</th>
                                            <th>Minimum</th>
                                            <th>Maximum</th>
                                            <th>Average</th>
                                            <th>Latest</th>
                                        </tr>
                                    </thead>
                                    <tbody>
                                        {SOIL_PARAMETERS.map((param) => {
                                            const stats = sensorStats[param.key] || {};
                                            const fmt = (val) =>
                                                val != null ? `${val} ${param.unit}` : "—";
                                            return (
                                                <tr key={param.key}>
                                                    <td><strong>{param.label}</strong></td>
                                                    <td>{fmt(stats.minimum)}</td>
                                                    <td>{fmt(stats.maximum)}</td>
                                                    <td>{fmt(stats.average)}</td>
                                                    <td>{fmt(stats.latest)}</td>
                                                </tr>
                                            );
                                        })}
                                    </tbody>
                                </table>
                            </div>
                        ) : (
                            <p className="fac-empty-note">
                                No sensor readings recorded for {formatDate(selectedDate)}.
                            </p>
                        )}
                    </>
                )}

            </div>

            {/* ACTIVITY TIMELINE */}

            <div className="fac-panel">

                <div className="fac-panel-heading">
                    <div>
                        <h3>Farm Activity Timeline</h3>
                        <p className="fac-label">
                            Chronological log of motor operations, alerts, and schedule events
                        </p>
                    </div>
                    <span className="fac-status">
                        {activities.length} {activities.length === 1 ? "event" : "events"}
                    </span>
                </div>

                {activities.length === 0 ? (
                    <p className="fac-placeholder">
                        {dateType === "Future"
                            ? "Upcoming date — scheduled operations will appear here once executed or updated."
                            : `No farm activities recorded on ${formatDate(selectedDate)}.`}
                    </p>
                ) : (
                    <ul className="fac-timeline">
                        {activities.map((activity) => (
                            <li key={activity.event_id || activity.id} className="fac-timeline-item">
                                <div className="fac-timeline-meta">
                                    <span className="fac-timeline-time">
                                        {activity.timestamp
                                            ? formatTimeIST(activity.timestamp)
                                            : `${activity.time || "—"} IST`}
                                    </span>
                                    <span className={`fac-badge ${getEventBadgeClass(activity.event_type)}`}>
                                        {activity.event_type}
                                    </span>
                                    <span className="fac-status">{activity.status || "Recorded"}</span>
                                </div>
                                <h4>{activity.title}</h4>
                                {activity.description && (
                                    <p>{activity.description}</p>
                                )}
                                <span className="fac-label">
                                    Source: {activity.source || "System"}
                                </span>
                            </li>
                        ))}
                    </ul>
                )}

            </div>

            <div className="fac-footer">
                Simulation mode · Asia/Kolkata ·
                Physical hardware operation disabled
            </div>

        </section>
    );
}

