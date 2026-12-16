"""Local artifacts shared by the pipeline stages and review notebooks."""

from pathlib import Path

import pandas as pd

from team_strength import paths

TEAM_MATCHES = "team_matches_2024_2025.parquet"
BASELINE = "league_baseline_2025.csv"
ELO = "elo_candidate_2025.csv"


def write_tables(folder: Path, tables: dict[str, pd.DataFrame]):
    for name, frame in tables.items():
        destination = folder / f"{name}.csv"
        destination.parent.mkdir(parents=True, exist_ok=True)
        frame.to_csv(destination, index=False)


def read_table(name: str) -> pd.DataFrame:
    """Read a saved analysis table while preserving club and match IDs."""
    return pd.read_csv(paths.TABLES / f"{name}.csv", dtype={"team_id": str, "match_id": str})
