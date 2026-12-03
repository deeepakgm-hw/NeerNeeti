"""Training pipeline for soil photo moisture estimation (Tier B).

This script trains a regression model to predict wetness index from soil photo features.
It uses leave-one-soil-out and leave-one-lighting-out cross-validation.

Labels are a PROXY (water added per 100 g of air-dried soil), NOT true gravimetric moisture.
Say so in all docs.

Usage:
    python ml/train_soil_photo.py --data-dir /path/to/dataset --output-dir backend/app/models
"""

import argparse
import json
import os
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.linear_model import Ridge
from sklearn.svm import SVR
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.model_selection import LeaveOneGroupOut
from sklearn.metrics import mean_absolute_error, r2_score
from sklearn.preprocessing import StandardScaler
import joblib

# Add backend to path for importing extract_features
sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "backend"))
from app.engine.soil_photo import extract_features


def load_dataset(data_dir: Path):
    """Load images and labels from dataset directory.

    Expected structure:
        data_dir/
            images/
                {soil}-{level}-{light}-{phone}-{shot}.jpg
            labels.csv  (columns: filename, soil, level_g_water_per_100g_airdried, light, phone, shot)
    """
    labels_path = data_dir / "labels.csv"
    if not labels_path.exists():
        raise FileNotFoundError(f"labels.csv not found in {data_dir}")

    df = pd.read_csv(labels_path)
    required_cols = ["filename", "soil", "level_g_water_per_100g_airdried", "light", "phone", "shot"]
    for col in required_cols:
        if col not in df.columns:
            raise ValueError(f"Missing required column: {col}")

    images_dir = data_dir / "images"
    if not images_dir.exists():
        raise FileNotFoundError(f"images/ directory not found in {data_dir}")

    # Extract features for each image
    features_list = []
    labels_list = []
    groups_soil = []
    groups_light = []

    for _, row in df.iterrows():
        img_path = images_dir / row["filename"]
        if not img_path.exists():
            print(f"Warning: image not found: {img_path}")
            continue

        with open(img_path, "rb") as f:
            image_bytes = f.read()

        features = extract_features(image_bytes)
        features_list.append(features)
        labels_list.append(row["level_g_water_per_100g_airdried"])
        groups_soil.append(row["soil"])
        groups_light.append(row["light"])

    X = pd.DataFrame(features_list)
    y = np.array(labels_list)
    groups_soil = np.array(groups_soil)
    groups_light = np.array(groups_light)

    return X, y, groups_soil, groups_light, df


def evaluate_model(model, X, y, groups, group_type="soil"):
    """Evaluate model using leave-one-group-out cross-validation."""
    logo = LeaveOneGroupOut()
    y_pred = np.zeros_like(y, dtype=float)

    for train_idx, test_idx in logo.split(X, y, groups):
        X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
        y_train, y_test = y[train_idx], y[test_idx]

        scaler = StandardScaler()
        X_train_scaled = scaler.fit_transform(X_train)
        X_test_scaled = scaler.transform(X_test)

        model.fit(X_train_scaled, y_train)
        y_pred[test_idx] = model.predict(X_test_scaled)

    mae = mean_absolute_error(y, y_pred)
    r2 = r2_score(y, y_pred)

    # 3-class accuracy (Dry < 0.33, Moist 0.33-0.66, Wet > 0.66)
    # Normalize labels to [0,1] based on max water added
    y_norm = y / y.max() if y.max() > 0 else y
    y_pred_norm = y_pred / y.max() if y.max() > 0 else y_pred

    def to_class(val):
        if val < 0.33:
            return 0  # Dry
        elif val <= 0.66:
            return 1  # Moist
        else:
            return 2  # Wet

    y_classes = np.array([to_class(v) for v in y_norm])
    pred_classes = np.array([to_class(v) for v in y_pred_norm])
    accuracy = np.mean(y_classes == pred_classes)

    # Confusion matrix
    from sklearn.metrics import confusion_matrix
    cm = confusion_matrix(y_classes, pred_classes, labels=[0, 1, 2])

    return {
        "mae": float(mae),
        "r2": float(r2),
        "accuracy_3class": float(accuracy),
        "confusion_matrix": cm.tolist(),
    }


def baseline_mean(y, groups):
    """Baseline: predict training mean."""
    logo = LeaveOneGroupOut()
    y_pred = np.zeros_like(y, dtype=float)

    for train_idx, test_idx in logo.split(np.zeros((len(y), 1)), y, groups):
        y_train = y[train_idx]
        y_pred[test_idx] = np.mean(y_train)

    mae = mean_absolute_error(y, y_pred)
    r2 = r2_score(y, y_pred)
    return {"mae": float(mae), "r2": float(r2)}


def main():
    parser = argparse.ArgumentParser(description="Train soil photo moisture model")
    parser.add_argument("--data-dir", type=str, required=True, help="Path to dataset directory")
    parser.add_argument("--output-dir", type=str, default="backend/app/models", help="Output directory for model and metrics")
    args = parser.parse_args()

    data_dir = Path(args.data_dir)
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    print("Loading dataset...")
    X, y, groups_soil, groups_light, df = load_dataset(data_dir)
    print(f"Loaded {len(X)} samples from {len(df['soil'].unique())} soils and {len(df['light'].unique())} lighting conditions")

    # Define candidate models
    models = {
        "Ridge": Ridge(alpha=1.0),
        "SVR": SVR(kernel="rbf", C=1.0, epsilon=0.1),
        "GradientBoosting": GradientBoostingRegressor(n_estimators=100, max_depth=3, random_state=42),
    }

    # Baselines
    print("\n=== Baselines ===")
    baseline_mean_soil = baseline_mean(y, groups_soil)
    print(f"Predict mean (leave-one-soil-out): MAE={baseline_mean_soil['mae']:.4f}, R²={baseline_mean_soil['r2']:.4f}")

    # Evaluate each model with leave-one-soil-out
    print("\n=== Leave-One-Soil-Out Evaluation ===")
    results_soil = {}
    for name, model in models.items():
        res = evaluate_model(model, X, y, groups_soil, "soil")
        results_soil[name] = res
        print(f"{name}: MAE={res['mae']:.4f}, R²={res['r2']:.4f}, 3-class Acc={res['accuracy_3class']:.4f}")
        print(f"  Confusion Matrix: {res['confusion_matrix']}")

    # Evaluate each model with leave-one-lighting-out
    print("\n=== Leave-One-Lighting-Out Evaluation ===")
    results_light = {}
    for name, model in models.items():
        res = evaluate_model(model, X, y, groups_light, "light")
        results_light[name] = res
        print(f"{name}: MAE={res['mae']:.4f}, R²={res['r2']:.4f}, 3-class Acc={res['accuracy_3class']:.4f}")
        print(f"  Confusion Matrix: {res['confusion_matrix']}")

    # Determine best model
    best_model_name = min(results_soil, key=lambda k: results_soil[k]["mae"])
    best_mae = results_soil[best_model_name]["mae"]
    baseline_mae = baseline_mean_soil["mae"]

    print(f"\n=== Best Model: {best_model_name} (MAE={best_mae:.4f}) ===")
    print(f"Baseline MAE: {baseline_mae:.4f}")

    # Decision: ship only if clearly beats baseline
    if best_mae >= baseline_mae * 0.95:
        print("\nWARNING: Best model does NOT clearly beat baseline. Keeping calibration-only mode.")
        print("Do NOT ship Tier B model.")
        # Save metrics anyway for transparency
        metrics = {
            "mode": "calibration-only",
            "reason": "Model does not clearly beat baseline in leave-one-group-out evaluation",
            "leave_one_soil_out": results_soil,
            "leave_one_lighting_out": results_light,
            "baseline_mean": baseline_mean_soil,
            "best_model": best_model_name,
            "best_mae": best_mae,
            "baseline_mae": baseline_mae,
            "dataset_size": len(X),
            "n_soils": len(df["soil"].unique()),
            "n_lighting": len(df["light"].unique()),
            "label_note": "Labels are proxy (water added per 100g air-dried soil), not true gravimetric moisture",
        }
        metrics_path = output_dir / "soil_photo_metrics.json"
        with open(metrics_path, "w") as f:
            json.dump(metrics, f, indent=2)
        print(f"Metrics saved to {metrics_path}")
        return

    # Train final model on all data
    print("\nTraining final model on all data...")
    final_model = models[best_model_name]
    scaler = StandardScaler()
    X_scaled = scaler.fit_transform(X)
    final_model.fit(X_scaled, y)

    # Save model and scaler
    model_path = output_dir / "soil_photo_model.joblib"
    joblib.dump({"model": final_model, "scaler": scaler, "feature_names": list(X.columns)}, model_path)
    print(f"Model saved to {model_path}")

    # Save metrics
    metrics = {
        "mode": "trained",
        "best_model": best_model_name,
        "leave_one_soil_out": results_soil,
        "leave_one_lighting_out": results_light,
        "baseline_mean": baseline_mean_soil,
        "best_mae": best_mae,
        "baseline_mae": baseline_mae,
        "dataset_size": len(X),
        "n_soils": len(df["soil"].unique()),
        "n_lighting": len(df["light"].unique()),
        "label_note": "Labels are proxy (water added per 100g air-dried soil), not true gravimetric moisture",
    }
    metrics_path = output_dir / "soil_photo_metrics.json"
    with open(metrics_path, "w") as f:
        json.dump(metrics, f, indent=2)
    print(f"Metrics saved to {metrics_path}")

    print("\nDone! Model is ready for integration (SP-6).")


if __name__ == "__main__":
    main()
