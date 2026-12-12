
const API_BASE_URL = (
    import.meta.env.VITE_API_BASE_URL ||
    "http://127.0.0.1:8000"
).replace(/\/+$/, "");

const API_KEY = (import.meta.env.VITE_API_KEY || "").trim();

const BASE_URL = `${API_BASE_URL}/api/farm-calendar`;


// ==========================================
// COMMON API REQUEST
// ==========================================

async function apiRequest(
    endpoint,
    options = {}
) {

    const {
        timeout = 15000,
        signal,
        ...fetchOptions
    } = options;

    const controller = new AbortController();

    const abortRequest = () => controller.abort();

    if (signal?.aborted) {
        controller.abort();
    }

    signal?.addEventListener(
        "abort",
        abortRequest,
        { once: true }
    );

    const timer = setTimeout(
        () => controller.abort(),
        timeout
    );

    try {

        const response = await fetch(
            `${BASE_URL}${endpoint}`,
            {
                ...fetchOptions,

                headers: {
                    Accept: "application/json",
                    ...(API_KEY ? { "X-API-Key": API_KEY } : {}),
                    ...(fetchOptions.body
                        ? {
                            "Content-Type":
                                "application/json"
                        }
                        : {}),
                    ...fetchOptions.headers
                },

                signal: controller.signal
            }
        );

        if (!response.ok) {

            const errorData = await response
                .json()
                .catch(() => null);

            throw new Error(
                typeof errorData?.detail === "string"
                    ? errorData.detail
                    : `API error: ${response.status}`
            );
        }

        return await response.json();

    } catch (error) {

        if (error.name === "AbortError") {

            throw new Error(
                "Request cancelled or timed out"
            );
        }

        throw error;

    } finally {

        clearTimeout(timer);

        signal?.removeEventListener(
            "abort",
            abortRequest
        );
    }
}


// ==========================================
// CROP CONFIGURATION
// ==========================================

export function getCropConfig(options = {}) {

    return apiRequest("/config", options);
}


export function updatePlantingDate(
    plantingDate,
    confirmed = true
) {

    return apiRequest("/planting-date", {

        method: "PUT",

        timeout: 180000,

        body: JSON.stringify({
            planting_date: plantingDate,
            confirmed
        })
    });
}


export function updateCalibration(
    solutionFlowLph,
    concentrationGpl
) {
    return apiRequest("/calibration", {
        method: "PUT",
        timeout: 180000,
        body: JSON.stringify({
            solution_flow_lph: solutionFlowLph,
            concentration_gpl: concentrationGpl
        })
    });
}


export function updateSimulationAutomation(settings) {
    return apiRequest("/automation", {
        method: "PUT",
        body: JSON.stringify({
            ...settings,
            physical_operation_enabled: false
        })
    });
}


export function setScheduleApproval(scheduleId, approved = true) {
    return apiRequest(
        `/schedules/${encodeURIComponent(scheduleId)}/approve`,
        {
            method: "POST",
            body: JSON.stringify({ approved: Boolean(approved) })
        }
    );
}


// ==========================================
// MONTHLY CALENDAR
// ==========================================

export function getMonthlyCalendar(
    year,
    month,
    options = {}
) {

    const params = new URLSearchParams({
        year: String(year),
        month: String(month)
    });

    return apiRequest(
        `/monthly?${params}`,
        options
    );
}


// ==========================================
// DAILY CALENDAR
// ==========================================

export function getDailyCalendar(
    date,
    options = {}
) {

    return apiRequest(
        `/daily/${encodeURIComponent(date)}`,
        options
    );
}


// ==========================================
// DAILY STATISTICS
// ==========================================

export function getDailyStatistics(
    date,
    options = {}
) {

    return apiRequest(
        `/statistics/${encodeURIComponent(date)}`,
        options
    );
}


// ==========================================
// DAILY SAVED SCHEDULES
// ==========================================

export function getDailySchedules(
    date,
    options = {}
) {

    return apiRequest(
        `/schedules/daily/${encodeURIComponent(date)}`,
        options
    );
}


// ==========================================
// MONTHLY SAVED SCHEDULES
// ==========================================

export function getMonthlySchedules(
    year,
    month,
    options = {}
) {

    const params = new URLSearchParams({
        year: String(year),
        month: String(month)
    });

    return apiRequest(
        `/schedules/monthly?${params}`,
        options
    );
}


// ==========================================
// REFRESH SCHEDULES
// ==========================================

export function refreshSchedules() {

    return apiRequest(
        "/schedules/refresh",
        {
            method: "POST",
            timeout: 180000
        }
    );
}


// ==========================================
// SCHEDULER STATUS
// ==========================================

export function getSchedulerStatus(
    options = {}
) {

    return apiRequest(
        "/scheduler/status",
        options
    );
}


// ==========================================
// SYSTEM CONNECTIVITY
// ==========================================

export function getSystemConnectivity(
    options = {}
) {

    return apiRequest(
        "/connectivity",
        options
    );
}


// ==========================================
// COMPLETE SELECTED DATE DATA
// ==========================================

export async function getSelectedDateData(
    date,
    options = {}
) {

    const [
        calendar,
        statistics,
        schedules
    ] = await Promise.all([

        getDailyCalendar(date, options),

        getDailyStatistics(date, options),

        getDailySchedules(date, options)

    ]);

    return {
        date,
        calendar,
        statistics,
        schedules
    };
}


export { API_BASE_URL };
