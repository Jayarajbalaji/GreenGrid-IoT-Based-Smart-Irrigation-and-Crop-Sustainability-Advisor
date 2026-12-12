
/**
 * soilHealth.js
 * Seven-parameter soil health scoring and recommendations.
 */

export const OPTIMAL_RANGES = {
  Moisture_Percentage: {
    min: 60, max: 80, unit: "%", label: "Soil Moisture"
  },
  Temperature_C: {
    min: 24, max: 32, unit: "°C", label: "Temperature"
  },
  EC_Value: {
    min: 0.5, max: 1.5, unit: "mS/cm", label: "Electrical Cond."
  },
  pH_Level: {
    min: 5.8, max: 7.2, unit: "", label: "Soil pH"
  },
  Nitrogen_mg_kg: {
    min: 100, max: 250, unit: "mg/kg", label: "Nitrogen (N)"
  },
  Phosphorus_mg_kg: {
    min: 20, max: 80, unit: "mg/kg", label: "Phosphorus (P)"
  },
  Potassium_mg_kg: {
    min: 200, max: 500, unit: "mg/kg", label: "Potassium (K)"
  }
};

export const RECOMMENDATIONS_BY_ISSUE = {
  Healthy:
    "No major threshold issue detected. Soil condition is optimal for banana cultivation. Continue monitoring.",

  Water_Stress:
    "Check root-zone moisture immediately. Initiate Irrigation Pump to replenish moisture to 60-80%.",

  Waterlogging:
    "Inspect drainage channels and deactivate irrigation pumps to prevent root rot and hypoxia.",

  Acidic_Soil:
    "Perform calibrated soil testing before considering agricultural lime (CaCO3) application.",

  Alkaline_Soil:
    "Assess soil alkalinity and nutrient availability; consider gypsum or sulfur amendments.",

  High_Salinity:
    "High EC detected. Flush soil with low-salinity water and review fertilizer formulation.",

  Nitrogen_Deficiency:
    "Verify nitrogen status with soil testing before scheduled urea/ammonium nitrate application.",

  Phosphorus_Deficiency:
    "Verify phosphorus status before DAP/SSP fertilizer application.",

  Potassium_Deficiency:
    "Review potassium status; banana plants are heavy K-feeders. Apply muriate of potash as needed.",

  High_Temperature:
    "Monitor root-zone temperature; consider organic mulching to keep root zone cool.",

  Multiple_Issues:
    "Multiple soil parameters are outside optimal ranges. Comprehensive agronomic review recommended."
};

/**
 * Calculate soil health score from seven parameters.
 */
export function calculateSoilHealth(readings) {

  const emptyResult = {
    overallScore: 0,
    status: "Awaiting Data",
    scores: {},
    recommendations: [
      "Waiting for soil sensor readings."
    ]
  };

  if (!readings || typeof readings !== "object") {
    return emptyResult;
  }

  const requiredFields = [
    "Moisture_Percentage",
    "Temperature_C",
    "EC_Value",
    "pH_Level",
    "Nitrogen_mg_kg",
    "Phosphorus_mg_kg",
    "Potassium_mg_kg"
  ];

  // Check all seven readings
  const values = {};

  for (const field of requiredFields) {
    const rawValue = readings[field];

    if (
      rawValue === null ||
      rawValue === undefined ||
      rawValue === ""
    ) {
      return emptyResult;
    }

    const value = Number(rawValue);

    if (!Number.isFinite(value)) {
      return emptyResult;
    }

    values[field] = value;
  }

  const scores = {};
  const recommendationsList = [];

  // 1. Moisture score
  const moisture = values.Moisture_Percentage;

  if (moisture >= 60 && moisture <= 80) {
    scores.Moisture = 100;
  } else if (
    (moisture >= 40 && moisture < 60) ||
    (moisture > 80 && moisture <= 85)
  ) {
    scores.Moisture = 70;
  } else {
    scores.Moisture = 25;
    recommendationsList.push(
      "Adjust irrigation pump to restore root-zone moisture between 60% and 80%."
    );
  }

  // 2. Temperature score
  const temp = values.Temperature_C;

  if (temp >= 24 && temp <= 32) {
    scores.Temperature = 100;
  } else if (
    (temp >= 20 && temp < 24) ||
    (temp > 32 && temp <= 35)
  ) {
    scores.Temperature = 70;
  } else {
    scores.Temperature = 30;
    recommendationsList.push(
      "Monitor soil temperature and apply organic mulch to insulate root zone."
    );
  }

  // 3. EC score
  const ec = values.EC_Value;

  if (ec <= 1.5) {
    scores.EC = 100;
  } else if (ec <= 2.0) {
    scores.EC = 70;
  } else {
    scores.EC = 25;
    recommendationsList.push(
      "Soil electrical conductivity elevated. Check soil salinity and irrigation water quality."
    );
  }

  // 4. pH score
  const ph = values.pH_Level;

  if (ph >= 5.8 && ph <= 7.2) {
    scores.pH = 100;
  } else if (
    (ph >= 5.5 && ph < 5.8) ||
    (ph > 7.2 && ph <= 7.5)
  ) {
    scores.pH = 70;
  } else {
    scores.pH = 25;
    recommendationsList.push(
      "Soil pH deviated from optimal 5.8 - 7.2 range. Soil amendment recommended."
    );
  }

  // 5. Nitrogen score
  const n = values.Nitrogen_mg_kg;

  if (n >= 100) {
    scores.Nitrogen = 100;
  } else if (n >= 80) {
    scores.Nitrogen = 60;
  } else {
    scores.Nitrogen = 25;
    recommendationsList.push(
      "Nitrogen is low (< 80 mg/kg). Verify before targeted fertilizer application."
    );
  }

  // 6. Phosphorus score
  const p = values.Phosphorus_mg_kg;

  if (p >= 20) {
    scores.Phosphorus = 100;
  } else if (p >= 15) {
    scores.Phosphorus = 60;
  } else {
    scores.Phosphorus = 25;
    recommendationsList.push(
      "Phosphorus is below recommended threshold (< 20 mg/kg)."
    );
  }

  // 7. Potassium score
  const k = values.Potassium_mg_kg;

  if (k >= 200) {
    scores.Potassium = 100;
  } else if (k >= 150) {
    scores.Potassium = 60;
  } else {
    scores.Potassium = 25;
    recommendationsList.push(
      "Potassium is below 200 mg/kg. Bananas require adequate K for bunch development."
    );
  }

  // Overall score
  const scoreValues = Object.values(scores);

  const sum = scoreValues.reduce(
    (acc, val) => acc + val,
    0
  );

  const overallScore = Math.round(
    sum / scoreValues.length
  );

  // Soil health status
  let status = "Poor";

  if (overallScore >= 85) {
    status = "Excellent";
  } else if (overallScore >= 70) {
    status = "Good";
  } else if (overallScore >= 50) {
    status = "Moderate";
  }

  if (recommendationsList.length === 0) {
    recommendationsList.push(
      "All 7 soil parameters are within optimal ranges. Maintain current crop schedule."
    );
  }

  return {
    overallScore,
    status,
    scores,
    recommendations: recommendationsList
  };
}
