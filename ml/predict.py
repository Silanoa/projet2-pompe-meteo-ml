#!/usr/bin/env python3
"""CLI — prédiction sur une ligne du CSV nettoyé."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import pandas as pd

from ml_core import DEFAULT_OUTPUT, FEATURE_COLUMNS, load_model, predict_row


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--row-index", type=int, default=-1)
    parser.add_argument("--data", type=Path, default=DEFAULT_OUTPUT)
    args = parser.parse_args()

    model = load_model()
    df = pd.read_csv(args.data)
    idx = args.row_index if args.row_index >= 0 else len(df) - 1
    row = df.iloc[idx]
    sample = {f: row[f] for f in FEATURE_COLUMNS}
    result = predict_row(model, sample)
    print(f"Ligne {idx} — conditions : {sample}")
    print(json.dumps(result, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()
