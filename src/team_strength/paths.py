"""Shared paths for the editable project installed by uv sync."""

from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data"
RAW = DATA / "raw"
STATSBOMB = RAW / "statsbomb"
SKILLCORNER = RAW / "skillcorner"
INTERIM = DATA / "interim"
PROCESSED = DATA / "processed"

OUTPUTS = ROOT / "outputs"
FIGURES = OUTPUTS / "figures"
TABLES = OUTPUTS / "tables"
MODELS = OUTPUTS / "models"
PREDICTIONS = OUTPUTS / "predictions"
DIAGNOSTICS = OUTPUTS / "diagnostics"
