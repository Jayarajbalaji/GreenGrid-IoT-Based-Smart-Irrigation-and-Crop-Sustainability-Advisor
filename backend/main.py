
import os
import joblib
import pandas as pd

from datetime import datetime, timezone
from zoneinfo import ZoneInfo

from fastapi import FastAPI, HTTPException, Depends
from backend.auth import verify_api_access
from pydantic import BaseModel, Field, ConfigDict
from fastapi.middleware.cors import CORSMiddleware

try:
    from dotenv import load_dotenv
    load_dotenv()
except ImportError:
    pass

try:
    from backend.firebase_config import rtdb, firestore_db
    from backend.routes.farm_calendar import router as farm_calendar_router
    from backend.routes.motor_control import router as motor_control_router
    from backend.services.activity_logger import log_activity
except ModuleNotFoundError as exc:
    if exc.name != "backend":
        raise
    from firebase_config import rtdb, firestore_db
    from routes.farm_calendar import router as farm_calendar_router
    from routes.motor_control import router as motor_control_router
    from services.activity_logger import log_activity

IST = ZoneInfo("Asia/Kolkata")

# ============================================================
# 1. LOAD EXISTING MACHINE LEARNING MODEL
# ============================================================

BASE_DIR = os.path.dirname(os.path.abspath(__file__))

MODEL_PATH = os.path.join(
    BASE_DIR,
    "..",
    "banana_soil_model.pkl"
)

if not os.path.exists(MODEL_PATH):
    raise FileNotFoundError(
        f"ML model not found: {MODEL_PATH}"
    )

artifact = joblib.load(MODEL_PATH)

model = artifact["model"]
FEATURES = artifact["features"]
CLASSES = artifact["classes"]

print("AI model loaded:", artifact["model_name"])
print("Model features:", FEATURES)
print("Model classes:", CLASSES)


# ============================================================
# 2. FASTAPI APPLICATION
# ============================================================

app = FastAPI(
    title="Smart Banana Farming API",
    description="AI-powered banana soil monitoring and prediction",
    version="2.0.0"
)
app.include_router(farm_calendar_router)
app.include_router(motor_control_router)
_cors_origins_env = os.environ.get(
    "CORS_ORIGINS",
    "http://localhost:5173,http://127.0.0.1:5173"
)
ALLOWED_ORIGINS = [
    origin.strip()
    for origin in _cors_origins_env.split(",")
    if origin.strip()
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=ALLOWED_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"]
)


# ============================================================
# 3. SENSOR INPUT VALIDATION
# ============================================================

class SoilReading(BaseModel):

    model_config = ConfigDict(populate_by_name=True)

    device_id: str = "BANANA_VIRTUAL_ESP32_01"

    moisture_percentage: float = Field(
        alias="Moisture_Percentage",
        ge=0,
        le=100
    )

    temperature_c: float = Field(
        alias="Temperature_C"
    )

    ec_value: float = Field(
        alias="EC_Value",
        ge=0
    )

    ph_level: float = Field(
        alias="pH_Level",
        ge=0,
        le=14
    )

    nitrogen_mg_kg: float = Field(
        alias="Nitrogen_mg_kg",
        ge=0
    )

    phosphorus_mg_kg: float = Field(
        alias="Phosphorus_mg_kg",
        ge=0
    )

    potassium_mg_kg: float = Field(
        alias="Potassium_mg_kg",
        ge=0
    )


# ============================================================
# 4. SOIL HEALTH SCORE CALCULATION
# ============================================================

def calculate_soil_health(data):

    scores = []

    moisture = data["Moisture_Percentage"]
    temperature = data["Temperature_C"]
    ec = data["EC_Value"]
    ph = data["pH_Level"]
    nitrogen = data["Nitrogen_mg_kg"]
    phosphorus = data["Phosphorus_mg_kg"]
    potassium = data["Potassium_mg_kg"]

    # Moisture
    if 60 <= moisture <= 80:
        scores.append(100)
    elif 40 <= moisture < 60 or 80 < moisture <= 85:
        scores.append(70)
    else:
        scores.append(25)

    # Temperature
    if 24 <= temperature <= 32:
        scores.append(100)
    elif 20 <= temperature < 24 or 32 < temperature <= 35:
        scores.append(70)
    else:
        scores.append(30)

    # Electrical Conductivity
    if ec <= 1.5:
        scores.append(100)
    elif ec <= 2.0:
        scores.append(70)
    else:
        scores.append(25)

    # pH
    if 5.8 <= ph <= 7.2:
        scores.append(100)
    elif 5.5 <= ph < 5.8 or 7.2 < ph <= 7.5:
        scores.append(70)
    else:
        scores.append(25)

    # Nitrogen
    if nitrogen >= 100:
        scores.append(100)
    elif nitrogen >= 80:
        scores.append(60)
    else:
        scores.append(25)

    # Phosphorus
    if phosphorus >= 20:
        scores.append(100)
    elif phosphorus >= 15:
        scores.append(60)
    else:
        scores.append(25)

    # Potassium
    if potassium >= 200:
        scores.append(100)
    elif potassium >= 150:
        scores.append(60)
    else:
        scores.append(25)

    # Overall score
    score = round(sum(scores) / len(scores))

    if score >= 85:
        status = "Excellent"
    elif score >= 70:
        status = "Good"
    elif score >= 50:
        status = "Moderate"
    else:
        status = "Poor"

    return {
        "score": score,
        "status": status
    }


# ============================================================
# 5. FARMING RECOMMENDATIONS
# ============================================================

def get_recommendation(prediction):

    recommendations = {

        "Healthy":
            "Soil conditions appear suitable. Continue regular monitoring and maintain balanced irrigation.",

        "Water_Stress":
            "Check soil moisture and irrigation. Provide water according to crop requirements.",

        "Waterlogging":
            "Check field drainage and avoid excessive irrigation. Inspect roots for waterlogging damage.",

        "Acidic_Soil":
            "Confirm soil pH with a soil test. Consult local agricultural guidance about suitable soil amendments.",

        "Alkaline_Soil":
            "Confirm soil pH and nutrient availability. Consult agricultural guidance about suitable amendments.",

        "High_Salinity":
            "Check irrigation water quality and drainage. Consult an agricultural expert about salinity management.",

        "Nitrogen_Deficiency":
            "Check nitrogen levels using a soil test and plan balanced nitrogen application.",

        "Phosphorus_Deficiency":
            "Verify phosphorus availability through soil testing and plan suitable nutrient management.",

        "Potassium_Deficiency":
            "Verify potassium levels and plan suitable potassium nutrient management.",

        "High_Temperature":
            "Monitor field temperature, maintain suitable soil moisture and consider mulching.",

        "Multiple_Issues":
            "Multiple soil conditions need attention. Review the sensor readings and confirm with a laboratory soil test."
    }

    return recommendations.get(
        prediction,
        "Continue monitoring soil conditions."
    )


# ============================================================
# 6. ROOT API
# ============================================================

@app.get("/")
def home():

    return {
        "project": "Smart Banana Farming",
        "status": "API running",
        "version": "2.0.0",
        "model": artifact["model_name"],
        "features": FEATURES
    }


# ============================================================
# 7. HEALTH CHECK API
# ============================================================

@app.get("/health")
def health_check():

    return {
        "status": "healthy",
        "model_loaded": model is not None,
        "firebase_rtdb": rtdb is not None,
        "firestore": firestore_db is not None,
        "timestamp": datetime.now(timezone.utc).isoformat()
    }


# ============================================================
# 8. AI PREDICTION API
# ============================================================

@app.post("/predict")
def predict_soil(
    reading: SoilReading,
    access: dict = Depends(verify_api_access)
):
    try:

        # ----------------------------------------------------
        # 8.1 CONVERT SENSOR INPUT
        # ----------------------------------------------------

        sensor_data = reading.model_dump(by_alias=True)

        device_id = sensor_data.pop("device_id")

        # Check model features
        missing_features = [
            feature for feature in FEATURES
            if feature not in sensor_data
        ]

        if missing_features:
            raise HTTPException(
                status_code=400,
                detail=f"Missing model features: {missing_features}"
            )

        # Maintain exact training feature order
        input_data = pd.DataFrame(
            [[sensor_data[feature] for feature in FEATURES]],
            columns=FEATURES
        )

        # ----------------------------------------------------
        # 8.2 AI PREDICTION
        # ----------------------------------------------------

        probabilities = model.predict_proba(input_data)[0]

        class_names = list(model.classes_)

        sorted_predictions = sorted(
            zip(class_names, probabilities),
            key=lambda item: item[1],
            reverse=True
        )

        # Use the highest-probability class consistently
        prediction = str(sorted_predictions[0][0])

        confidence = round(
            float(sorted_predictions[0][1]) * 100,
            2
        )

        # Top three predictions
        top_predictions = [
            {
                "condition": str(name),
                "probability": round(
                    float(probability) * 100,
                    2
                )
            }
            for name, probability in sorted_predictions[:3]
        ]

        # ----------------------------------------------------
        # 8.3 SOIL HEALTH
        # ----------------------------------------------------

        soil_health = calculate_soil_health(sensor_data)

        # ----------------------------------------------------
        # 8.4 FARMING RECOMMENDATION
        # ----------------------------------------------------

        recommendation = get_recommendation(prediction)

        # ----------------------------------------------------
        # 8.5 TIMESTAMP
        # ----------------------------------------------------

        now = datetime.now(timezone.utc)

        timestamp = now.isoformat()

        # ----------------------------------------------------
        # 8.6 COMPLETE PREDICTION RECORD
        # ----------------------------------------------------

        record = {

            "device_id": device_id,

            "sensor_readings": sensor_data,

            "prediction": prediction,

            "confidence": confidence,

            "top_predictions": top_predictions,

            "soil_health": soil_health,

            "recommendation": recommendation,

            "timestamp": timestamp
        }

        # ----------------------------------------------------
        # 8.7 COMPLETE DASHBOARD DATA
        # ----------------------------------------------------

        dashboard_data = {

            # Seven sensor parameters
            **sensor_data,

            # Device information
            "device_id": device_id,

            "timestamp": timestamp,

            "data_source": "PYTHON_VIRTUAL_SENSOR",

            "pump_status": "SIMULATED",

            # AI prediction
            "predicted_issue": prediction,

            "prediction": prediction,

            "model_probability": confidence,

            "confidence": confidence,

            # Soil health
            "soil_health": soil_health,

            "soil_health_score": soil_health["score"],

            "soil_health_status": soil_health["status"],

            # Recommendation
            "recommendation": recommendation,

            # Top predictions
            "top_predictions": top_predictions
        }

        # ----------------------------------------------------
        # 8.8 SAVE TO FIREBASE REALTIME DATABASE
        # ----------------------------------------------------

        try:

            # Save latest complete sensor reading
            rtdb.child(
                "smart_banana"
            ).child(
                "sensor_readings"
            ).child(
                "latest"
            ).set(dashboard_data)

            # Append one complete historical record
            rtdb.child(
                "smart_banana"
            ).child(
                "sensor_readings"
            ).child(
                "history"
            ).push(dashboard_data)

            # Save latest AI prediction
            rtdb.child(
                "smart_banana"
            ).child(
                "predictions"
            ).child(
                "latest"
            ).set(record)

            rtdb_status = "saved"

            print(
                f"RTDB saved: {prediction} ({confidence}%)"
            )

        except Exception as rtdb_error:

            print(
                "Realtime Database error:",
                str(rtdb_error)
            )

            raise HTTPException(
                status_code=500,
                detail="Realtime Database save failed. Check backend terminal."
            )

        # ----------------------------------------------------
        # 8.9 SAVE TO CLOUD FIRESTORE
        # ----------------------------------------------------

        firestore_status = "saved"

        try:

            # Prediction history collection
            firestore_db.collection(
                "predictions"
            ).add({

                **record,

                "created_at": now
            })

            # Latest device information
            firestore_db.collection(
                "devices"
            ).document(
                device_id
            ).set({

                "device_id": device_id,

                "latest_reading": sensor_data,

                "latest_prediction": prediction,

                "latest_confidence": confidence,

                "latest_soil_health": soil_health,

                "updated_at": now

            }, merge=True)

            # Log deduplicated soil alerts (hourly bucket per device/type)
            ist_hour_key = now.astimezone(IST).strftime("%Y-%m-%dT%H")
            moisture_val = sensor_data.get("Moisture_Percentage")
            if isinstance(moisture_val, (int, float)) and moisture_val < 40:
                log_activity(
                    event_type="LOW_SOIL_MOISTURE",
                    title="Low Soil Moisture Alert",
                    source_id=f"low_moisture:{device_id}:{ist_hour_key}",
                    description=(
                        f"Soil moisture dropped to {moisture_val}% "
                        f"on {device_id}."
                    ),
                    status="Completed",
                    source="Sensor Monitor",
                    occurred_at=now,
                    metadata={
                        "device_id": device_id,
                        "moisture_percentage": moisture_val
                    }
                )

            if prediction != "Healthy":
                log_activity(
                    event_type="SENSOR_ALERT",
                    title=f"AI Soil Alert: {prediction.replace('_', ' ')}",
                    source_id=f"sensor_alert:{device_id}:{prediction}:{ist_hour_key}",
                    description=(
                        f"AI detected {prediction.replace('_', ' ')} "
                        f"({confidence}% confidence). {recommendation}"
                    ),
                    status="Completed",
                    source="AI Soil Monitor",
                    occurred_at=now,
                    metadata={
                        "device_id": device_id,
                        "prediction": prediction,
                        "confidence": confidence,
                        "soil_health_score": soil_health["score"]
                    }
                )

            print("Firestore saved successfully")

        except Exception as firestore_error:

            firestore_status = "failed"

            print(
                "Firestore error:",
                str(firestore_error)
            )

        # ----------------------------------------------------
        # 8.10 API RESPONSE
        # ----------------------------------------------------

        response = {

            "status": "success",

            **record,

            "predicted_issue": prediction,

            "model_probability": confidence,

            "soil_health_score": soil_health["score"],

            "soil_health_status": soil_health["status"],

            "data_source": "PYTHON_VIRTUAL_SENSOR",

            "pump_status": "SIMULATED",

            "database": {

                "realtime_database": rtdb_status,

                "cloud_firestore": firestore_status
            }
        }

        print("-----------------------------------")
        print("SMART BANANA FARMING - AI RESULT")
        print("-----------------------------------")
        print("Device:", device_id)
        print("Prediction:", prediction)
        print("Confidence:", confidence, "%")
        print("Soil Health:", soil_health)
        print("Recommendation:", recommendation)
        print("RTDB:", rtdb_status)
        print("Firestore:", firestore_status)
        print("-----------------------------------")

        return response

    except HTTPException:
        raise

    except Exception as error:

        print("Prediction API error:", str(error))

        raise HTTPException(
            status_code=500,
            detail="Prediction failed. Check backend terminal."
        )


# ============================================================
# 9. API INFORMATION
# ============================================================

@app.get("/api/info")
def api_info():

    return {

        "project": "Smart Banana Farming",

        "model": artifact["model_name"],

        "features": FEATURES,

        "prediction_classes": CLASSES,

        "database": [
            "Firebase Realtime Database",
            "Cloud Firestore"
        ],

        "sensor_type": "Python Virtual Sensor",

        "future_hardware": "ESP32 with Wi-Fi and RS485 Modbus RTU"
    }


# ============================================================
# 10. SERVER STARTUP MESSAGE
# ============================================================

print("===================================")
print("SMART BANANA FARMING API")
print("===================================")
print("Backend initialized successfully")
print("AI model:", artifact["model_name"])
print("Firebase Realtime Database: Ready")
print("Cloud Firestore: Ready")
print("===================================")
