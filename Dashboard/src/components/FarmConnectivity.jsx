
import {
    useState,
    useEffect,
    useCallback,
    useRef
} from "react";

import {
    getSystemConnectivity
} from "../services/farmCalendarApi";

import "./FarmConnectivity.css";


const CONNECTIONS = [
    {
        key: "backend",
        name: "FastAPI Backend",
        icon: "API"
    },
    {
        key: "realtime_database",
        name: "Realtime Database",
        icon: "RT"
    },
    {
        key: "firestore",
        name: "Cloud Firestore",
        icon: "DB"
    },
    {
        key: "scheduler",
        name: "Farm Scheduler",
        icon: "SC"
    },
    {
        key: "motor_controller",
        name: "Motor Controller",
        icon: "MC"
    },
    {
        key: "sensor",
        name: "Virtual ESP32",
        icon: "IoT"
    }
];


const REFRESH_INTERVAL = 10000;


export default function FarmConnectivity() {

    const [data, setData] = useState(null);

    const [loading, setLoading] = useState(true);

    const [error, setError] = useState("");

    const requestRef = useRef(null);

    const mountedRef = useRef(false);


    const refresh = useCallback(async () => {

        if (requestRef.current) {
            return;
        }

        const controller = new AbortController();

        requestRef.current = controller;

        setLoading(true);

        try {

            const result = await getSystemConnectivity({
                signal: controller.signal
            });

            if (!mountedRef.current ||
                controller.signal.aborted) {
                return;
            }

            setData(result);

            setError("");

        } catch (error) {

            if (!mountedRef.current ||
                controller.signal.aborted) {
                return;
            }

            setData(null);

            setError(
                error.message ||
                "Unable to connect to backend"
            );

        } finally {

            if (requestRef.current === controller) {

                requestRef.current = null;

                if (mountedRef.current) {
                    setLoading(false);
                }
            }
        }

    }, []);


    useEffect(() => {

        mountedRef.current = true;

        refresh();

        const interval = setInterval(
            refresh,
            REFRESH_INTERVAL
        );

        return () => {

            mountedRef.current = false;

            clearInterval(interval);

            requestRef.current?.abort();

            requestRef.current = null;
        };

    }, [refresh]);


    function getConnectionState(key) {

        if (!data) {

            if (error && key === "backend") {
                return "Unreachable";
            }

            return "Unknown";
        }

        const connection = data[key];

        if (key === "scheduler") {

            return connection?.state || "Unknown";
        }

        return connection?.online
            ? "Connected"
            : "Disconnected";
    }


    function getStatusClass(key) {

        const state = getConnectionState(key);

        if (
            state === "Connected" ||
            state === "Running"
        ) {
            return "online";
        }

        if (
            state === "Unknown" ||
            state === "Not Started"
        ) {
            return "unknown";
        }

        if (state === "Error") {
            return "warning";
        }

        return "offline";
    }


    const scheduler = data?.scheduler;

    const allConnected =
        data?.all_connected === true;


    return (

        <section className="farm-connectivity">

            <div className="fc-header">

                <div>

                    <h2>Farm System Connectivity</h2>

                    <p>
                        Live backend and device monitoring
                    </p>

                </div>

                <div className="fc-header-actions">

                    <span
                        className={
                            `fc-overall ${
                                allConnected
                                    ? "online"
                                    : "warning"
                            }`
                        }
                    >
                        <span className="fc-dot" />

                        {allConnected
                            ? "All systems connected"
                            : loading && !data
                                ? "Checking"
                                : "Attention required"}
                    </span>

                    <button
                        type="button"
                        onClick={refresh}
                        disabled={loading}
                        className="fc-refresh"
                    >
                        {loading
                            ? "Checking..."
                            : "Refresh"}
                    </button>

                </div>

            </div>


            {error && (

                <div
                    className="fc-error"
                    role="alert"
                >
                    Backend connection failed: {error}
                </div>

            )}


            <div className="fc-grid">

                {CONNECTIONS.map((item) => (

                    <div
                        key={item.key}
                        className="fc-service"
                    >

                        <div className="fc-icon">
                            {item.icon}
                        </div>

                        <div className="fc-service-info">

                            <span className="fc-name">
                                {item.name}
                            </span>

                            <span
                                className={
                                    `fc-status ${
                                        getStatusClass(
                                            item.key
                                        )
                                    }`
                                }
                            >
                                <span className="fc-dot" />

                                {getConnectionState(
                                    item.key
                                )}
                            </span>

                        </div>

                    </div>

                ))}

            </div>


            <div className="fc-scheduler">

                <div>

                    <span>Scheduler mode</span>

                    <strong>
                        {scheduler?.mode ||
                            "Unknown"}
                    </strong>

                </div>

                <div>

                    <span>Today's schedules</span>

                    <strong>
                        {scheduler?.schedule_count ??
                            "—"}
                    </strong>

                </div>

                <div>

                    <span>Heartbeat age</span>

                    <strong>
                        {scheduler?.heartbeat_age_seconds
                            != null
                            ? `${scheduler.heartbeat_age_seconds}s`
                            : "—"}
                    </strong>

                </div>

                <div>

                    <span>Automatic execution</span>

                    <strong>
                        {scheduler?.automatic_execution === true
                            ? "Enabled (Simulation)"
                            : scheduler?.automatic_execution === false
                                ? "Disabled"
                                : "Unknown"}
                    </strong>

                </div>

            </div>


            {scheduler?.decisions?.length > 0 && (

                <div className="fc-decisions">

                    <h3>Scheduler decisions</h3>

                    {scheduler.decisions.map(
                        (decision) => (

                            <div
                                className="fc-decision"
                                key={decision.schedule_id}
                            >

                                <strong>
                                    {decision.operation}
                                </strong>

                                <span>
                                    {decision.state}
                                </span>

                                <small>
                                    {decision.reason}
                                </small>

                            </div>

                        )
                    )}

                </div>

            )}


            <div className="fc-footer">

                <span>
                    Auto-refresh every 10 seconds
                </span>

                <span>
                    Last checked: {
                        data?.checked_at
                            ? new Date(
                                data.checked_at
                            ).toLocaleTimeString(
                                "en-IN",
                                {
                                    timeZone:
                                        "Asia/Kolkata"
                                }
                            )
                            : "Not available"
                    }
                </span>

            </div>

        </section>
    );
}
