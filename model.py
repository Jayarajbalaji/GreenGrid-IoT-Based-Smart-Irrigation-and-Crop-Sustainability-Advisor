
# 02_train_model.py

import os
import joblib
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt

from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.calibration import CalibratedClassifierCV

from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    classification_report,
    confusion_matrix,
    ConfusionMatrixDisplay
)

# ==========================================
# CONFIGURATION
# ==========================================

DATASET_FILE = "banana_crop_sensor_dataset.csv"
MODEL_FILE = "banana_soil_model.pkl"

RANDOM_SEED = 42

FEATURES = [
    "Moisture_Percentage",
    "Temperature_C",
    "EC_Value",
    "pH_Level",
    "Nitrogen_mg_kg",
    "Phosphorus_mg_kg",
    "Potassium_mg_kg"
]

TARGET = "Primary_Issue"


# ==========================================
# 1. LOAD DATASET
# ==========================================

print("=" * 55)
print(" SMART BANANA FARMING - MODEL TRAINING")
print("=" * 55)

if not os.path.exists(DATASET_FILE):
    raise FileNotFoundError(
        "Dataset not found! Run 01_create_dataset.py first."
    )

df = pd.read_csv(DATASET_FILE)

print("\nDataset loaded successfully!")
print("Dataset shape:", df.shape)


# ==========================================
# 2. DATA VALIDATION
# ==========================================

required_columns = FEATURES + [TARGET]

missing_columns = [
    col for col in required_columns
    if col not in df.columns
]

if missing_columns:
    raise ValueError(
        f"Missing columns: {missing_columns}"
    )

df = df.dropna(subset=[TARGET]).copy()

X = df[FEATURES].apply(
    pd.to_numeric,
    errors="coerce"
)

y = df[TARGET]

if X.isna().all(axis=1).any():
    print("Warning: Rows with all missing sensor values detected.")

if y.nunique() < 2:
    raise ValueError("At least two target classes are required.")

if y.value_counts().min() < 6:
    raise ValueError(
        "Each class needs at least six records for calibration."
    )

print("\nClass Distribution:")
print(y.value_counts())


# ==========================================
# 3. TRAIN / TEST SPLIT
# ==========================================

X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.20,
    random_state=RANDOM_SEED,
    stratify=y
)

print("\nDATA SPLIT")
print("-" * 35)

print("Training records:", len(X_train))
print("Testing records:", len(X_test))


# ==========================================
# 4. BASE RANDOM FOREST PIPELINE
# ==========================================

base_model = Pipeline([

    (
        "imputer",
        SimpleImputer(strategy="median")
    ),

    (
        "classifier",
        RandomForestClassifier(

            n_estimators=400,

            max_depth=18,

            min_samples_split=4,

            min_samples_leaf=2,

            max_features="sqrt",

            class_weight="balanced_subsample",

            random_state=RANDOM_SEED,

            n_jobs=-1
        )
    )
])


# ==========================================
# 5. PROBABILITY CALIBRATION
# ==========================================

print("\nCreating calibrated Random Forest...")

model = CalibratedClassifierCV(
    estimator=base_model,
    method="sigmoid",
    cv=5,
    ensemble=True
)


# ==========================================
# 6. TRAIN MODEL
# ==========================================

print("\nTraining Random Forest Model...")

model.fit(X_train, y_train)

print("Training completed successfully!")


# ==========================================
# 7. PREDICTION
# ==========================================

print("\nTesting model...")

y_pred = model.predict(X_test)


# ==========================================
# 8. MODEL PERFORMANCE
# ==========================================

accuracy = accuracy_score(y_test, y_pred)

precision = precision_score(
    y_test,
    y_pred,
    average="weighted",
    zero_division=0
)

recall = recall_score(
    y_test,
    y_pred,
    average="weighted",
    zero_division=0
)

f1 = f1_score(
    y_test,
    y_pred,
    average="weighted",
    zero_division=0
)

print("\n" + "=" * 55)
print(" MODEL PERFORMANCE RESULTS")
print("=" * 55)

print(f"Accuracy  : {accuracy * 100:.2f}%")
print(f"Precision : {precision * 100:.2f}%")
print(f"Recall    : {recall * 100:.2f}%")
print(f"F1 Score  : {f1 * 100:.2f}%")


# ==========================================
# 9. CLASSIFICATION REPORT
# ==========================================

report = classification_report(
    y_test,
    y_pred,
    zero_division=0
)

print("\nCLASSIFICATION REPORT")
print("-" * 55)

print(report)


# ==========================================
# 10. CONFUSION MATRIX
# ==========================================

classes = model.classes_

cm = confusion_matrix(
    y_test,
    y_pred,
    labels=classes
)

fig, ax = plt.subplots(figsize=(13, 10))

disp = ConfusionMatrixDisplay(
    confusion_matrix=cm,
    display_labels=classes
)

disp.plot(
    ax=ax,
    cmap="Blues",
    xticks_rotation=45,
    colorbar=False,
    values_format="d"
)

plt.title(
    "Banana Soil Classification - Calibrated Confusion Matrix"
)

plt.tight_layout()

plt.savefig(
    "banana_confusion_matrix.png",
    dpi=300
)

plt.close()

print("Confusion matrix saved!")


# ==========================================
# 11. FEATURE IMPORTANCE
# ==========================================

importance_values = []

for calibrated_model in model.calibrated_classifiers_:

    fitted_pipeline = calibrated_model.estimator

    classifier = fitted_pipeline.named_steps["classifier"]

    importance_values.append(
        classifier.feature_importances_
    )

average_importance = np.mean(
    importance_values,
    axis=0
)

importance = pd.DataFrame({

    "Sensor_Parameter": FEATURES,

    "Importance": average_importance

}).sort_values(
    by="Importance",
    ascending=False
)

print("\nSENSOR FEATURE IMPORTANCE")
print("-" * 55)

print(importance.to_string(index=False))


# ==========================================
# 12. FEATURE IMPORTANCE CHART
# ==========================================

plt.figure(figsize=(11, 6))

plt.bar(
    importance["Sensor_Parameter"],
    importance["Importance"]
)

plt.title(
    "Banana Soil Sensor Feature Importance"
)

plt.xlabel("Sensor Parameters")

plt.ylabel("Importance Score")

plt.xticks(
    rotation=40,
    ha="right"
)

plt.tight_layout()

plt.savefig(
    "banana_feature_importance.png",
    dpi=300
)

plt.close()

print("Feature importance saved!")


# ==========================================
# 13. SAVE TRAINED MODEL
# ==========================================

joblib.dump(

    {
        "model": model,

        "features": FEATURES,

        "classes": list(classes),

        "target": TARGET,

        "model_name": "Calibrated Random Forest",

        "random_state": RANDOM_SEED

    },

    MODEL_FILE

)

print("\nTrained model saved:", MODEL_FILE)


# ==========================================
# 14. SAVE MODEL RESULTS
# ==========================================

with open(
    "model_results.txt",
    "w",
    encoding="utf-8"
) as file:

    file.write(
        "SMART BANANA FARMING - MODEL RESULTS\n"
    )

    file.write("=" * 50 + "\n\n")

    file.write(f"Total records: {len(df)}\n")

    file.write(f"Training records: {len(X_train)}\n")

    file.write(f"Testing records: {len(X_test)}\n\n")

    file.write(f"Accuracy: {accuracy * 100:.2f}%\n")

    file.write(f"Precision: {precision * 100:.2f}%\n")

    file.write(f"Recall: {recall * 100:.2f}%\n")

    file.write(f"F1 Score: {f1 * 100:.2f}%\n\n")

    file.write("CLASSIFICATION REPORT\n")

    file.write(report)

    file.write("\nFEATURE IMPORTANCE\n")

    file.write(importance.to_string(index=False))


print("Model results saved!")


# ==========================================
# FINAL STATUS
# ==========================================

print("\n" + "=" * 55)

print(" CALIBRATED MODEL TRAINING COMPLETED!")

print("=" * 55)

print("\nGenerated files:")

print("1. banana_soil_model.pkl")

print("2. banana_confusion_matrix.png")

print("3. banana_feature_importance.png")

print("4. model_results.txt")
