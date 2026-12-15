"""Structural checks for the MLS data pack. Counts retain missing and unmatched rows."""

import json

import pandas as pd

from team_strength.data.loaders import KEYS

SIDE = ["match_id", "team_id"]
PLAYER = SIDE + ["player_id"]
SEASON = ["competition_id", "season_id", "team_id"]


def profile(tables):
    inventory, missingness = [], []
    for name, df in tables.items():
        key = KEYS[name]
        inventory.append({
            "table": name,
            "rows": len(df),
            "columns": len(df.columns),
            "candidate_key": ", ".join(key),
            "missing_key_rows": df[key].isna().any(axis=1).sum(),
            "duplicate_key_rows": df.duplicated(key, keep=False).sum(),
        })
        missing = df.isna().sum()
        missingness.append(pd.DataFrame({
            "table": name,
            "column": df.columns,
            "dtype": df.dtypes.astype(str).values,
            "missing": missing.values,
            "missing_pct": (100 * missing / len(df)).round(2).values,
        }))
    return pd.DataFrame(inventory), pd.concat(missingness, ignore_index=True)


def fixture_sides(matches):
    """Construct the two expected team records from each fixture."""
    sides = []
    for team, opponent in [("home", "away"), ("away", "home")]:
        frame = matches[["match_id", "competition_id", "season_id", "season_name",
                         "competition_stage", "match_date"]].copy()
        frame["team_id"] = matches[f"{team}_team_id"]
        frame["side"] = team
        frame["opponent_team_id"] = matches[f"{opponent}_team_id"]
        frame["score"] = matches[f"{team}_score"]
        frame["against"] = matches[f"{opponent}_score"]
        sides.append(frame)
    return pd.concat(sides, ignore_index=True)


def starter(value):
    """Unused substitutes have an empty list. Unreadable records stay unknown."""
    try:
        positions = json.loads(value)
        if not isinstance(positions, list):
            return pd.NA
        return any(p["start_reason"] == "Starting XI" for p in positions)
    except (ValueError, TypeError, KeyError):
        return pd.NA


def absent(left, right, keys):
    """Flag rows with no matching key in the reference table."""
    index = pd.MultiIndex.from_frame(left[keys])
    return ~index.isin(pd.MultiIndex.from_frame(right[keys]))


def team_checks(sides, teams):
    """Report missing or conflicting fixture records before comparing performance fields."""
    checks = {}
    checks["Missing team rows"] = absent(sides, teams, SIDE).sum()
    checks["Unexpected team rows"] = absent(teams, sides, SIDE).sum()
    joined = sides.merge(teams, on=SIDE, suffixes=("", "_reported"), validate="1:1")
    for column in ["opponent_team_id", "season_id", "competition_id", "match_date",
                   "competition_stage"]:
        checks[f"Missing or inconsistent {column}"] = (
            joined[column].ne(joined[f"{column}_reported"]).fillna(True).sum()
        )

    regular = joined.loc[joined.competition_stage.eq("Regular Season")]
    goals = regular.team_match_goals
    checks["Score differs before own goals (context)"] = regular.score.ne(goals).sum()
    checks["Score differs after own goals"] = regular.score.ne(
        goals + regular.team_match_opposition_own_goals
    ).sum()
    checks["Goals conceded differ from opponent score"] = regular.against.ne(
        regular.team_match_goals_conceded
    ).sum()
    gd = regular.score - regular.against
    checks["Incorrect points"] = regular.points.ne(gd.gt(0) * 3 + gd.eq(0) * 1).sum()

    opponent = teams[SIDE + ["team_match_np_xg_conceded"]].rename(
        columns={"team_id": "opponent_team_id", "team_match_np_xg_conceded": "opponent_xga"}
    )
    pairs = regular.merge(opponent, on=["match_id", "opponent_team_id"], how="left")
    difference = (pairs.team_match_np_xg - pairs.opponent_xga).abs()
    checks["Missing or inconsistent non-penalty xG"] = (
        difference.isna() | difference.gt(0.0001)
    ).sum()
    return checks


def season_checks(sides, appearances, tables):
    """Compare all completed fixtures, including playoffs, with season totals."""
    counts = sides.groupby(SEASON).size().rename("observed")
    seasons = tables["sb_team_season"].set_index(SEASON)
    comparison = seasons[["team_season_matches"]].join(counts, how="outer")
    player_key = SEASON + ["player_id"]
    minutes = appearances.groupby(player_key).player_match_minutes.sum(min_count=1)
    players = tables["sb_player_season"].set_index(player_key)
    totals = players[["player_season_minutes"]].join(minutes, how="outer")
    gap = (totals.player_season_minutes - totals.player_match_minutes).abs()
    return {
        "Team season match counts missing or different": comparison.observed.ne(
            comparison.team_season_matches
        ).sum(),
        "Player season minutes missing on either side": gap.isna().sum(),
        "Player season minutes differ by over one minute": gap.gt(1).sum(),
    }
