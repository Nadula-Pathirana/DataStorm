import pandas as pd
import numpy as np
from pathlib import Path
import joblib
import json

from sklearn.model_selection import KFold, cross_val_score
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler
from sklearn.metrics import mean_squared_error, mean_absolute_error, r2_score

from sklearn.ensemble import RandomForestRegressor
from sklearn.linear_model import Ridge
from xgboost import XGBRegressor

# =========================
# PATHS
# =========================
BASE = Path(__file__).resolve().parents[1]

DATA_PATH = BASE / "data/gold/final_model_input.parquet"
MODEL_DIR = BASE / "models"
OUTPUT_DIR = BASE / "outputs"

MODEL_DIR.mkdir(exist_ok=True)
OUTPUT_DIR.mkdir(exist_ok=True)

ID_COL = "Outlet_ID"
TARGET = "proxy_target"
RANDOM_STATE = 42

# =========================
# LOAD DATA
# =========================
def load_data():
    df = pd.read_parquet(DATA_PATH)
    print("Shape:", df.shape)
    return df

# =========================
# FEATURES
# =========================
def get_features(df):
    return [
        c for c in df.columns
        if c not in [ID_COL, TARGET]
        and not any(x in c.lower() for x in ["flag", "is_", "rejection"])
    ]

# =========================
# PREPROCESSOR
# =========================
def build_preprocessor(X):
    num_cols = X.select_dtypes(include=np.number).columns.tolist()

    return ColumnTransformer([
        ("num", Pipeline([
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler())
        ]), num_cols)
    ])

# =========================
# MODELS
# =========================
def models():
    return {
        "xgb": XGBRegressor(
            n_estimators=300,
            learning_rate=0.05,
            max_depth=6,
            subsample=0.8,
            colsample_bytree=0.8,
            random_state=42,
            n_jobs=-1
        ),

        "rf": RandomForestRegressor(
            n_estimators=200,
            max_depth=12,
            random_state=42,
            n_jobs=-1
        ),

        "ridge": Ridge(alpha=1.0)
    }

# =========================
# CROSS VALIDATION
# =========================
def cross_validate_model(model, X, y, preprocessor):

    pipe = Pipeline([
        ("prep", preprocessor),
        ("model", model)
    ])

    kf = KFold(n_splits=5, shuffle=True, random_state=RANDOM_STATE)

    scores = cross_val_score(
        pipe,
        X,
        y,
        cv=kf,
        scoring="neg_mean_absolute_error",
        n_jobs=-1
    )

    return {
        "MAE_mean": -scores.mean(),
        "MAE_std": scores.std()
    }

# =========================
# TRAIN (CV-BASED)
# =========================
def train(X, y, preprocessor):

    trained = {}
    results = {}

    for name, model in models().items():

        print(f"\n🔍 Running 5-Fold CV for {name}...")

        cv_result = cross_validate_model(model, X, y, preprocessor)

        print(f"{name.upper()} CV Result:", cv_result)

        # Train final model on full dataset
        pipe = Pipeline([
            ("prep", preprocessor),
            ("model", model)
        ])

        pipe.fit(X, y)

        trained[name] = pipe
        results[name] = cv_result

    return trained, results

# =========================
# MAIN
# =========================
def main():

    df = load_data()

    print("\nColumns:", df.columns.tolist())

    if TARGET not in df.columns:
        raise ValueError("❌ proxy_target missing (fix GOLD layer)")

    X = df[get_features(df)]
    y = df[TARGET]

    preprocessor = build_preprocessor(X)

    # =========================
    # TRAIN ALL MODELS (CV)
    # =========================
    models_trained, results = train(X, y, preprocessor)

    # =========================
    # BEST MODEL SELECTION
    # =========================
    best = min(results, key=lambda k: results[k]["MAE_mean"])

    print("\n🏆 BEST MODEL:", best)

    best_model = models_trained[best]

    # =========================
    # SAVE MODELS
    # =========================
    joblib.dump(best_model, MODEL_DIR / "trained_model.pkl")
    joblib.dump(preprocessor, MODEL_DIR / "preprocessor.pkl")

    # =========================
    # FULL DATA PREDICTION
    # =========================
    preds = best_model.predict(X)

    output = pd.DataFrame({
        ID_COL: df[ID_COL],
        "Maximum_Monthly_Liters": np.round(preds, 2)
    })

    output.to_csv(OUTPUT_DIR / "teamname_predictions.csv", index=False)

    # =========================
    # SAVE REPORT
    # =========================
    report = {
        "best_model": best,
        "cv_results": results,
        "target": TARGET,
        "evaluation": "5-Fold Cross Validation (MAE)"
    }

    with open(MODEL_DIR / "model_evaluation_report.json", "w") as f:
        json.dump(report, f, indent=4)

    print("\n✅ PIPELINE COMPLETE (CV-ENHANCED VERSION)")


if __name__ == "__main__":
    main()