
import React from 'react';
import {
  Activity,
  Brain,
  CheckCircle2,
  AlertTriangle,
  Lightbulb,
  Sparkles,
  Leaf,
  ShieldCheck,
  TrendingUp
} from 'lucide-react';

import {
  calculateSoilHealth,
  RECOMMENDATIONS_BY_ISSUE
} from '../utils/soilHealth';

/* ==========================================
   COMPONENT STYLES
========================================== */

const styles = `
  .soil-health-section {
    width: 100%;
    font-family: inherit;
  }

  .soil-health-section * {
    box-sizing: border-box;
  }

  .soil-health-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 18px;
    align-items: stretch;
  }

  .soil-card {
    background: #ffffff;
    border: 1px solid #e6ece8;
    border-radius: 18px;
    box-shadow: 0 3px 14px rgba(24, 57, 39, 0.035);
    padding: 22px;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    min-width: 0;
    min-height: 330px;
    transition:
      border-color 0.2s ease,
      box-shadow 0.2s ease,
      transform 0.2s ease;
  }

  .soil-card:hover {
    border-color: #d0e3d6;
    box-shadow: 0 7px 22px rgba(24, 57, 39, 0.07);
    transform: translateY(-2px);
  }

  .soil-card-top {
    min-width: 0;
  }

  .soil-card-heading {
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 10px;
    margin-bottom: 22px;
  }

  .soil-card-title {
    display: flex;
    align-items: center;
    gap: 9px;
    min-width: 0;
    color: #263c30;
    font-size: 14px;
    font-weight: 750;
  }

  .soil-icon-box {
    width: 34px;
    height: 34px;
    border-radius: 10px;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-shrink: 0;
  }

  .soil-icon-green {
    background: #e9f7ef;
    color: #21935a;
  }

  .soil-icon-indigo {
    background: #eef0ff;
    color: #6366f1;
  }

  .soil-icon-amber {
    background: #fff5df;
    color: #d99522;
  }

  .soil-badge {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    gap: 5px;
    padding: 6px 10px;
    border-radius: 8px;
    font-size: 10px;
    font-weight: 750;
    white-space: nowrap;
    border: 1px solid transparent;
  }

  .soil-badge-emerald {
    background: #eaf8ef;
    color: #21834b;
    border-color: #d3ebdb;
  }

  .soil-badge-green {
    background: #ecf9ee;
    color: #27823b;
    border-color: #d7eddb;
  }

  .soil-badge-amber {
    background: #fff7e6;
    color: #a96c14;
    border-color: #f4e3bd;
  }

  .soil-badge-red {
    background: #fff0ef;
    color: #c44343;
    border-color: #f5d5d3;
  }

  .soil-badge-indigo {
    background: #f0f0ff;
    color: #5858bb;
    border-color: #dedfff;
  }

  /* Soil Health Gauge */

  .soil-gauge-layout {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 20px;
    padding: 12px 0 18px;
  }

  .soil-gauge {
    width: 138px;
    height: 138px;
    position: relative;
    flex-shrink: 0;
  }

  .soil-gauge svg {
    width: 100%;
    height: 100%;
    transform: rotate(-90deg);
  }

  .soil-gauge-value {
    position: absolute;
    inset: 0;
    display: flex;
    align-items: center;
    justify-content: center;
    flex-direction: column;
  }

  .soil-gauge-number {
    color: #203b2b;
    font-size: 35px;
    line-height: 1;
    font-weight: 800;
    letter-spacing: -1px;
  }

  .soil-gauge-total {
    color: #9ca9a0;
    font-size: 11px;
    margin-top: 5px;
    font-weight: 600;
  }

  .soil-gauge-details {
    flex: 1;
    min-width: 0;
  }

  .soil-gauge-details h4 {
    margin: 0 0 7px;
    font-size: 13px;
    font-weight: 750;
    color: #304839;
  }

  .soil-gauge-details p {
    margin: 0;
    font-size: 11px;
    color: #849188;
    line-height: 1.8;
  }

  .soil-target {
    margin-top: 12px;
    display: flex;
    align-items: center;
    gap: 5px;
    color: #218e54;
    font-size: 11px;
    font-weight: 700;
  }

  /* AI Prediction */

  .soil-prediction-box {
    padding: 19px;
    background: #f8fafc;
    border: 1px solid #edf0f3;
    border-radius: 13px;
    margin-bottom: 20px;
  }

  .soil-eyebrow {
    font-size: 10px;
    text-transform: uppercase;
    letter-spacing: 0.8px;
    font-weight: 750;
    color: #8a96a0;
    margin-bottom: 9px;
  }

  .soil-prediction-name {
    color: #27364b;
    font-size: 21px;
    font-weight: 800;
    line-height: 1.35;
    overflow-wrap: anywhere;
  }

  .soil-prediction-subtitle {
    color: #91a0a8;
    font-size: 11px;
    margin-top: 7px;
  }

  .soil-confidence-header {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 10px;
    font-size: 12px;
    margin-bottom: 10px;
  }

  .soil-confidence-header span:first-child {
    color: #7e8b97;
    font-weight: 500;
  }

  .soil-confidence-header strong {
    color: #5957cb;
    font-size: 13px;
    font-weight: 800;
  }

  .soil-confidence-track {
    width: 100%;
    height: 9px;
    border-radius: 20px;
    overflow: hidden;
    background: #edf0f7;
  }

  .soil-confidence-fill {
    height: 100%;
    background: linear-gradient(90deg, #7774ec, #5655c9);
    border-radius: inherit;
    transition: width 0.7s ease;
  }

  /* Recommendations */

  .soil-recommendation-main {
    display: flex;
    align-items: flex-start;
    gap: 11px;
    padding: 16px;
    background: #effaf3;
    border: 1px solid #d9eee1;
    border-radius: 12px;
    margin-bottom: 14px;
  }

  .soil-recommendation-main-icon {
    color: #299c5e;
    flex-shrink: 0;
    margin-top: 2px;
  }

  .soil-recommendation-main strong {
    display: block;
    color: #287447;
    font-size: 12px;
    font-weight: 800;
    margin-bottom: 6px;
  }

  .soil-recommendation-main p {
    color: #436b50;
    font-size: 12px;
    line-height: 1.75;
    margin: 0;
    overflow-wrap: anywhere;
  }

  .soil-alerts {
    display: flex;
    flex-direction: column;
    gap: 9px;
    max-height: 115px;
    overflow-y: auto;
  }

  .soil-alert {
    display: flex;
    align-items: flex-start;
    gap: 8px;
    color: #65756b;
    font-size: 11px;
    line-height: 1.65;
  }

  .soil-alert svg {
    color: #e3a23c;
    flex-shrink: 0;
    margin-top: 2px;
  }

  /* Shared Footer */

  .soil-card-footer {
    margin-top: 22px;
    padding-top: 14px;
    border-top: 1px solid #edf1ed;
    display: flex;
    align-items: center;
    justify-content: space-between;
    flex-wrap: wrap;
    gap: 8px;
    font-size: 10px;
    color: #97a39b;
    line-height: 1.5;
  }

  .soil-card-footer strong {
    color: #65776a;
    font-weight: 700;
  }

  /* Responsive */

  @media (max-width: 1100px) {
    .soil-health-grid {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }

    .soil-card:last-child {
      grid-column: 1 / -1;
      min-height: 250px;
    }
  }

  @media (max-width: 700px) {
    .soil-health-grid {
      grid-template-columns: 1fr;
      gap: 14px;
    }

    .soil-card,
    .soil-card:last-child {
      grid-column: auto;
      min-height: auto;
      padding: 19px;
    }

    .soil-gauge-layout {
      justify-content: flex-start;
    }
  }

  @media (max-width: 380px) {
    .soil-gauge {
      width: 112px;
      height: 112px;
    }

    .soil-gauge-layout {
      gap: 12px;
    }

    .soil-prediction-name {
      font-size: 18px;
    }
  }

  @media (prefers-reduced-motion: reduce) {
    .soil-card,
    .soil-confidence-fill {
      transition: none;
    }

    .soil-card:hover {
      transform: none;
    }
  }
`;

/* ==========================================
   HELPER FUNCTIONS
========================================== */

function getScoreStyle(score) {
  if (score >= 85) {
    return {
      stroke: '#10b981',
      badge: 'soil-badge-emerald'
    };
  }

  if (score >= 70) {
    return {
      stroke: '#22c55e',
      badge: 'soil-badge-green'
    };
  }

  if (score >= 50) {
    return {
      stroke: '#f59e0b',
      badge: 'soil-badge-amber'
    };
  }

  return {
    stroke: '#ef4444',
    badge: 'soil-badge-red'
  };
}

function formatCondition(value) {
  if (!value) return 'Awaiting Prediction';

  return String(value).replace(/_/g, ' ');
}

/* ==========================================
   MAIN COMPONENT
========================================== */

export default function SoilHealthCard({ readings }) {
  const healthData = calculateSoilHealth(readings || {});

  const {
    overallScore,
    status,
    recommendations
  } = healthData;

  // AI prediction data
  const predictedIssue =
    readings?.predicted_issue ||
    readings?.prediction ||
    null;

  const hasPrediction = Boolean(predictedIssue);

  // Use the confidence provided by the backend
  const rawConfidence =
    readings?.model_probability ??
    readings?.confidence;

  const parsedConfidence = Number(rawConfidence);

  const confidence =
    hasPrediction &&
    rawConfidence !== null &&
    rawConfidence !== undefined &&
    rawConfidence !== '' &&
    Number.isFinite(parsedConfidence)
      ? Math.min(100, Math.max(0, parsedConfidence))
      : null;

  // Recommendations
  const aiRecommendation =
    readings?.recommendation ||
    (hasPrediction
      ? RECOMMENDATIONS_BY_ISSUE[predictedIssue]
      : null) ||
    'Continue monitoring soil conditions for updated recommendations.';

  // Score
  const safeScore = Math.min(
    100,
    Math.max(0, Number(overallScore) || 0)
  );

  const scoreStyle = getScoreStyle(safeScore);

  // Circular gauge
  const radius = 48;
  const circumference = 2 * Math.PI * radius;

  const strokeDashoffset =
    circumference - (safeScore / 100) * circumference;

  return (
    <section className="soil-health-section">
      <style>{styles}</style>

      <div className="soil-health-grid">

        {/* =================================
            CARD 1: SOIL HEALTH SCORE
        ================================= */}

        <article className="soil-card">
          <div className="soil-card-top">

            <div className="soil-card-heading">
              <div className="soil-card-title">
                <span className="soil-icon-box soil-icon-green">
                  <Activity size={19} />
                </span>
                Soil Health Score
              </div>

              <span
                className={`soil-badge ${scoreStyle.badge}`}
              >
                {status || 'Unknown'}
              </span>
            </div>

            <div className="soil-gauge-layout">

              <div
                className="soil-gauge"
                role="img"
                aria-label={`Soil health score: ${safeScore} out of 100`}
              >
                <svg viewBox="0 0 120 120">
                  <circle
                    cx="60"
                    cy="60"
                    r={radius}
                    stroke="#edf2ee"
                    strokeWidth="10"
                    fill="none"
                  />

                  <circle
                    cx="60"
                    cy="60"
                    r={radius}
                    stroke={scoreStyle.stroke}
                    strokeWidth="10"
                    fill="none"
                    strokeLinecap="round"
                    strokeDasharray={circumference}
                    strokeDashoffset={strokeDashoffset}
                    style={{
                      transition:
                        'stroke-dashoffset 0.8s ease-in-out'
                    }}
                  />
                </svg>

                <div className="soil-gauge-value">
                  <span className="soil-gauge-number">
                    {Math.round(safeScore)}
                  </span>

                  <span className="soil-gauge-total">
                    OUT OF 100
                  </span>
                </div>
              </div>

              <div className="soil-gauge-details">
                <h4>7-Parameter Analysis</h4>

                <p>
                  Moisture, Temperature, EC, pH,
                  Nitrogen, Phosphorus and Potassium.
                </p>

                <div className="soil-target">
                  <TrendingUp size={13} />
                  Target Score: ≥ 85
                </div>
              </div>
            </div>

          </div>

          <div className="soil-card-footer">
            <span>Engine: Agronomic Rule Evaluation</span>
            <strong>Health Monitoring</strong>
          </div>
        </article>

        {/* =================================
            CARD 2: AI SOIL DIAGNOSIS
        ================================= */}

        <article className="soil-card">
          <div className="soil-card-top">

            <div className="soil-card-heading">
              <div className="soil-card-title">
                <span className="soil-icon-box soil-icon-indigo">
                  <Brain size={19} />
                </span>
                AI Soil Diagnosis
              </div>

              <span className="soil-badge soil-badge-indigo">
                <Sparkles size={12} />
                Random Forest
              </span>
            </div>

            <div className="soil-prediction-box">
              <div className="soil-eyebrow">
                Predicted Condition
              </div>

              <div className="soil-prediction-name">
                {formatCondition(predictedIssue)}
              </div>

              <div className="soil-prediction-subtitle">
                {hasPrediction
                  ? 'Latest AI model classification'
                  : 'Waiting for AI prediction data'}
              </div>
            </div>

            <div>
              <div className="soil-confidence-header">
                <span>Model Confidence</span>

                <strong>
                  {confidence !== null
                    ? `${confidence.toFixed(2)}%`
                    : '—'}
                </strong>
              </div>

              <div
                className="soil-confidence-track"
                role="progressbar"
                aria-label="AI model confidence"
                aria-valuemin={0}
                aria-valuemax={100}
                aria-valuenow={
                  confidence !== null
                    ? confidence
                    : undefined
                }
              >
                <div
                  className="soil-confidence-fill"
                  style={{
                    width: `${confidence ?? 0}%`
                  }}
                />
              </div>
            </div>

          </div>

          <div className="soil-card-footer">
            <span>AI-Powered Soil Condition Analysis</span>
            <strong>Random Forest Model</strong>
          </div>
        </article>

        {/* =================================
            CARD 3: FARMING RECOMMENDATIONS
        ================================= */}

        <article className="soil-card">
          <div className="soil-card-top">

            <div className="soil-card-heading">
              <div className="soil-card-title">
                <span className="soil-icon-box soil-icon-amber">
                  <Lightbulb size={19} />
                </span>
                Farming Recommendations
              </div>

              <span className="soil-badge soil-badge-emerald">
                <Leaf size={12} />
                Crop Care
              </span>
            </div>

            <div className="soil-recommendation-main">
              <CheckCircle2
                size={18}
                className="soil-recommendation-main-icon"
              />

              <div>
                <strong>Primary Recommendation</strong>

                <p>{aiRecommendation}</p>
              </div>
            </div>

            {Array.isArray(recommendations) &&
              recommendations.length > 0 && (
                <div className="soil-alerts">
                  {recommendations.slice(0, 2).map(
                    (recommendation, index) => (
                      <div
                        key={index}
                        className="soil-alert"
                      >
                        <AlertTriangle size={14} />

                        <span>{recommendation}</span>
                      </div>
                    )
                  )}
                </div>
              )}

          </div>

          <div className="soil-card-footer">
            <span>Smart Farming Decision Support</span>

            <strong>
              <ShieldCheck
                size={13}
                style={{
                  display: 'inline-block',
                  verticalAlign: 'middle',
                  marginRight: 4
                }}
              />
              Soil Monitoring
            </strong>
          </div>
        </article>

      </div>
    </section>
  );
}
