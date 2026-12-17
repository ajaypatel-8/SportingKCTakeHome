"""Compare daily forecasts with a saved reference model."""

import numpy as np
import pandas as pd

from team_strength import paths
from team_strength.models.poisson_validation import check_fixtures, paired_se
from team_strength.validation import PROBABILITIES, calibration_table


def replace_reviewed(original, revised):
    """Replace complete flagged days and measure changes on the same fixtures."""
    before = original.loc[original.match_date.isin(revised.match_date)]
    check_fixtures(before, revised)
    before = before.set_index("match_id").loc[revised.match_id]
    after = revised.set_index("match_id")
    for column in ["home_xgf", "home_xga", "away_xgf", "away_xga", "lineup_gap"]:
        if column in original and not np.allclose(before[column], after[column], equal_nan=True):
            raise ValueError(f"Changed forecast inputs for {column}.")
    shifts = 100 * (after[PROBABILITIES] - before[PROBABILITIES]).abs()
    changes = pd.DataFrame({
        "match_date": after.match_date, "mean_abs_pp": shifts.mean(axis=1),
        "max_abs_pp": shifts.max(axis=1), "loss_change": after.log_loss - before.log_loss,
    }).groupby("match_date", as_index=False).agg(
        matches=("loss_change", "size"), mean_abs_pp=("mean_abs_pp", "mean"),
        max_abs_pp=("max_abs_pp", "max"), loss_change=("loss_change", "mean"),
    )
    kept = original.loc[~original.match_id.isin(revised.match_id)]
    combined = pd.concat([kept, revised], ignore_index=True)
    return combined.sort_values(["match_date", "match_id"], ignore_index=True), changes


def load_m2():
    baseline = pd.read_csv(
        paths.PREDICTIONS / "poisson_2025.csv",
        dtype={"match_id": str, "home_team_id": str, "away_team_id": str},
        parse_dates=["match_date", "history_through"],
    )
    daily = pd.read_csv(paths.OUTPUTS / "poisson_2025" / "daily.csv", parse_dates=["match_date"])
    if len(baseline) != 510 or daily.match_date.nunique() != 97:
        raise ValueError("Run validate_poisson.py first to build the full 2025 comparison.")
    return baseline, daily.assign(weight_sum=daily.history_matches)


def appearances(frame):
    """Align neutral ratings and predicted margins with each club's perspective."""
    sides = []
    for side, sign in [("home", 1), ("away", -1)]:
        sides.append(frame[["match_id", "match_date", "log_loss", "brier"]].assign(
            team_id=frame[f"{side}_team_id"], rating=frame[f"{side}_rating"],
            predicted=sign * (frame.home_rate - frame.away_rate),
            observed=sign * (frame.goals_for - frame.goals_against),
        ))
    clubs = pd.concat(sides, ignore_index=True).sort_values(["match_date", "match_id"])
    clubs["game"] = clubs.groupby("team_id").cumcount() + 1
    clubs["period"] = np.where(clubs.game <= 17, "First 17", "Last 17")
    return clubs


def comparison_tables(models, diagnostics, *, benchmark="M2"):
    reference = models[benchmark]
    check_fixtures(reference, *models.values())
    losses = reference.set_index("match_id").log_loss
    rows, clubs, calibration, daily = [], [], [], []
    for name, frame in models.items():
        team_games = appearances(frame).assign(model=name)
        clubs.append(team_games)
        calibration.append(calibration_table(frame).assign(model=name))
        fits = diagnostics[name].assign(model=name)
        daily.append(fits)
        change = frame.log_loss - frame.match_id.map(losses)
        se = paired_se(change, frame.match_date)
        rows.append({
            "model": name, "matches": len(frame), "log_loss": frame.log_loss.mean(),
            f"change_vs_{benchmark.lower()}": change.mean(), "paired_se": se, "brier": frame.brier.mean(),
            "expected_draws": frame.p_draw.sum(), "actual_draws": frame.outcome.eq("draw").sum(),
            "flagged_dates": fits.review.sum(), "fit_minutes": fits.fit_seconds.sum() / 60,
        })
    clubs = pd.concat(clubs, ignore_index=True)
    periods = clubs.groupby(["model", "period"], sort=False).agg(
        appearances=("rating", "size"), log_loss=("log_loss", "mean"),
        brier=("brier", "mean"), rating_sd=("rating", "std"),
    ).reset_index()
    return {
        "comparison": pd.DataFrame(rows), "periods": periods,
        "calibration": pd.concat(calibration, ignore_index=True),
        "daily": pd.concat(daily, ignore_index=True),
        "sporting_kc": clubs.loc[clubs.team_id.astype(str).eq("637")],
    }
