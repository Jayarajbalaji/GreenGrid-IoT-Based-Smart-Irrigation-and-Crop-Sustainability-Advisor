
# 03_test_model.py

import os
import math
import joblib
import pandas as pd
import numpy as np

# ==========================================
# CONFIGURATION
# ==========================================

MODEL_FILE = "banana_soil_model.pkl"

# ==========================================
# 1. LOAD TRAINED MODEL
# ==========================================

print("=" * 60)
print(" SMART BANANA FARMING - MODEL TESTING")
print("=" * 60)

if not os.path.exists(MODEL_FILE):
    raise FileNotFoundError(
        "Trained model not found! Run 02_train_model.py first."
    )

saved_data = joblib.load(MODEL_FILE)

model = saved_data["model"]
features = saved_data["features"]

print("\nModel loaded successfully!")
print("Model Type:", saved_data["model_name"])


# ==========================================
# 2. SENSOR INPUT FUNCTION
# ==========================================

def get_sensor_value(name, unit, minimum, maximum):

    while True:

        try:

            value = float(
                input(f"Enter {name} ({unit}): ")
            )

            if not math.isfinite(value):
                print("Invalid number. Try again.")
                continue

            if value < minimum or value > maximum:

                print(
                    f"Value must be between {minimum} and {maximum}."
                )

                continue

            return value

        except ValueError:

            print("Please enter a valid numeric value.")


# ==========================================
# 3. COLLECT SEVEN SENSOR READINGS
# ==========================================

def collect_sensor_data():

    print("\nENTER SEVEN SOIL SENSOR READINGS")
    print("-" * 50)

    print("Enter EC in mS/cm.")
    print("Convert µS/cm to mS/cm by dividing by 1000.")

    sensor_values = {

        "Moisture_Percentage":
            get_sensor_value(
                "Soil Moisture", "%", 0, 100
            ),

        "Temperature_C":
            get_sensor_value(
                "Soil Temperature", "C", -10, 70
            ),

        "EC_Value":
            get_sensor_value(
                "Electrical Conductivity", "mS/cm", 0, 20
            ),

        "pH_Level":
            get_sensor_value(
                "Soil pH", "pH", 0, 14
            ),

        "Nitrogen_mg_kg":
            get_sensor_value(
                "Nitrogen", "mg/kg", 0, 10000
            ),

        "Phosphorus_mg_kg":
            get_sensor_value(
                "Phosphorus", "mg/kg", 0, 10000
            ),

        "Potassium_mg_kg":
            get_sensor_value(
                "Potassium", "mg/kg", 0, 10000
            )
    }

    return pd.DataFrame(
        [sensor_values],
        columns=features
    )


# ==========================================
# 4. FARMING RECOMMENDATIONS
# ==========================================

recommendations = {

    "Healthy":
        "No major threshold issue detected. Continue monitoring.",

    "Water_Stress":
        "Check root-zone moisture and irrigation requirements.",

    "Waterlogging":
        "Inspect drainage and prevent excess water accumulation.",

    "Acidic_Soil":
        "Perform soil testing before considering lime application.",

    "Alkaline_Soil":
        "Assess soil alkalinity and nutrient availability.",

    "High_Salinity":
        "Check soil salinity and irrigation water quality.",

    "Nitrogen_Deficiency":
        "Verify nitrogen status with soil testing before fertilizing.",

    "Phosphorus_Deficiency":
        "Verify phosphorus status before fertilizer application.",

    "Potassium_Deficiency":
        "Review potassium status and fertilizer requirements.",

    "High_Temperature":
        "Monitor root-zone temperature and soil moisture.",

    "Multiple_Issues":
        "Multiple soil parameters require investigation."
}


# ==========================================
# 5. PREDICTION FUNCTION
# ==========================================

def predict_soil_condition(sensor_data):

    prediction = model.predict(sensor_data)[0]

    probabilities = model.predict_proba(sensor_data)[0]

    # FIX: CalibratedClassifierCV uses classes_
    class_names = model.classes_

    results = sorted(

        zip(class_names, probabilities),

        key=lambda item: item[1],

        reverse=True
    )

    return prediction, results


# ==========================================
# 5. OVERALL SOIL HEALTH SCORING
# ==========================================

def calculate_soil_health(sensor_data):

    values = sensor_data.iloc[0]

    scores = {}
    recommendations_list = []

    # Moisture score
    moisture = values["Moisture_Percentage"]

    if 60 <= moisture <= 80:
        scores["Moisture"] = 100
    elif 40 <= moisture < 60 or 80 < moisture <= 85:
        scores["Moisture"] = 70
    else:
        scores["Moisture"] = 25
        recommendations_list.append(
            "Adjust irrigation to maintain suitable soil moisture."
        )

    # Temperature score
    temperature = values["Temperature_C"]

    if 24 <= temperature <= 32:
        scores["Temperature"] = 100
    elif 20 <= temperature < 24 or 32 < temperature <= 35:
        scores["Temperature"] = 70
    else:
        scores["Temperature"] = 30
        recommendations_list.append(
            "Monitor soil temperature and protect the root zone."
        )

    # EC score
    ec = values["EC_Value"]

    if ec <= 1.5:
        scores["EC"] = 100
    elif ec <= 2.0:
        scores["EC"] = 70
    else:
        scores["EC"] = 25
        recommendations_list.append(
            "Check soil salinity and irrigation water quality."
        )

    # pH score
    ph = values["pH_Level"]

    if 5.8 <= ph <= 7.2:
        scores["pH"] = 100
    elif 5.5 <= ph < 5.8 or 7.2 < ph <= 7.5:
        scores["pH"] = 70
    else:
        scores["pH"] = 25
        recommendations_list.append(
            "Check soil pH and obtain a soil test before amendments."
        )

    # Nitrogen score
    nitrogen = values["Nitrogen_mg_kg"]

    if nitrogen >= 100:
        scores["Nitrogen"] = 100
    elif nitrogen >= 80:
        scores["Nitrogen"] = 60
    else:
        scores["Nitrogen"] = 25
        recommendations_list.append(
            "Verify nitrogen status before applying fertilizer."
        )

    # Phosphorus score
    phosphorus = values["Phosphorus_mg_kg"]

    if phosphorus >= 20:
        scores["Phosphorus"] = 100
    elif phosphorus >= 15:
        scores["Phosphorus"] = 60
    else:
        scores["Phosphorus"] = 25
        recommendations_list.append(
            "Verify phosphorus status through soil testing."
        )

    # Potassium score
    potassium = values["Potassium_mg_kg"]

    if potassium >= 200:
        scores["Potassium"] = 100
    elif potassium >= 150:
        scores["Potassium"] = 60
    else:
        scores["Potassium"] = 25
        recommendations_list.append(
            "Check potassium levels before fertilizer application."
        )

    # Equal-weight overall score
    overall_score = np.mean(list(scores.values()))

    if overall_score >= 85:
        status = "Excellent"
    elif overall_score >= 70:
        status = "Good"
    elif overall_score >= 50:
        status = "Moderate"
    else:
        status = "Poor"

    if not recommendations_list:
        recommendations_list.append(
            "Continue regular monitoring and maintain current soil management."
        )

    return overall_score, status, scores, recommendations_list


# ==========================================
# 6. DISPLAY COMPLETE SOIL REPORT
# ==========================================

def display_results(sensor_data):

    prediction, results = predict_soil_condition(
        sensor_data
    )

    confidence = results[0][1] * 100

    overall_score, status, scores, action_list = (
        calculate_soil_health(sensor_data)
    )

    print("\n" + "=" * 60)
    print("       SMART BANANA FARMING - SOIL REPORT")
    print("=" * 60)

    # Sensor readings
    print("\n1. SENSOR READINGS")
    print("-" * 50)

    for feature in features:
        print(
            f"{feature:<25}: "
            f"{sensor_data.iloc[0][feature]}"
        )

    # ML prediction
    print("\n2. MACHINE LEARNING PREDICTION")
    print("-" * 50)

    print("Predicted Condition :", prediction)
    print(f"Model Probability   : {confidence:.2f}%")

    # Overall soil health
    print("\n3. OVERALL SOIL HEALTH")
    print("-" * 50)

    print(f"Soil Health Score   : {overall_score:.2f}/100")
    print(f"Soil Health Status  : {status}")

    # Individual parameter scores
    print("\n4. PARAMETER HEALTH SCORES")
    print("-" * 50)

    for parameter, score in scores.items():

        if score >= 85:
            rating = "Good"
        elif score >= 50:
            rating = "Moderate"
        else:
            rating = "Poor"

        print(
            f"{parameter:<20}: {score:>5.1f}/100  ({rating})"
        )

    # Top predictions
    print("\n5. TOP THREE PREDICTIONS")
    print("-" * 50)

    for index, (name, probability) in enumerate(
        results[:3],
        start=1
    ):
        print(
            f"{index}. {name:<25} {probability * 100:.2f}%"
        )

    # Main recommendation
    print("\n6. FARMING RECOMMENDATION")
    print("-" * 50)

    print(
        recommendations.get(
            prediction,
            "Further soil testing is recommended."
        )
    )

    # Additional recommendations
    print("\n7. SUGGESTED ACTIONS")
    print("-" * 50)

    for index, action in enumerate(
        action_list,
        start=1
    ):
        print(f"{index}. {action}")

    # Final report
    print("\n" + "=" * 60)
    print("             FINAL SOIL ASSESSMENT")
    print("=" * 60)

    print(f"Overall Score : {overall_score:.2f}/100")
    print(f"Health Status : {status}")
    print(f"Main Issue    : {prediction}")

    print("\nNote:")
    print("- Soil health score is a rule-based estimate.")
    print("- ML probability is not the same as soil health score.")
    print("- Confirm fertilizer and soil amendment decisions")
    print("  using locally calibrated sensor readings and soil tests.")

    print("=" * 60)

# ==========================================
# 7. MAIN TESTING LOOP
# ==========================================

if __name__ == "__main__":

    while True:

        sensor_data = collect_sensor_data()
        display_results(sensor_data)
