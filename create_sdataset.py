# 01_create_dataset.py

import pandas as pd
import numpy as np

# ==========================================
# CONFIGURATION
# ==========================================

NUM_SAMPLES = 100000
RANDOM_SEED = 42

rng = np.random.default_rng(RANDOM_SEED)


# ==========================================
# DATASET GENERATOR
# ==========================================

def generate_banana_sensor_dataset(num_samples):

    print("Generating soil sensor readings...")

    scenario_names = [
        "Healthy",
        "Dry_Soil",
        "Waterlogged",
        "Acidic_Soil",
        "Alkaline_Soil",
        "High_Salinity",
        "Low_Nitrogen",
        "Low_Phosphorus",
        "Low_Potassium",
        "High_Temperature",
        "Multiple_Issues"
    ]

    probabilities = [
        0.24,
        0.08, 0.08, 0.08, 0.08,
        0.08, 0.08, 0.08, 0.08, 0.08,
        0.04
    ]

    scenarios = rng.choice(
        scenario_names,
        size=num_samples,
        p=probabilities
    )

    # ======================================
    # BASELINE HEALTHY SOIL READINGS
    # ======================================

    moisture = rng.uniform(60, 80, num_samples)
    temperature = rng.uniform(24, 32, num_samples)
    ec = rng.uniform(0.5, 1.5, num_samples)
    ph = rng.uniform(5.8, 7.2, num_samples)

    nitrogen = rng.uniform(100, 220, num_samples)
    phosphorus = rng.uniform(20, 65, num_samples)
    potassium = rng.uniform(200, 420, num_samples)

    # ======================================
    # SCENARIO-SPECIFIC READINGS
    # ======================================

    scenario_ranges = {

        "Dry_Soil": {
            "moisture": (30, 39.9),
            "temperature": (29, 34)
        },

        "Waterlogged": {
            "moisture": (86, 100)
        },

        "Acidic_Soil": {
            "ph": (4.5, 5.4)
        },

        "Alkaline_Soil": {
            "ph": (7.6, 8.5)
        },

        "High_Salinity": {
            "ec": (2.01, 2.5)
        },

        "Low_Nitrogen": {
            "nitrogen": (50, 99)
        },

        "Low_Phosphorus": {
            "phosphorus": (10, 19)
        },

        "Low_Potassium": {
            "potassium": (100, 199)
        },

        "High_Temperature": {
            "temperature": (36, 42)
        },

        "Multiple_Issues": {
            "moisture": (30, 39.9),
            "potassium": (100, 199)
        }
    }

    arrays = {
        "moisture": moisture,
        "temperature": temperature,
        "ec": ec,
        "ph": ph,
        "nitrogen": nitrogen,
        "phosphorus": phosphorus,
        "potassium": potassium
    }

    for scenario, ranges in scenario_ranges.items():

        mask = scenarios == scenario

        for feature, limits in ranges.items():

            low, high = limits

            arrays[feature][mask] = rng.uniform(
                low,
                high,
                mask.sum()
            )

    # ======================================
    # ROUND SENSOR READINGS
    # ======================================

    moisture = np.round(moisture, 2)
    temperature = np.round(temperature, 2)
    ec = np.round(ec, 3)
    ph = np.round(ph, 2)

    nitrogen = np.round(nitrogen, 2)
    phosphorus = np.round(phosphorus, 2)
    potassium = np.round(potassium, 2)

    # ======================================
    # DETECT SOIL CONDITIONS
    # ======================================

    issue_conditions = np.column_stack([

        moisture < 40,
        moisture > 85,
        ph < 5.5,
        ph > 7.5,
        ec > 2.0,
        nitrogen < 100,
        phosphorus < 20,
        potassium < 200,
        temperature > 35

    ])

    issue_names = [
        "Water_Stress",
        "Waterlogging",
        "Acidic_Soil",
        "Alkaline_Soil",
        "High_Salinity",
        "Nitrogen_Deficiency",
        "Phosphorus_Deficiency",
        "Potassium_Deficiency",
        "High_Temperature"
    ]

    issue_count = issue_conditions.sum(axis=1)

    primary_issue = np.full(
        num_samples,
        "Healthy",
        dtype=object
    )

    # Identify exactly one issue
    for i, issue in enumerate(issue_names):

        mask = (
            issue_conditions[:, i]
            & (issue_count == 1)
        )

        primary_issue[mask] = issue

    # Identify multiple issues
    primary_issue[issue_count > 1] = "Multiple_Issues"

    # ======================================
    # FARMING RECOMMENDATIONS
    # ======================================

    action_mapping = {

        "Healthy":
            "Normal_Monitoring",

        "Water_Stress":
            "Irrigation_Required",

        "Waterlogging":
            "Improve_Drainage",

        "Acidic_Soil":
            "Check_Lime_Requirement",

        "Alkaline_Soil":
            "Check_Soil_Alkalinity",

        "High_Salinity":
            "Check_Salinity",

        "Nitrogen_Deficiency":
            "Nitrogen_Fertilizer_Review",

        "Phosphorus_Deficiency":
            "Phosphorus_Fertilizer_Review",

        "Potassium_Deficiency":
            "Potassium_Fertilizer_Review",

        "High_Temperature":
            "Monitor_Temperature",

        "Multiple_Issues":
            "Multiple_Interventions_Review"
    }

    target_action = [
        action_mapping[issue]
        for issue in primary_issue
    ]

    # ======================================
    # ADDITIONAL ALERTS
    # ======================================

    irrigation = (moisture < 40).astype(int)
    drainage = (moisture > 85).astype(int)
    lime = (ph < 5.5).astype(int)
    salinity = (ec > 2.0).astype(int)

    suitability = np.where(
        issue_count == 0,
        "Suitable",
        "Needs_Attention"
    )

    # ======================================
    # CREATE DATAFRAME
    # ======================================

    df = pd.DataFrame({

        "Sample_ID": np.arange(1, num_samples + 1),

        "Moisture_Percentage": moisture,
        "Temperature_C": temperature,
        "EC_Value": ec,
        "pH_Level": ph,

        "Nitrogen_mg_kg": nitrogen,
        "Phosphorus_mg_kg": phosphorus,
        "Potassium_mg_kg": potassium,

        "Issue_Count": issue_count,

        "Irrigation_Required": irrigation,
        "Drainage_Required": drainage,
        "Lime_Required": lime,
        "Salinity_Alert": salinity,

        "Primary_Issue": primary_issue,
        "Target_Action": target_action,
        "Crop_Suitability": suitability,

        "Scenario": scenarios
    })

    return df


# ==========================================
# MAIN PROGRAM
# ==========================================

if __name__ == "__main__":

    print("=" * 55)
    print(" SMART BANANA FARMING - DATASET GENERATION")
    print("=" * 55)

    banana_df = generate_banana_sensor_dataset(
        NUM_SAMPLES
    )

    filename = "banana_crop_sensor_dataset.csv"

    banana_df.to_csv(
        filename,
        index=False
    )

    print("\nDATASET CREATED SUCCESSFULLY!")

    print("Total Records:", len(banana_df))
    print("Total Columns:", len(banana_df.columns))

    print("\nSOIL CONDITION DISTRIBUTION:")

    print(
        banana_df["Primary_Issue"].value_counts()
    )

    print("\nDATASET PREVIEW:")

    print(
        banana_df.head(10).to_string(index=False)
    )

    print("\nMissing Values:")

    print(banana_df.isnull().sum().sum())

    print("\nSaved File:", filename)

    print("=" * 55)