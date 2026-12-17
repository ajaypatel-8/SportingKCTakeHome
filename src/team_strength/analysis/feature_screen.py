"""Screen one additional team statistic at a time before deciding on M4b."""

import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.metrics import root_mean_squared_error

from team_strength.analysis.persistence import number_games
from team_strength.data.validation import SIDE

METRICS = {
    "obv_pass": "Pass OBV",
    "obv_dribble_carry": "Dribble and carry OBV",
    "deep_completions": "Deep completions",
    "passes_inside_box": "Passes inside the box",
    "op_xg": "Open-play xG",
    "sp_xg": "Set-piece xG",
    "transition_xg": "Transition xG",
}


def season_halves(sides, teams, direction):
    """Keep the development schedule and attach either created or conceded stats."""
    suffix = {"for": "", "against": "_conceded"}[direction]
    names = {f"team_match_{key}{suffix}": label for key, label in METRICS.items()}
    rows = sides.merge(teams[SIDE + list(names)], on=SIDE, how="left", validate="1:1")
    rows = rows.rename(columns=names)
    rows["Progression OBV"] = rows["Pass OBV"] + rows["Dribble and carry OBV"]
    cols = [f"goals_{direction}", f"npxg_{direction}", "Progression OBV", *names.values()]
    if not np.isfinite(rows[cols].to_numpy()).all():
        raise ValueError("Incomplete team statistics in the development schedule.")
    club = ["season", "team_id"]
    if not rows.groupby(club).size().eq(34).all():
        raise ValueError("Expected 34 matches per club-season.")
    first = rows.game_no.le(17)
    return tuple(rows.loc[mask].groupby(club)[cols].mean() for mask in (first, ~first))


def partial_r(x, y, controls):
    """Correlate the variation left in both variables after linear adjustment."""
    values = np.column_stack([x, y])
    residuals = values - LinearRegression().fit(controls, values).predict(controls)
    if np.isclose(residuals.std(axis=0), 0).any():
        return np.nan
    return np.corrcoef(residuals.T)[0, 1]


def transfer_rmse(x, y):
    """Learn the first-to-second-half relationship in 2024 and score it in 2025."""
    fit = LinearRegression().fit(x.loc[2024], y.loc[2024])
    return root_mean_squared_error(y.loc[2025], fit.predict(x.loc[2025]))


def screen_features(sides, teams):
    ordered = number_games(sides)
    records = []
    for direction in ("for", "against"):
        early, late = season_halves(ordered, teams, direction)
        goals, xg = f"goals_{direction}", f"npxg_{direction}"
        controls = early[[goals, xg]]
        target = late[goals]
        baseline = transfer_rmse(controls, target)
        for feature in early.columns.drop([goals, xg]):
            x = early[feature]
            score = transfer_rmse(early[[goals, xg, feature]], target)
            row = {
                "direction": direction, "feature": feature,
                "repeat_r": x.corr(late[feature]), "future_goals_r": x.corr(target),
                "npxg_r": x.corr(early[xg]), "baseline_rmse": baseline,
                "feature_rmse": score, "delta_rmse": score - baseline,
            }
            for year in (2024, 2025):
                row[f"partial_r_{year}"] = partial_r(
                    x.loc[year], target.loc[year], controls.loc[year]
                )
            records.append(row)
    return pd.DataFrame(records)
