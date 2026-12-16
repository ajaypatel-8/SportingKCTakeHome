"""Daily forecast splits and three-outcome scoring for one model at a time."""

import numpy as np
import pandas as pd

OUTCOMES = ("home", "draw", "away")
PROBABILITIES = [f"p_{label}" for label in OUTCOMES]


def daily_splits(games: pd.DataFrame, season: int):
    """Yield prior results and the day's schedule from one row per fixture."""
    if not games.match_id.is_unique or games.match_date.isna().any():
        raise ValueError("Expected unique fixtures with known dates.")
    dates = games.match_date.dt.normalize()
    target = games.season.eq(season)
    if not target.any():
        raise ValueError(f"No fixtures for {season}.")
    schedule = ["match_id", "season", "match_date", "home_team_id", "away_team_id", "neutral_ground"]
    for day, batch in games.loc[target].groupby(dates.loc[target], sort=True):
        history = games.loc[dates < day].sort_values(["match_date", "match_id"])
        if history.empty:
            raise ValueError(f"No history before {day.date()}.")
        yield history, batch[schedule].copy()


def score_predictions(predictions: pd.DataFrame) -> pd.DataFrame:
    """Add natural-log loss and summed multiclass Brier score per fixture."""
    if predictions.empty or not predictions.match_id.is_unique:
        raise ValueError("Expected one prediction per fixture.")
    probabilities = predictions[PROBABILITIES].to_numpy(dtype=float)
    if not (np.isfinite(probabilities) & (probabilities >= 0) & (probabilities <= 1)).all():
        raise ValueError("Probabilities must be finite and between zero and one.")
    if not np.allclose(probabilities.sum(axis=1), 1, atol=1e-9, rtol=0):
        raise ValueError("Probabilities must sum to one.")
    actual = pd.Categorical(predictions.outcome, categories=OUTCOMES).codes
    if (actual < 0).any():
        raise ValueError("Expected home, draw or away as the observed outcome.")
    observed = np.eye(3)[actual]
    # Assigning zero probability to the observed result incurs infinite loss.
    with np.errstate(divide="ignore"):
        loss = -np.log(probabilities[np.arange(len(actual)), actual])
    return predictions.assign(
        log_loss=loss, brier=((probabilities - observed) ** 2).sum(axis=1)
    )


def calibration_table(scored: pd.DataFrame) -> pd.DataFrame:
    """Summarize each outcome in fixed ten-percentage-point forecast bins."""
    rows = []
    for label in OUTCOMES:
        p = scored[f"p_{label}"]
        bins = (p * 10).astype(int).clip(upper=9)
        frame = pd.DataFrame({"forecast": p, "observed": scored.outcome.eq(label)})
        summary = frame.groupby(bins).agg(
            matches=("forecast", "size"), forecast=("forecast", "mean"),
            observed=("observed", "mean"),
        )
        summary["outcome"] = label
        summary["lower_bound"] = summary.index / 10
        rows.append(summary)
    return pd.concat(rows, ignore_index=True)
