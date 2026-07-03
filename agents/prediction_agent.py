"""Agent de prediction meteo — charge le modele et predit la pluie."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import joblib
import pandas as pd

logger = logging.getLogger(__name__)

ROOT = Path(__file__).resolve().parents[1]
MODEL_PATH = ROOT / "models" / "rain_classifier.joblib"
META_PATH = ROOT / "models" / "model_meta.json"
DEFAULT_DATA = ROOT / "data" / "weather_clean.csv"


class PredictionAgent:
    def __init__(self) -> None:
        if not MODEL_PATH.exists():
            raise FileNotFoundError(
                "Modele manquant. Executer : python ml/clean_data.py && python ml/train_model.py"
            )
        self.model = joblib.load(MODEL_PATH)
        self.meta = json.loads(META_PATH.read_text(encoding="utf-8"))
        self.features = self.meta["features"]
        self._df: pd.DataFrame | None = None

    def load_dataset(self) -> pd.DataFrame:
        if self._df is None:
            self._df = pd.read_csv(DEFAULT_DATA)
        return self._df

    def predict_from_row_index(self, index: int = -1) -> dict:
        df = self.load_dataset()
        row = df.iloc[index]
        return self.predict_from_conditions({f: float(row[f]) for f in self.features})

    def predict_from_conditions(self, conditions: dict) -> dict:
        X = pd.DataFrame([{f: conditions[f] for f in self.features}])
        proba = self.model.predict_proba(X)[0]
        will_rain = bool(self.model.predict(X)[0])
        result = {
            "will_rain": will_rain,
            "rain_probability": round(float(proba[1]), 4),
            "pump_should_run": not will_rain,
            "conditions": conditions,
        }
        logger.info(
            "pluie=%s proba=%.2f pompe_recommandee=%s",
            will_rain,
            proba[1],
            "ON" if result["pump_should_run"] else "OFF",
        )
        return result
