
import React, {
  useState,
  useEffect,
  useCallback
} from 'react';
import CropMonitoringAnalytics from './components/CropMonitoringAnalytics';
import Header from './components/Header';
import SoilHealthCard from './components/SoilHealthCard';
import SensorParametersGrid from './components/SensorParametersGrid';
import MotorControlSection from './components/MotorControlSection';
import SensorCharts from './components/SensorCharts';
import SystemTelemetry from './components/SystemTelemetry';
import NotificationToast from './components/NotificationToast';
import PredictionHistory from './components/PredictionHistory';
import FarmConnectivity from "./components/FarmConnectivity";
import FarmActivityCalendar from "./components/FarmActivityCalendar";
import {
  subscribeToLatestReadings,
  subscribeToSensorHistory,
  subscribeToMotorStatus,
  subscribeToPredictionHistory
} from './firebase';


export default function App() {

  const [sensorLatest, setSensorLatest] = useState(null);

  const [sensorHistory, setSensorHistory] = useState([]);

  const [predictionHistory, setPredictionHistory] = useState([]);

  const [motorStatus, setMotorStatus] = useState(null);

  const [notification, setNotification] = useState(null);

  const [isRefreshing, setIsRefreshing] = useState(false);

  const [isConnected, setIsConnected] = useState(true);

  const [lastUpdated, setLastUpdated] = useState(
    () => new Date().toISOString()
  );


  // ==========================================
  // REAL-TIME FIREBASE SUBSCRIPTIONS
  // ==========================================

  useEffect(() => {

    // 1. Latest sensor readings
    const unsubLatest = subscribeToLatestReadings((data) => {

      if (data) {
        setSensorLatest(data);

        setLastUpdated(
          data.timestamp || new Date().toISOString()
        );

        setIsConnected(true);
      }

    });


    // 2. Historical sensor readings
    const unsubHistory = subscribeToSensorHistory((history) => {

      if (history) {
        setSensorHistory(history);
      }

    });


    // 3. Dual motor status
    const unsubMotor = subscribeToMotorStatus((status) => {

      if (status) {
        setMotorStatus(status);
      }

    });


    // 4. AI prediction history
    const unsubPredictionHistory = subscribeToPredictionHistory(
      (records) => {
        setPredictionHistory(records || []);
      }
    );


    // Cleanup subscriptions
    return () => {

      unsubLatest?.();

      unsubHistory?.();

      unsubMotor?.();

      unsubPredictionHistory?.();

    };

  }, []);


  // ==========================================
  // MANUAL REFRESH
  // ==========================================

  const handleRefresh = useCallback(() => {

    setIsRefreshing(true);

    setLastUpdated(new Date().toISOString());

    setNotification({
      type: 'info',
      title: 'Telemetry Refreshed',
      message: 'Synchronized latest sensor readings and motor control states.'
    });

    setTimeout(() => {
      setIsRefreshing(false);
    }, 600);

  }, []);


  // ==========================================
  // DASHBOARD UI
  // ==========================================

  return (

    <div className="min-h-screen bg-slate-50 text-slate-800 font-sans flex flex-col antialiased selection:bg-emerald-500 selection:text-white">


      {/* HEADER */}

      <Header
        lastUpdated={lastUpdated}
        isRefreshing={isRefreshing}
        onRefresh={handleRefresh}
        isConnected={isConnected}
      />


      {/* MAIN DASHBOARD */}

      <main className="flex-1 max-w-7xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-8 space-y-8">


        {/* SECTION 1: SOIL HEALTH AND AI DIAGNOSIS */}

        <section aria-labelledby="soil-health-heading">

          <SoilHealthCard readings={sensorLatest} />

        </section>


        {/* SECTION 2: SENSOR PARAMETERS */}

        <section aria-labelledby="sensor-parameters-heading">

          <SensorParametersGrid readings={sensorLatest} />

        </section>
        <FarmConnectivity />

        {/* SECTION 3: DUAL MOTOR CONTROL */}

        <section aria-labelledby="motor-control-heading">

          <MotorControlSection
            motorStatus={motorStatus}
            onNotify={setNotification}
          />

        </section>
	{/* FARM ACTIVITY CALENDAR */}

	<FarmActivityCalendar />


        {/* SECTION 4: SENSOR HISTORY CHARTS */}

        <section aria-labelledby="historical-charts-heading">

          <SensorCharts historyData={sensorHistory} />

        </section>

 
        {/* SECTION 5: AI PREDICTION HISTORY */}

        <section aria-labelledby="prediction-history-heading">

          <PredictionHistory predictions={predictionHistory} />

        </section>

        <section aria-labelledby="crop-analytics-heading">
          <CropMonitoringAnalytics predictions={predictionHistory} />
        </section>


        {/* SECTION 6: SYSTEM TELEMETRY */}

        <section aria-labelledby="system-diagnostics-heading">

          <SystemTelemetry
            readings={sensorLatest}
            motorStatus={motorStatus}
          />

        </section>


      </main>


      {/* NOTIFICATION */}

      <NotificationToast
        notification={notification}
        onDismiss={() => setNotification(null)}
      />


      {/* FOOTER */}

      <footer className="border-t border-slate-200 bg-white py-6 mt-12 text-center text-xs text-slate-400">

        <div className="max-w-7xl mx-auto px-4 flex flex-col sm:flex-row items-center justify-between gap-2">

          <span>
            UzhavanAI - Smart Agriculture Platform for Cultivation
          </span>

          <span className="font-mono text-slate-500">
            Smart Agriculture Platform • Firebase RTDB
          </span>

        </div>

      </footer>

    </div>

  );

}
