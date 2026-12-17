"""Sporting KC's 2026 season, with descriptive schedule and personnel comparisons."""

import json

import numpy as np
import pandas as pd

from team_strength.analysis.defense import SKC
from team_strength.data.validation import SIDE, starter

FIELDS = {
    "transition_xg": "transition_for", "possession": "possession", "ppda": "ppda",
    "pressures": "pressures", "counterpressures": "counterpressures",
    "defensive_distance": "defensive_distance", "passes_inside_box_conceded": "box_passes",
    "deep_completions_conceded": "deep_completions",
    "counter_attacking_shots_conceded": "counter_shots",
}
METRICS = [
    "home", "changes", "possession", "ppda", "pressures", "counterpressures",
    "defensive_distance", "box_passes", "deep_completions", "counter_shots",
    "np_shots", "npxg_for", "transition_for", "goals_for", "npxg_against", "transition",
    "goals_against", "npxg_diff", "usual_npxg", "usual_transition", "excess_npxg",
    "excess_transition",
]


def schedule_context(rows, club=SKC):
    """Compare opponents with their other games on the same side of the fixture."""
    others = rows.loc[rows.team_id.ne(club) & rows.opponent_team_id.ne(club)]
    usual = others.groupby(["team_id", "side"])[["npxg_for", "transition_for"]].mean()
    usual.columns = ["usual_npxg", "usual_transition"]
    opponents = rows.loc[rows.opponent_team_id.eq(club)].join(usual, on=["team_id", "side"])
    if opponents[usual.columns].isna().any().any():
        raise ValueError("Missing same-venue comparison for an opponent.")
    return opponents.set_index("match_id")[usual.columns]


def opening_formation(value):
    if pd.isna(value):
        return "Unknown"
    for entry in json.loads(value):
        if entry["reason"] == "Starting XI":
            return "-".join(str(entry["formation"]))
    return "Unknown"


def match_review(rows, lineups):
    """One season of team perspectives. Only retain aggregates for the offline view."""
    fields = [*SIDE, "match_date", "opponent_team_id", "side", "goals_for", "goals_against",
              "goal_diff", "npxg_for", "npxg_against", "npxg_diff", "shots", "transition"]
    games = pd.concat([
        group[fields].join(schedule_context(rows, club), on="match_id")
        for club, group in rows.groupby("team_id")
    ]).sort_values(["team_id", "match_date", "match_id"], ignore_index=True)
    selected = lineups.loc[lineups.match_id.isin(games.match_id)]
    starters = selected.loc[selected.positions.map(starter).eq(True)]
    formations = starters[SIDE + ["formations"]].drop_duplicates().copy()
    formations["formation"] = formations.formations.map(opening_formation)
    shapes = formations.drop_duplicates(SIDE + ["formation"]).set_index(SIDE).formation
    games = games.join(shapes, on=SIDE, validate="1:1")
    games["formation"] = games.formation.fillna("Unknown")
    games["game"] = games.groupby("team_id").cumcount() + 1
    return games


def selections(games, lineups):
    """Compare consecutive starting XIs, carrying game 17 into game 18."""
    rows = lineups.loc[lineups.team_id.eq(SKC) & lineups.match_id.isin(games.match_id)]
    starters = rows.loc[rows.positions.map(starter).eq(True)].copy()
    starters["formation"] = starters.formations.map(opening_formation)
    grouped = starters.groupby("match_id")
    xi = grouped.player_id.agg(frozenset).reindex(games.match_id)
    if (xi.isna().any() or not xi.map(len).eq(11).all() or not grouped.size().eq(11).all()
            or not grouped.formation.nunique().eq(1).all()):
        raise ValueError("Expected eleven distinct starters and one formation per match.")
    lineup = grouped.formation.first().to_frame().reindex(xi.index)
    lineup["changes"] = [np.nan] + [len(new - old) for old, new in zip(xi, xi.iloc[1:])]
    starters = starters.join(games.set_index("match_id").period, on="match_id")
    counts = starters.groupby(["player_id", "period"]).size().unstack(fill_value=0)
    counts["change"] = counts["Last 17"] - counts["First 17"]
    counts["player"] = starters.groupby("player_id").player_name.last()
    return lineup, counts.sort_values("change", ascending=False).reset_index()


def skc_tables(sides, teams, lineups, defense):
    fields = {f"team_match_{key}": value for key, value in FIELDS.items()}
    fields.update(team_match_np_shots_conceded="shots",
                  team_match_transition_xg_conceded="transition")
    selected = teams[SIDE + ["manager_name", *fields]].rename(columns=fields)
    rows = sides.loc[sides.season.eq(2026)].merge(selected, on=SIDE, validate="1:1", how="left")
    if rows[list(FIELDS.values())].isna().any().any():
        raise ValueError("Incomplete team statistics.")
    review = match_review(rows, lineups)
    columns = ["match_id", "game", "opponent", "transition"]
    games = rows.loc[rows.team_id.eq(SKC)].drop(columns=["shots", "transition"]).merge(
        defense.loc[defense.season.eq(2026), columns], on="match_id", validate="1:1"
    ).sort_values("match_date").reset_index(drop=True)
    if games.game.tolist() != list(range(1, 35)):
        raise ValueError("Expected 34 chronological Sporting KC matches.")
    games["period"] = np.where(games.game <= 17, "First 17", "Last 17")
    games["home"] = games.side.eq("home")
    games = games.join(schedule_context(rows), on="match_id")
    games["excess_npxg"] = games.npxg_against - games.usual_npxg
    games["excess_transition"] = games.transition - games.usual_transition
    lineup, starts = selections(games, lineups)
    games = games.join(lineup, on="match_id")
    kc = review.loc[review.team_id.eq(SKC)].set_index("match_id").loc[games.match_id]
    if (not np.array_equal(kc.formation, games.formation)
            or not np.allclose(kc[["transition", "usual_npxg", "usual_transition"]],
                               games[["transition", "usual_npxg", "usual_transition"]])):
        raise ValueError("League match review disagrees with the Sporting KC case study.")
    games["transition_5"] = games.transition.rolling(5).mean()
    games["npxg_5"] = games.npxg_against.rolling(5).mean()

    def averages(keys):
        groups = games.groupby(keys)
        result = groups[METRICS].mean()
        result.insert(0, "matches", groups.size())
        result.insert(1, "median_transition", groups.transition.median())
        return result.reset_index()

    rates = games.groupby(["opponent", "period"])[["transition", "npxg_against"]].mean()
    repeated = rates.unstack("period").dropna()
    repeated.columns = [f"{metric}_{half.split()[0].lower()}" for metric, half in repeated.columns]
    for metric in ["transition", "npxg_against"]:
        repeated[f"{metric}_change"] = repeated[f"{metric}_last"] - repeated[f"{metric}_first"]
    return {"review": review, "matches": games, "halves": averages("period"),
            "venues": averages(["side", "period"]),
            "formations": averages(["formation", "period"]), "starts": starts,
            "repeated": repeated.reset_index()}
