"""Post-match observations. Use only prior dates when building forecast features."""

import numpy as np
import pandas as pd

from team_strength.data.validation import SIDE, fixture_sides


def forecast_games(sides: pd.DataFrame) -> pd.DataFrame:
    """One fixture per row, with the outcome from the official home margin."""
    games = sides.loc[sides.side.eq("home"), [
        "match_id", "season", "match_date", "team_id", "opponent_team_id", "neutral_ground",
        "goal_diff",
    ]].rename(columns={"team_id": "home_team_id", "opponent_team_id": "away_team_id"})
    margin = games.pop("goal_diff")
    if margin.isna().any():
        raise ValueError("Expected completed games.")
    games["outcome"] = np.select([margin.gt(0), margin.lt(0)], ["home", "away"], default="draw")
    return games.sort_values(["match_date", "match_id"], ignore_index=True)


def build_team_matches(
    matches: pd.DataFrame, teams: pd.DataFrame, *, seasons: tuple[int, ...]
) -> pd.DataFrame:
    """Return both perspectives on each completed regular-season match."""
    fixtures = matches.loc[
        matches.season_name.isin(seasons)
        & matches.competition_stage.eq("Regular Season")
        & matches.play_status.eq("Normal")
        & matches.match_status.eq("available")
    ].copy()
    fixtures["match_date"] = pd.to_datetime(fixtures.match_date, format="%m/%d/%y")
    sides = fixture_sides(fixtures).rename(columns={
        "season_name": "season", "score": "goals_for", "against": "goals_against"
    })
    sides["neutral_ground"] = sides.match_id.map(fixtures.set_index("match_id").neutral_ground)
    stats = {
        "team_match_np_xg": "npxg_for",
        "team_match_np_xg_conceded": "npxg_against",
        "team_match_np_shots": "np_shots",
    }
    columns = SIDE + ["opponent_team_id", "team_name", *stats]
    selected = teams.loc[teams.match_id.isin(fixtures.match_id), columns].rename(columns=stats)
    rows = sides.merge(selected, on=SIDE + ["opponent_team_id"], how="left", validate="1:1")
    if rows.empty or rows.isna().any().any():
        raise ValueError("Expected complete fixtures and team statistics for both sides.")
    if rows.duplicated(SIDE).any():
        raise ValueError("Expected two distinct teams per fixture.")
    rows = rows.astype({"goals_for": int, "goals_against": int})
    rows["goal_diff"] = rows.goals_for - rows.goals_against
    rows["npxg_diff"] = rows.npxg_for - rows.npxg_against
    rows["points"] = 3 * rows.goal_diff.gt(0) + 1 * rows.goal_diff.eq(0)
    return rows.sort_values(["match_date", "match_id", "side"], ignore_index=True)
