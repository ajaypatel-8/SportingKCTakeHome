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


def validation_folder() -> Path:
    """Use reviewed forecasts only when they cover the current flagged fits."""
    original = paths.OUTPUTS / "validation_2026"
    review = original / "review"
    report = review / "sampling_review.csv"
    if not report.exists():
        return original

    keys = ["model", "match_date"]
    daily = pd.read_csv(original / "daily.csv", usecols=keys + ["review"])
    flagged = daily.loc[daily.review, keys].sort_values(keys, ignore_index=True)
    reviewed = pd.read_csv(report, usecols=keys)[keys].sort_values(keys, ignore_index=True)
    return review if not flagged.empty and flagged.equals(reviewed) else original


def write_validation(original, tables, models, *, review_report=None):
    """Publish the review report only after all reviewed forecasts are saved."""
    review = original / "review"
    (review / "sampling_review.csv").unlink(missing_ok=True)
    folder = original if review_report is None else review
    write_tables(folder, tables)
    write_tables(folder / "predictions", models)
    if review_report is not None:
        write_tables(review, {"sampling_review": review_report})


def read_table(name: str) -> pd.DataFrame:
    """Read a saved analysis table while preserving club and match IDs."""
    return pd.read_csv(paths.TABLES / f"{name}.csv", dtype={"team_id": str, "match_id": str})
