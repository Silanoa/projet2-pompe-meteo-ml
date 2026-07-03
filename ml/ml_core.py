"""Fonctions partagées ML."""

from __future__ import annotations

import json
from pathlib import Path

import joblib
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import classification_report, confusion_matrix
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_INPUT = ROOT.parent / "weatherHistory.csv"
DEFAULT_OUTPUT = ROOT / "data" / "weather_clean.csv"
MODEL_DIR = ROOT / "models"
MODEL_PATH = MODEL_DIR / "rain_classifier.joblib"
META_PATH = MODEL_DIR / "model_meta.json"

FEATURE_COLUMNS = [
    "Temperature (C)",
    "Apparent Temperature (C)",
    "Humidity",
    "Wind Speed (km/h)",
    "Wind Bearing (degrees)",
    "Visibility (km)",
    "Pressure (millibars)",
]
TARGET_COLUMN = "will_rain"


def clean_weather(df: pd.DataFrame) -> pd.DataFrame:
    df = df.copy()
    df.columns = [c.strip() for c in df.columns]
    df[TARGET_COLUMN] = (df["Precip Type"].str.lower() == "rain").astype(int)
    subset = FEATURE_COLUMNS + [TARGET_COLUMN]
    df = df.dropna(subset=subset)
    if "Loud Cover" in df.columns:
        df["Loud Cover"] = df["Loud Cover"].fillna(0.0)
    if "Formatted Date" in df.columns:
        df["timestamp"] = pd.to_datetime(df["Formatted Date"], utc=True, errors="coerce")
        df = df.dropna(subset=["timestamp"])
    return df


def load_raw_csv(path: Path = DEFAULT_INPUT, sample: int = 0) -> pd.DataFrame:
    if not path.exists():
        raise FileNotFoundError(f"Dataset introuvable : {path}")
    return pd.read_csv(path, nrows=sample if sample > 0 else None)


def export_clean_csv(df: pd.DataFrame, path: Path = DEFAULT_OUTPUT) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(path, index=False)
    return path


def build_pipeline() -> Pipeline:
    preprocessor = ColumnTransformer(
        [("scale", StandardScaler(), FEATURE_COLUMNS)],
        remainder="drop",
    )
    clf = RandomForestClassifier(
        n_estimators=120,
        max_depth=12,
        min_samples_leaf=5,
        class_weight="balanced",
        random_state=42,
        n_jobs=-1,
    )
    return Pipeline([("prep", preprocessor), ("clf", clf)])


def train_and_evaluate(
    df: pd.DataFrame,
    test_size: float = 0.2,
) -> tuple[Pipeline, pd.DataFrame, pd.Series, pd.Series, pd.Series]:
    X = df[FEATURE_COLUMNS]
    y = df[TARGET_COLUMN]
    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=test_size, random_state=42, stratify=y
    )
    pipe = build_pipeline()
    pipe.fit(X_train, y_train)
    y_pred = pipe.predict(X_test)
    return pipe, X_test, y_test, pd.Series(y_pred, index=y_test.index), X_train


def save_model(pipe: Pipeline) -> tuple[Path, Path]:
    MODEL_DIR.mkdir(parents=True, exist_ok=True)
    joblib.dump(pipe, MODEL_PATH)
    meta = {
        "features": FEATURE_COLUMNS,
        "target": TARGET_COLUMN,
        "model": "RandomForestClassifier",
        "classes": {"0": "pas_pluie/neige", "1": "pluie"},
        "irrigation_rule": "pompe ON si pas de pluie prevue ET humidite locale < seuil",
    }
    META_PATH.write_text(json.dumps(meta, indent=2, ensure_ascii=False), encoding="utf-8")
    return MODEL_PATH, META_PATH


def load_model() -> Pipeline:
    if not MODEL_PATH.exists():
        raise FileNotFoundError(
            "Modèle absent. Exécuter le notebook pipeline_meteo_ml.ipynb (section entraînement)."
        )
    return joblib.load(MODEL_PATH)


def predict_row(model: Pipeline, row: dict) -> dict:
    X = pd.DataFrame([{f: row[f] for f in FEATURE_COLUMNS}])
    proba = model.predict_proba(X)[0]
    label = int(model.predict(X)[0])
    return {
        "will_rain": bool(label),
        "rain_probability": float(proba[1]),
        "pump_should_run": not bool(label),
    }


def feature_importances(pipe: Pipeline) -> pd.Series:
    clf: RandomForestClassifier = pipe.named_steps["clf"]
    return pd.Series(clf.feature_importances_, index=FEATURE_COLUMNS).sort_values(ascending=True)
