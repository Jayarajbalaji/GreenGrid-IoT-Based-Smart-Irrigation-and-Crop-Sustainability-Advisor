
import React from 'react';
import {
  Cpu,
  Radio,
  ShieldCheck,
  Database,
  Server,
  Info,
  Activity,
  AlertCircle
} from 'lucide-react';

const styles = `
  .system-telemetry {
    width: 100%;
    padding: 24px;
    border-radius: 18px;
    background: #111c2e;
    border: 1px solid #263449;
    color: #cbd5e1;
    box-shadow: 0 4px 18px rgba(15, 23, 42, 0.08);
  }

  .system-telemetry * {
    box-sizing: border-box;
  }

  .telemetry-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 16px;
    padding-bottom: 19px;
    margin-bottom: 20px;
    border-bottom: 1px solid #29364a;
  }

  .telemetry-title {
    display: flex;
    align-items: center;
    gap: 10px;
    color: #f8fafc;
    font-size: 16px;
    font-weight: 750;
    margin: 0;
  }

  .telemetry-description {
    margin: 6px 0 0;
    font-size: 12px;
    color: #94a3b8;
  }

  .telemetry-status {
    display: flex;
    align-items: center;
    gap: 7px;
    padding: 8px 12px;
    border-radius: 9px;
    border: 1px solid #285442;
    background: rgba(16, 185, 129, 0.08);
    color: #6ee7b7;
    font-size: 11px;
    font-weight: 700;
  }

  .telemetry-status.offline {
    border-color: #67502b;
    background: rgba(245, 158, 11, 0.08);
    color: #fbbf24;
  }

  .telemetry-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 14px;
  }

  .telemetry-card {
    min-width: 0;
    min-height: 150px;
    padding: 17px;
    border-radius: 13px;
    background: #1b293c;
    border: 1px solid #304057;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    gap: 14px;
    transition: border-color 0.2s ease;
  }

  .telemetry-card:hover {
    border-color: #4a617b;
  }

  .telemetry-card-heading {
    display: flex;
    align-items: center;
    gap: 8px;
    color: #a5b4c8;
    font-size: 10px;
    font-weight: 700;
    text-transform: uppercase;
    letter-spacing: 0.65px;
  }

  .telemetry-card-value {
    font-size: 16px;
    font-weight: 750;
    color: #f8fafc;
    line-height: 1.4;
    overflow-wrap: anywhere;
  }

  .telemetry-card-description {
    margin-top: 5px;
    font-size: 11px;
    line-height: 1.5;
    color: #94a3b8;
  }

  .telemetry-green {
    color: #6ee7b7;
  }

  .telemetry-blue {
    color: #7dd3fc;
  }

  .telemetry-amber {
    color: #fbbf24;
  }

  .telemetry-purple {
    color: #c4b5fd;
  }

  .telemetry-footer {
    margin-top: 20px;
    padding-top: 16px;
    border-top: 1px solid #29364a;
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 12px;
    font-size: 11px;
    color: #94a3b8;
  }

  .telemetry-footer-info {
    display: flex;
    align-items: center;
    gap: 8px;
  }

  .telemetry-path {
    font-family: monospace;
    color: #cbd5e1;
  }

  @media (max-width: 1000px) {
    .telemetry-grid {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
  }

  @media (max-width: 550px) {
    .system-telemetry {
      padding: 18px;
    }

    .telemetry-grid {
      grid-template-columns: 1fr;
    }

    .telemetry-header {
      align-items: flex-start;
    }
  }
`;

function getMotorState(status) {
  if (
    status?.confirmed === true &&
    (status?.state === 'ON' || status?.state === 'OFF')
  ) {
    return status.state;
  }

  return null;
}

export default function SystemTelemetry({
  readings,
  motorStatus
}) {
  const state1 = getMotorState(motorStatus?.relay_1);
  const state2 = getMotorState(motorStatus?.relay_2);

  const activeCount =
    Number(state1 === 'ON') +
    Number(state2 === 'ON');

  const confirmedCount =
    Number(state1 !== null) +
    Number(state2 !== null);

  const controllerAvailable = confirmedCount === 2;

  const hasSensorData = Boolean(
    readings &&
    [
      'Moisture_Percentage',
      'Temperature_C',
      'EC_Value',
      'pH_Level',
      'Nitrogen_mg_kg',
      'Phosphorus_mg_kg',
      'Potassium_mg_kg'
    ].some((key) => readings[key] != null)
  );

  return (
    <section className="system-telemetry">
      <style>{styles}</style>

      {/* Header */}
      <div className="telemetry-header">
        <div>
          <h3 className="telemetry-title">
            <Server size={20} className="telemetry-green" />
            IoT Telemetry &amp; System Diagnostics
          </h3>

          <p className="telemetry-description">
            Sensor monitoring, Firebase connectivity
            and irrigation controller status
          </p>
        </div>

        <span
          className={`telemetry-status ${
            controllerAvailable ? '' : 'offline'
          }`}
        >
          {controllerAvailable ? (
            <ShieldCheck size={15} />
          ) : (
            <AlertCircle size={15} />
          )}

          {controllerAvailable
            ? 'Motor Status Confirmed'
            : 'Motor Status Unavailable'}
        </span>
      </div>

      {/* Diagnostic Cards */}
      <div className="telemetry-grid">

        {/* Sensor Monitoring */}
        <article className="telemetry-card">
          <div className="telemetry-card-heading">
            <Cpu size={16} className="telemetry-green" />
            Sensor Monitoring
          </div>

          <div>
            <div className="telemetry-card-value">
              {hasSensorData
                ? 'Data Available'
                : 'Awaiting Data'}
            </div>

            <p className="telemetry-card-description">
              Seven soil monitoring parameters
            </p>
          </div>
        </article>

        {/* Cloud Data */}
        <article className="telemetry-card">
          <div className="telemetry-card-heading">
            <Database size={16} className="telemetry-blue" />
            Cloud Telemetry
          </div>

          <div>
            <div className="telemetry-card-value telemetry-blue">
              Firebase RTDB
            </div>

            <p className="telemetry-card-description">
              Soil readings and irrigation status
            </p>
          </div>
        </article>

        {/* Motor Controller */}
        <article className="telemetry-card">
          <div className="telemetry-card-heading">
            <Radio size={16} className="telemetry-amber" />
            Irrigation Controller
          </div>

          <div>
            <div className="telemetry-card-value">
              {activeCount} / 2 Pumps Running
            </div>

            <p className="telemetry-card-description">
              Dual pump command and status monitoring
            </p>
          </div>
        </article>

        {/* Controller Acknowledgment */}
        <article className="telemetry-card">
          <div className="telemetry-card-heading">
            <Activity size={16} className="telemetry-purple" />
            Controller Acknowledgment
          </div>

          <div>
            <div className="telemetry-card-value">
              {confirmedCount} / 2 Confirmed
            </div>

            <p className="telemetry-card-description">
              Latest acknowledged motor states
            </p>
          </div>
        </article>
      </div>

      {/* Footer */}
      <div className="telemetry-footer">
        <div className="telemetry-footer-info">
          <Info size={15} />
          <span>
            Motor states are displayed after controller
            confirmation.
          </span>
        </div>

        <span className="telemetry-path">
          Firebase RTDB: smart_banana/
        </span>
      </div>
    </section>
  );
}
