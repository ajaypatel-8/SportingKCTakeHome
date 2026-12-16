"""M0 uses the same league outcome frequencies for every fixture on a date."""

import pandas as pd

from team_strength.validation import OUTCOMES, PROBABILITIES, daily_splits, score_predictions


def league_baseline(history: pd.DataFrame, schedule: pd.DataFrame) -> pd.DataFrame:
    """Estimate home, draw and away probabilities from all prior results."""
    if history.empty or not history.outcome.isin(OUTCOMES).all():
        raise ValueError("Expected completed matches with known outcomes.")
    rates = history.outcome.value_counts(normalize=True)
    return schedule.assign(
        model="league_baseline",
        history_through=history.match_date.max(),
        history_matches=len(history),
        **{f"p_{label}": rates.get(label, 0.0) for label in OUTCOMES},
    )


def evaluate_baseline(games, season=2025):
    """Return scored forecasts and the tables for reviewing the daily cutoff."""
    forecasts = []
    for history, schedule in daily_splits(games, season=season):
        forecasts.append(league_baseline(history, schedule))

    predictions = pd.concat(forecasts, ignore_index=True)
    expected = games.loc[games.season.eq(season), ["match_id", "outcome"]]
    assert predictions.match_id.is_unique and set(predictions.match_id) == set(expected.match_id)
    assert (predictions.history_through < predictions.match_date).all()

    daily = predictions.groupby("match_date")
    assert daily[PROBABILITIES].nunique().eq(1).all().all()
    audit = daily[["history_through", "history_matches", *PROBABILITIES]].first()
    audit["fixtures"] = daily.size()
    initial = (games.match_date < audit.index.min()).sum()
    assert audit.history_matches.eq(initial + audit.fixtures.cumsum() - audit.fixtures).all()

    scored = score_predictions(predictions.merge(expected, on="match_id", validate="1:1"))
    summary = scored.groupby(["model", "season"], as_index=False).agg(
        matches=("match_id", "size"), log_loss=("log_loss", "mean"), brier=("brier", "mean")
    )
    rates = scored[PROBABILITIES].set_axis(OUTCOMES, axis=1)
    calibration = rates.agg(["min", "mean", "max"]).T.rename(columns={"mean": "forecast"})
    observed = scored.outcome.value_counts(normalize=True)
    calibration["observed"] = observed.reindex(OUTCOMES, fill_value=0)
    calibration["gap_pp"] = 100 * (calibration.observed - calibration.forecast)
    calibration = calibration.rename_axis("outcome").reset_index()
    opening = games.loc[games.match_date < audit.index.min()]
    counts = pd.crosstab(opening.season, opening.outcome).reindex(columns=OUTCOMES, fill_value=0)
    return scored, {
        "scores": summary, "calibration": calibration,
        "daily": audit.reset_index(), "opening": counts.reset_index(),
    }
