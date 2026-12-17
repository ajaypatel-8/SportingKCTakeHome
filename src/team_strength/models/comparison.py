"""Compare daily forecasts with a saved reference model."""

import numpy as np
import pandas as pd

from team_strength import paths
from team_strength.models.poisson_validation import check_fixtures
from team_strength.validation import calibration_table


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
        # Cluster paired loss differences by forecast date, allowing unequal batch sizes.
        residuals = (change - change.mean()).groupby(frame.match_date).sum()
        n = len(residuals)
        se = np.sqrt(residuals.pow(2).sum() * n / (n - 1)) / len(frame)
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
