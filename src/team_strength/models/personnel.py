"""M5 · Confirmed starting lineups relative to recent team selections."""

import pandas as pd

from team_strength import paths
from team_strength.analysis.lineups import appearances, lineup_features
from team_strength.models.poisson_validation import check_fixtures
from team_strength.validation import PROBABILITIES, score_predictions


def prematch_gap(sides, lineups, players, *, season=2025):
    rows = appearances(sides, lineups, players, season=season)
    history = rows.loc[rows.obv.notna() & rows.minutes.gt(0)]
    features = lineup_features(sides, rows.loc[rows.starts], history)
    changes = features.pivot(index="match_id", columns="side", values="delta")
    return changes.home - changes.away


def load_m4():
    forecasts = pd.read_csv(
        paths.PREDICTIONS / "poisson_npxg_2025.csv",
        dtype={"match_id": str, "home_team_id": str, "away_team_id": str},
        parse_dates=["match_date", "history_through"],
    )
    daily = pd.read_csv(paths.OUTPUTS / "npxg_2025" / "daily.csv", parse_dates=["match_date"])
    fits = daily.loc[daily.model.eq("M4")]
    if len(forecasts) != 510 or fits.match_date.nunique() != 97:
        raise ValueError("Run validate_npxg.py first to build the full M4 comparison.")
    return forecasts, fits


def evaluate_lineups(forecasts, baseline):
    """Use saved M4 for missing gaps. Measure revisions on comparable games only."""
    check_fixtures(forecasts, baseline)
    games = forecasts.copy()
    reference = baseline.set_index("match_id").loc[games.match_id]
    reference.index = games.index
    missing = games.lineup_gap.isna()
    games["fallback"] = missing
    columns = [*PROBABILITIES, "home_rate", "away_rate", "home_rating", "away_rating",
               "p_00", "p_10", "p_01", "p_11"]
    games.loc[missing, columns] = reference.loc[missing, columns]
    games.loc[missing, games.columns.str.startswith("usual_")] = float("nan")
    games = score_predictions(games)
    pairs = games.loc[~missing].copy()
    usual = score_predictions(pairs.assign(**{p: pairs[f"usual_{p}"] for p in PROBABILITIES}))
    pairs["home_shift_pp"] = 100 * (pairs.p_home - usual.p_home)
    pairs["abs_shift_pp"] = pairs.home_shift_pp.abs()
    pairs["margin_shift"] = ((pairs.home_rate - pairs.away_rate)
                             - (pairs.usual_home_rate - pairs.usual_away_rate))
    pairs["change_vs_usual"] = pairs.log_loss - usual.log_loss
    pairs["change_vs_m4"] = pairs.log_loss - reference.log_loss.reindex(pairs.index)
    pairs["abs_gap"] = pairs.lineup_gap.abs()
    pairs["fifth"] = pd.qcut(pairs.abs_gap, 5, labels=False, duplicates="drop") + 1
    groups = pairs.groupby("fifth").agg(
        matches=("match_id", "size"), mean_abs_gap=("abs_gap", "mean"),
        mean_abs_shift_pp=("abs_shift_pp", "mean"), change_vs_m4=("change_vs_m4", "mean"),
        change_vs_usual=("change_vs_usual", "mean"),
    ).reset_index()
    revisions = pairs[["match_id", "match_date", "home_team_id", "away_team_id", "lineup_gap",
                       "usual_p_home", "p_home", "home_shift_pp", "abs_shift_pp", "margin_shift",
                       "change_vs_m4", "change_vs_usual"]].sort_values("abs_shift_pp", ascending=False)
    return games, {"groups": groups, "revisions": revisions}
