"""Explore confirmed starters against the club's recent selections."""

import json
from collections import defaultdict, deque

import numpy as np
import pandas as pd

from team_strength.data.validation import PLAYER, SIDE

COMPONENTS = ["obv_pass", "obv_dribble_carry", "obv_shot", "obv_defensive_action"]
SHRINK_MINUTES = 900


def _role(position):
    if position == 1:
        return "GK"
    if 2 <= position <= 8:
        return "DEF"
    if position in (17, 21, 22, 23, 24):
        return "FWD"
    if 9 <= position <= 20:
        return "MID"
    raise ValueError(f"Unknown position {position}")


def appearances(sides, lineups, players, *, season=2025):
    """Keep unused substitutes out. Only starter identity enters same-day features."""
    if season not in (2025, 2026) or not sides.season.between(2024, season).all():
        raise ValueError("Use development seasons only unless explicitly evaluating 2026.")
    rows = sides[SIDE + ["season", "match_date"]].merge(
        lineups[PLAYER + ["positions"]], on=SIDE, validate="1:m"
    )
    positions = rows.pop("positions").map(json.loads)
    rows = rows.loc[positions.map(bool)].copy()
    first = positions.loc[rows.index].str[0]
    rows["role"] = first.map(lambda p: _role(p["position_id"]))
    rows["starts"] = first.map(lambda p: p["start_reason"] == "Starting XI")
    stats = {f"player_match_{key}": key for key in ["minutes", "obv", *COMPONENTS]}
    return rows.merge(players[PLAYER + list(stats)].rename(columns=stats),
                      on=PLAYER, how="left", validate="1:1")


def player_summary(history):
    """Compare players with 900+ observed minutes in a role in each season."""
    stats = ["obv", *COMPONENTS]
    grouped = history.groupby(["role", "player_id", "season"])
    totals = grouped[["minutes", *stats]].sum(min_count=1)
    totals = totals.loc[totals.minutes.ge(900)]
    rates = totals[stats].div(totals.minutes, axis=0) * 90
    distribution = rates.obv.groupby(level="role").describe().reset_index()
    years = rates.unstack("season")
    records = []
    for role, group in years.groupby(level="role"):
        for stat in stats:
            pair = group[stat].dropna()
            r = pair[2024].corr(pair[2025]) if len(pair) > 2 and pair.nunique().min() > 1 else np.nan
            records.append({"role": role, "metric": stat, "players": len(pair), "r": r})
    return {"positions": distribution, "repeatability": pd.DataFrame(records)}


def player_ratings(past):
    """Subtract expected OBV for minutes in each role, then shrink toward zero."""
    if past.empty:
        return pd.DataFrame(columns=["minutes", "rating"], dtype=float)
    by_role = past.groupby("role")[["minutes", "obv"]].sum()
    per_minute = by_role.obv / by_role.minutes
    excess = past.obv - past.minutes * past.role.map(per_minute)
    totals = past.assign(excess=excess).groupby("player_id")[["minutes", "excess"]].sum()
    totals["rating"] = 90 * totals.excess / (totals.minutes + SHRINK_MINUTES)
    return totals


def _lineup_value(xi, values):
    return sum(values.get(player, 0.0) for player in sorted(xi))


def lineup_features(sides, starters, history):
    """Revalue the last ten complete XIs at the same cutoff as today's XI."""
    selections = starters.groupby(SIDE).player_id.agg(frozenset).to_dict()
    recent = defaultdict(lambda: deque(maxlen=10))
    records = []
    for date, games in sides.groupby("match_date", sort=True):
        ratings = player_ratings(history.loc[history.match_date < date])
        values = ratings.rating.to_dict()
        minutes = ratings.minutes.to_dict()

        updates = []
        for match, team in games[SIDE].itertuples(index=False, name=None):
            xi = selections.get((match, team), frozenset())
            previous = recent[team]
            valid = len(xi) == 11
            prior = [minutes.get(player, 0) for player in xi]
            row = {"match_id": match, "team_id": team, "complete": valid,
                   "prior_xis": len(previous), "delta": np.nan}
            if valid:
                row.update(debuts=prior.count(0), under_900=sum(m < 900 for m in prior),
                           median_minutes=np.median(prior))
                if previous:
                    row["changes"] = len(xi - previous[-1])
                    usual = np.mean([_lineup_value(old, values) for old in previous])
                    row["delta"] = _lineup_value(xi, values) - usual
                updates.append((team, xi))
            records.append(row)
        for team, xi in updates:
            recent[team].append(xi)
    return sides.merge(pd.DataFrame(records), on=SIDE, validate="1:1")


def forecast_errors(features, forecasts):
    """One observation per game. Positive residuals favor the home team."""
    home = features.loc[features.side.eq("home")].set_index("match_id")
    away = features.loc[features.side.eq("away")].set_index("match_id")
    games = forecasts.set_index("match_id")
    if not games.index.is_unique:
        raise ValueError("Expected one M4 forecast per fixture.")
    if set(games.index) != set(home.index) or set(games.index) != set(away.index):
        raise ValueError("Expected M4 forecasts for every 2025 fixture.")
    if not (games.home_team_id.eq(home.team_id) & games.away_team_id.eq(away.team_id)).all():
        raise ValueError("M4 team IDs do not match.")
    result = games[["match_date", "home_team_id", "away_team_id"]].copy()
    result["period"] = np.where(pd.to_datetime(result.match_date).dt.month <= 6, "Jan–Jun", "Jul–Dec")
    result["gap"] = home.delta - away.delta
    result["expected"] = games.home_rate - games.away_rate
    result["actual"] = home.goal_diff
    result["error"] = result.actual - result.expected
    result["group"] = pd.qcut(result.gap, 5, labels=False, duplicates="drop") + 1
    return result.reset_index()


def lineup_tables(sides, lineups, players, forecasts):
    rows = appearances(sides, lineups, players)
    history = rows.loc[rows.obv.notna() & rows.minutes.gt(0)]
    features = lineup_features(sides, rows.loc[rows.starts], history)
    clubs = features.loc[features.season.eq(2025)]
    games = forecast_errors(clubs, forecasts)
    periods = []
    for label, frame in [("Full year", games), *games.groupby("period")]:
        pairs = frame.dropna(subset=["gap"])
        periods.append({"period": label, "fixtures": len(frame), "comparable": len(pairs),
                        "gap_error_r": pairs.gap.corr(pairs.error)})
    groups = games.groupby("group").agg(
        matches=("gap", "size"), gap=("gap", "mean"), expected=("expected", "mean"),
        actual=("actual", "mean"), error=("error", "mean"), se=("error", "sem"),
    ).reset_index()
    return player_summary(history) | {
        "lineups": clubs[SIDE + ["match_date", "team_name", "complete", "prior_xis",
                                 "debuts", "under_900", "median_minutes", "changes", "delta"]],
        "errors": games, "groups": groups, "periods": pd.DataFrame(periods),
    }
