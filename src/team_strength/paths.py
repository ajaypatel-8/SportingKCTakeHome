"""Shared paths for the editable project installed by uv sync."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
RAW = DATA / "raw"
STATSBOMB = RAW / "statsbomb"
SKILLCORNER = RAW / "skillcorner"
PROCESSED = DATA / "processed"

OUTPUTS = ROOT / "outputs"
FIGURES = OUTPUTS / "figures"
TABLES = OUTPUTS / "tables"
PREDICTIONS = OUTPUTS / "predictions"
