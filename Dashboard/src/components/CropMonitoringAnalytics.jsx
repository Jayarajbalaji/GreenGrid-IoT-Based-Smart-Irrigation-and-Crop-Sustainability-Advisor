
import React, { useMemo } from 'react';
import {
  Activity,
  Brain,
  Leaf,
  TrendingUp,
  AlertTriangle
} from 'lucide-react';

const styles = `
.crop-analytics {
  width: 100%;
  margin: 24px 0;
  color: #24352e;
}

.crop-analytics * {
  box-sizing: border-box;
}

.crop-analytics-heading {
  display: flex;
  justify-content: space-between;
  align-items: center;
  gap: 12px;
  margin-bottom: 18px;
}

.crop-analytics-heading h2 {
  margin: 0;
  font-size: 21px;
  font-weight: 700;
}

.crop-analytics-heading p,
.analytics-panel-description {
  margin: 6px 0 0;
  color: #718078;
  font-size: 13px;
}

.analytics-live-label {
  padding: 7px 11px;
  border-radius: 20px;
  background: #e7f4ec;
  color: #267347;
  font-size: 12px;
  font-weight: 600;
  white-space: nowrap;
}

.analytics-card-grid {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 14px;
  margin-bottom: 18px;
}

.analytics-stat-card,
.analytics-panel {
  background: #fff;
  border: 1px solid #e5ece7;
  border-radius: 13px;
  padding: 17px;
  min-width: 0;
}

.analytics-stat-card {
  display: flex;
  flex-direction: column;
  min-height: 165px;
}

.analytics-stat-icon {
  width: 37px;
  height: 37px;
  display: grid;
  place-items: center;
  border-radius: 10px;
  background: #eaf4ed;
  color: #318254;
  margin-bottom: 12px;
}

.analytics-stat-card p {
  margin: 0;
  color: #718078;
  font-size: 12px;
}

.analytics-stat-card h3 {
  margin: 7px 0;
  font-size: 25px;
  font-weight: 700;
  overflow-wrap: anywhere;
}

.analytics-stat-card span {
  color: #829087;
  font-size: 11px;
  margin-top: auto;
  line-height: 1.5;
}

.analytics-panels {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
  align-items: stretch;
}

.analytics-panel h3 {
  margin: 0;
  font-size: 16px;
  font-weight: 700;
}

.issue-bar-row {
  margin-top: 17px;
}

.issue-bar-label {
  display: flex;
  justify-content: space-between;
  gap: 10px;
  margin-bottom: 7px;
  font-size: 12px;
}

.issue-bar-label span {
  overflow-wrap: anywhere;
}

.issue-bar-track,
.daily-chart-track {
  overflow: hidden;
  background: #edf1ee;
  border-radius: 20px;
}

.issue-bar-track {
  height: 9px;
}

.issue-bar-fill {
  height: 100%;
  background: #579b70;
  border-radius: 20px;
  transition: width 0.3s ease;
}

.daily-chart {
  height: 180px;
  display: flex;
  align-items: flex-end;
  justify-content: space-around;
  gap: 10px;
  padding-top: 18px;
}

.daily-chart-column {
  height: 100%;
  flex: 1;
  display: flex;
  flex-direction: column;
  align-items: center;
  justify-content: flex-end;
  gap: 7px;
  min-width: 0;
}

.daily-chart-column strong,
.daily-chart-column span {
  font-size: 11px;
  color: #718078;
}

.daily-chart-track {
  width: min(30px, 75%);
  height: 115px;
  display: flex;
  align-items: flex-end;
}

.daily-chart-bar {
  width: 100%;
  min-height: 0;
  background: #579b70;
  border-radius: 6px 6px 2px 2px;
  transition: height 0.3s ease;
}

.analytics-empty {
  color: #718078;
  font-size: 13px;
  margin-top: 20px;
}

.analytics-data-note {
  margin-top: 13px;
  color: #87928b;
  font-size: 11px;
  line-height: 1.5;
}

@media (max-width: 1100px) {
  .analytics-card-grid {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
}

@media (max-width: 700px) {
  .analytics-card-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }

  .analytics-panels {
    grid-template-columns: 1fr;
  }

  .crop-analytics-heading {
    align-items: flex-start;
    flex-direction: column;
  }
}

@media (max-width: 400px) {
  .analytics-card-grid {
    grid-template-columns: 1fr;
  }
}
`;

const formatNumber = (value) =>
  Number.isFinite(value) ? value.toFixed(1) : '0.0';

export default function CropMonitoringAnalytics({
  predictions = []
}) {
  const analytics = useMemo(() => {
    const records = predictions.filter(
      (item) =>
        item &&
        item.prediction &&
        item.prediction !== 'Unknown'
    );

    const total = records.length;

    const healthy = records.filter(
      (item) => item.prediction === 'Healthy'
    ).length;

    const affected = total - healthy;

    const confidenceValues = records
      .map((item) => Number(item.confidence))
      .filter(
        (value) => Number.isFinite(value) && value >= 0
      );

    const healthValues = records
      .map((item) => Number(item.soil_health_score))
      .filter(
        (value) => Number.isFinite(value) && value > 0
      );

    const averageConfidence = confidenceValues.length
      ? confidenceValues.reduce(
          (sum, value) => sum + value,
          0
        ) / confidenceValues.length
      : 0;

    const averageHealth = healthValues.length
      ? healthValues.reduce(
          (sum, value) => sum + value,
          0
        ) / healthValues.length
      : 0;

    const issueCounts = {};

    records.forEach((item) => {
      issueCounts[item.prediction] =
        (issueCounts[item.prediction] || 0) + 1;
    });

    const issueDistribution = Object.entries(issueCounts)
      .sort((a, b) => b[1] - a[1])
      .slice(0, 5);

    const dailyCounts = {};
    const today = new Date();

    for (let i = 6; i >= 0; i--) {
      const date = new Date(today);
      date.setHours(0, 0, 0, 0);
      date.setDate(date.getDate() - i);

      const key = date.toISOString().slice(0, 10);
      dailyCounts[key] = 0;
    }

    records.forEach((item) => {
      const date = new Date(item.timestamp);

      if (Number.isNaN(date.getTime())) return;

      const key = date.toISOString().slice(0, 10);

      if (
        Object.prototype.hasOwnProperty.call(
          dailyCounts,
          key
        )
      ) {
        dailyCounts[key] += 1;
      }
    });

    const dailyTrend = Object.entries(dailyCounts).map(
      ([date, count]) => ({
        date,
        label: new Date(
          `${date}T00:00:00`
        ).toLocaleDateString('en-IN', {
          weekday: 'short'
        }),
        count
      })
    );

    return {
      total,
      healthy,
      affected,
      averageConfidence,
      averageHealth,
      issueDistribution,
      dailyTrend
    };
  }, [predictions]);

  const maxIssueCount = Math.max(
    1,
    ...analytics.issueDistribution.map((item) => item[1])
  );

  const maxDailyCount = Math.max(
    1,
    ...analytics.dailyTrend.map((item) => item.count)
  );

  const cards = [
    {
      title: 'Total Predictions',
      value: analytics.total,
      subtitle: 'Available history records',
      icon: Brain
    },
    {
      title: 'Healthy Readings',
      value: analytics.healthy,
      subtitle: 'Predicted as healthy',
      icon: Leaf
    },
    {
      title: 'Affected Readings',
      value: analytics.affected,
      subtitle: 'Predicted with an issue',
      icon: AlertTriangle
    },
    {
      title: 'Average Confidence',
      value: `${formatNumber(
        analytics.averageConfidence
      )}%`,
      subtitle: 'AI model confidence',
      icon: TrendingUp
    },
    {
      title: 'Average Soil Health',
      value: `${formatNumber(
        analytics.averageHealth
      )}/100`,
      subtitle: 'Available soil health scores',
      icon: Activity
    }
  ];

  return (
    <section className="crop-analytics">
      <style>{styles}</style>

      {/* Analytics Header */}
      <div className="crop-analytics-heading">
        <div>
          <h2>Crop Monitoring Analytics</h2>
          <p>
            Insights from your latest AI prediction records
          </p>
        </div>

        <span className="analytics-live-label">
          Firebase History
        </span>
      </div>

      {/* Statistics Cards */}
      <div className="analytics-card-grid">
        {cards.map((card) => {
          const Icon = card.icon;

          return (
            <article
              className="analytics-stat-card"
              key={card.title}
            >
              <div className="analytics-stat-icon">
                <Icon size={20} />
              </div>

              <p>{card.title}</p>
              <h3>{card.value}</h3>
              <span>{card.subtitle}</span>
            </article>
          );
        })}
      </div>

      {/* Analytics Charts */}
      <div className="analytics-panels">

        {/* Most Detected Conditions */}
        <article className="analytics-panel">
          <h3>Most Detected Conditions</h3>

          <p className="analytics-panel-description">
            Top five conditions in the available history
          </p>

          {analytics.issueDistribution.length === 0 ? (
            <p className="analytics-empty">
              No prediction data available.
            </p>
          ) : (
            analytics.issueDistribution.map(
              ([issue, count]) => (
                <div
                  className="issue-bar-row"
                  key={issue}
                >
                  <div className="issue-bar-label">
                    <span>
                      {issue.replaceAll('_', ' ')}
                    </span>
                    <strong>{count}</strong>
                  </div>

                  <div className="issue-bar-track">
                    <div
                      className="issue-bar-fill"
                      style={{
                        width: `${
                          (count / maxIssueCount) * 100
                        }%`
                      }}
                    />
                  </div>
                </div>
              )
            )
          )}
        </article>

        {/* Seven-Day Activity Chart */}
        <article className="analytics-panel">
          <h3>7-Day Prediction Activity</h3>

          <p className="analytics-panel-description">
            Number of predictions recorded per day
          </p>

          <div className="daily-chart">
            {analytics.dailyTrend.map((day) => (
              <div
                className="daily-chart-column"
                key={day.date}
              >
                <strong>{day.count}</strong>

                <div className="daily-chart-track">
                  <div
                    className="daily-chart-bar"
                    style={{
                      height: `${
                        Math.max(
                          day.count ? 8 : 0,
                          (day.count / maxDailyCount) * 100
                        )
                      }%`
                    }}
                  />
                </div>

                <span>{day.label}</span>
              </div>
            ))}
          </div>
        </article>
      </div>

      {/* Analytics Information */}
      <p className="analytics-data-note">
        Analytics are calculated from the prediction
        records currently loaded in the dashboard.
        They are monitoring indicators, not a validated
        agronomic diagnosis.
      </p>
    </section>
  );
}
