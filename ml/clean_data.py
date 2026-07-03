#!/usr/bin/env python3
"""CLI — nettoyage weatherHistory.csv."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from ml_core import (
    DEFAULT_INPUT,
    DEFAULT_OUTPUT,
    TARGET_COLUMN,
    clean_weather,
    export_clean_csv,
    load_raw_csv,
)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--input", type=DEFAULT_INPUT.__class__, default=DEFAULT_INPUT)
    parser.add_argument("--output", type=DEFAULT_OUTPUT.__class__, default=DEFAULT_OUTPUT)
    parser.add_argument("--sample", type=int, default=0, help="Limiter N lignes (0 = tout)")
    args = parser.parse_args()

    print(f"Lecture {args.input}...")
    raw = load_raw_csv(args.input, sample=args.sample)
    clean = clean_weather(raw)
    export_clean_csv(clean, args.output)
    print(f"Lignes conservees : {len(clean):,}")
    print(f"Part de pluie : {clean[TARGET_COLUMN].mean():.1%}")
    print(f"Export : {args.output}")


if __name__ == "__main__":
    main()
