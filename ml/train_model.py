#!/usr/bin/env python3
"""CLI — entraînement Random Forest."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd
from sklearn.metrics import classification_report, confusion_matrix

from ml_core import DEFAULT_OUTPUT, save_model, train_and_evaluate


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--data", type=Path, default=DEFAULT_OUTPUT)
    parser.add_argument("--test-size", type=float, default=0.2)
    args = parser.parse_args()

    if not args.data.exists():
        raise FileNotFoundError(f"{args.data} manquant — lancer clean_data.py ou le notebook.")

    df = pd.read_csv(args.data)
    print("Entrainement en cours...")
    pipe, _X_test, y_test, y_pred, _X_train = train_and_evaluate(df, test_size=args.test_size)
    print(classification_report(y_test, y_pred, target_names=["pas_pluie", "pluie"]))
    print("Matrice de confusion :\n", confusion_matrix(y_test, y_pred))
    path, _ = save_model(pipe)
    print(f"Modele sauvegarde : {path}")


if __name__ == "__main__":
    main()
