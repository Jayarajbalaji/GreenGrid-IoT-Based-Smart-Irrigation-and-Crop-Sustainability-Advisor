
import React from 'react';
import {
  Sprout,
  RefreshCw,
  Wifi,
  WifiOff,
  Clock,
  Leaf
} from 'lucide-react';

const headerStyles = `
  .farm-header {
    position: sticky;
    top: 0;
    z-index: 40;
    width: 100%;
    background: rgba(255, 255, 255, 0.96);
    border-bottom: 1px solid #e4ebe6;
    backdrop-filter: blur(18px);
    -webkit-backdrop-filter: blur(18px);
    box-shadow: 0 3px 18px rgba(22, 58, 39, 0.045);
  }

  .farm-header * {
    box-sizing: border-box;
  }

  .farm-header-inner {
    max-width: 1280px;
    margin: 0 auto;
    padding: 16px 24px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 24px;
  }

  .farm-brand {
    display: flex;
    align-items: center;
    gap: 14px;
    min-width: 0;
    flex: 1;
  }

  .farm-logo {
    width: 52px;
    height: 52px;
    flex-shrink: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    position: relative;
    color: white;
    background: linear-gradient(145deg, #1f9b63, #11683f);
    border-radius: 16px;
    box-shadow: 0 5px 14px rgba(31, 155, 99, 0.2);
  }

  .farm-logo-leaf {
    position: absolute;
    right: 6px;
    top: 7px;
    opacity: 0.5;
  }

  .farm-brand-content {
    min-width: 0;
  }

  .farm-title-row {
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 10px;
  }

  .farm-title {
    margin: 0;
    font-size: 22px;
    font-weight: 800;
    line-height: 1.25;
    letter-spacing: -0.65px;
    color: #172c23;
  }

  .farm-version {
    display: inline-flex;
    align-items: center;
    padding: 5px 9px;
    border-radius: 7px;
    background: #eaf6ee;
    border: 1px solid #d2eada;
    color: #26794a;
    font-size: 10px;
    font-weight: 750;
    letter-spacing: 0.25px;
    white-space: nowrap;
  }

  .farm-subtitle {
    margin: 5px 0 0;
    color: #79877f;
    font-size: 12px;
    font-weight: 450;
    line-height: 1.5;
  }

  .farm-header-actions {
    display: flex;
    align-items: center;
    justify-content: flex-end;
    flex-shrink: 0;
    gap: 10px;
  }

  .farm-status-card,
  .farm-time-card {
    height: 43px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 9px;
    padding: 0 14px;
    border-radius: 11px;
    font-size: 12px;
    white-space: nowrap;
  }

  .farm-status-card {
    font-weight: 650;
    border: 1px solid #d7ebe0;
    background: #f0faf4;
    color: #247749;
  }

  .farm-status-card.offline {
    background: #fff9eb;
    border-color: #f3e4be;
    color: #a46b17;
  }

  .farm-status-dot {
    width: 7px;
    height: 7px;
    flex-shrink: 0;
    border-radius: 50%;
    background: #28a564;
    box-shadow: 0 0 0 3px rgba(40, 165, 100, 0.11);
  }

  .farm-status-card.offline .farm-status-dot {
    background: #d99a27;
    box-shadow: 0 0 0 3px rgba(217, 154, 39, 0.1);
  }

  .farm-time-card {
    border: 1px solid #e7ece8;
    background: #f8faf9;
    color: #7d8a82;
  }

  .farm-time-label {
    font-weight: 450;
  }

  .farm-time-value {
    color: #344a3d;
    font-weight: 700;
    font-variant-numeric: tabular-nums;
  }

  .farm-refresh-btn {
    width: 43px;
    height: 43px;
    display: inline-flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
    background: white;
    color: #536a5c;
    border: 1px solid #e0e9e3;
    border-radius: 11px;
    cursor: pointer;
    transition:
      background 0.2s ease,
      color 0.2s ease,
      border-color 0.2s ease,
      transform 0.2s ease,
      box-shadow 0.2s ease;
  }

  .farm-refresh-btn:hover:not(:disabled) {
    background: #effaf3;
    color: #16824e;
    border-color: #a8d9ba;
    box-shadow: 0 3px 9px rgba(25, 130, 78, 0.08);
  }

  .farm-refresh-btn:active:not(:disabled) {
    transform: scale(0.95);
  }

  .farm-refresh-btn:disabled {
    opacity: 0.5;
    cursor: not-allowed;
  }

  .farm-refresh-btn:focus-visible {
    outline: 3px solid #a5dabc;
    outline-offset: 3px;
  }

  .farm-refresh-icon.spinning {
    animation: farm-spin 0.9s linear infinite;
  }

  @keyframes farm-spin {
    to {
      transform: rotate(360deg);
    }
  }

  @media (max-width: 900px) {
    .farm-header-inner {
      flex-wrap: wrap;
      gap: 15px;
    }

    .farm-brand {
      flex-basis: 100%;
    }

    .farm-header-actions {
      width: 100%;
      justify-content: flex-start;
      flex-wrap: wrap;
    }
  }

  @media (max-width: 520px) {
    .farm-header-inner {
      padding: 13px 16px;
      gap: 14px;
    }

    .farm-logo {
      width: 45px;
      height: 45px;
      border-radius: 13px;
    }

    .farm-title {
      font-size: 19px;
    }

    .farm-subtitle {
      font-size: 11px;
    }

    .farm-header-actions {
      gap: 8px;
    }

    .farm-status-card,
    .farm-time-card {
      height: 39px;
      padding: 0 10px;
      font-size: 11px;
    }

    .farm-refresh-btn {
      width: 39px;
      height: 39px;
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .farm-refresh-icon.spinning {
      animation: none;
    }

    .farm-refresh-btn {
      transition: none;
    }
  }
`;

export default function Header({
  lastUpdated,
  isRefreshing,
  onRefresh,
  isConnected
}) {
  const parsedDate = lastUpdated
    ? new Date(lastUpdated)
    : null;

  const formattedTime =
    parsedDate && !Number.isNaN(parsedDate.getTime())
      ? parsedDate.toLocaleTimeString('en-IN', {
          hour: '2-digit',
          minute: '2-digit',
          second: '2-digit'
        })
      : 'Waiting for data';

  return (
    <header className="farm-header">
      <style>{headerStyles}</style>

      <div className="farm-header-inner">

        {/* Brand Section */}
        <div className="farm-brand">
          <div className="farm-logo">
            <Sprout size={28} strokeWidth={2.2} />
            <Leaf
              size={11}
              className="farm-logo-leaf"
            />
          </div>

          <div className="farm-brand-content">
            <div className="farm-title-row">
              <h1 className="farm-title">
                UzhavanAI
              </h1>

              <span className="farm-version">
                DUAL RELAY v2.0
              </span>
            </div>

            <p className="farm-subtitle">
              Precision Agronomy &amp; Smart Irrigation Platform
            </p>
          </div>
        </div>

        {/* Connection and Controls */}
        <div className="farm-header-actions">

          {/* Firebase Connection */}
          <div
            className={`farm-status-card ${
              isConnected ? '' : 'offline'
            }`}
            title={
              isConnected
                ? 'Firebase Realtime Database connected'
                : 'Firebase connection unavailable'
            }
            role="status"
          >
            {isConnected ? (
              <Wifi size={16} strokeWidth={2.1} />
            ) : (
              <WifiOff size={16} strokeWidth={2.1} />
            )}

            <span>
              {isConnected
                ? 'Firebase Connected'
                : 'Disconnected'}
            </span>

            <span className="farm-status-dot" />
          </div>

          {/* Last Update */}
          <div
            className="farm-time-card"
            title={`Last updated: ${formattedTime}`}
          >
            <Clock size={15} />

            <span className="farm-time-label">
              Updated
            </span>

            <span className="farm-time-value">
              {formattedTime}
            </span>
          </div>

          {/* Refresh Control */}
          <button
            type="button"
            className="farm-refresh-btn"
            onClick={onRefresh}
            disabled={isRefreshing}
            title={
              isRefreshing
                ? 'Refreshing data'
                : 'Refresh telemetry'
            }
            aria-label={
              isRefreshing
                ? 'Refreshing telemetry'
                : 'Refresh telemetry'
            }
          >
            <RefreshCw
              size={17}
              strokeWidth={2}
              className={`farm-refresh-icon ${
                isRefreshing ? 'spinning' : ''
              }`}
            />
          </button>

        </div>
      </div>
    </header>
  );
}
