import json

import pandas as pd
import pytest

from team_strength.analysis.skc import match_review, schedule_context, selections


def test_match_review_uses_each_opponents_other_games_and_own_starting_shape():
    games = pd.DataFrame([
        (match, team, opponent, venue)
        for match, (home, away) in enumerate([("A", "B"), ("A", "C"), ("B", "A"),
                                             ("B", "C"), ("C", "A"), ("C", "B")])
        for team, opponent, venue in [(home, away, "home"), (away, home, "away")]
    ], columns=["match_id", "team_id", "opponent_team_id", "side"])
    games = games.assign(match_date=games.match_id, npxg_for=games.match_id + 1,
                         transition_for=0.2, goals_for=1, goals_against=1, goal_diff=0,
                         npxg_against=1, npxg_diff=0, shots=10, transition=0.2)
    lineups = games[["match_id", "team_id"]].assign(
        positions='[{"start_reason":"Starting XI"}]',
        formations='[{"reason":"Starting XI","formation":433}]',
    )
    lineups.loc[0, "formations"] = '[{"reason":"Starting XI","formation":442}]'
    review = match_review(games.iloc[::-1], lineups).set_index(["match_id", "team_id"])
    assert review.loc[(0, "A"), "usual_npxg"] == 6
    assert review.loc[(0, "B"), "usual_npxg"] == 2
    assert review.loc[(0, "A"), "formation"] == "4-4-2"
    assert review.loc[(0, "B"), "formation"] == "4-3-3"


def test_schedule_uses_opponent_venue_and_excludes_both_skc_meetings():
    rows = pd.DataFrame({
        "match_id": [1, 2, 3, 4, 5], "team_id": "A",
        "opponent_team_id": ["637", "637", "B", "C", "D"],
        "side": ["away", "home", "away", "away", "home"],
        "npxg_for": [9., 8., 1., 2., 3.], "transition_for": [5., 6., 0.1, 0.3, 0.4],
    })
    result = schedule_context(rows)
    assert result.loc[1, "usual_transition"] == pytest.approx(0.2)
    assert result.loc[1, "usual_npxg"] == 1.5
    assert result.loc[2, "usual_npxg"] == 3
    with pytest.raises(ValueError, match="same-venue"):
        schedule_context(rows.iloc[:-1])


def test_continuity_across_halves_excludes_substitutes_and_uses_opening_formation():
    games = pd.DataFrame({"match_id": ["b", "a"], "period": ["First 17", "Last 17"]})
    rows = []
    for match, first in [("b", 0), ("a", 1)]:
        for player in range(12):
            starts = first <= player < first + 11
            rows.append({
                "match_id": match, "team_id": "637", "player_id": player,
                "player_name": str(player),
                "positions": json.dumps([{"start_reason": "Starting XI" if starts else "Sub"}]),
                "formations": json.dumps([{"reason": "Starting XI", "formation": 442},
                                          {"reason": "Tactical Shift", "formation": 433}]),
            })
    lineup, starts = selections(games, pd.DataFrame(rows))
    assert pd.isna(lineup.loc["b", "changes"])
    assert lineup.loc["a", "changes"] == 1
    assert lineup.formation.eq("4-4-2").all()
    assert starts.set_index("player_id").loc[11, "change"] == 1
    assert starts.set_index("player_id").loc[0, "change"] == -1
    with pytest.raises(ValueError, match="eleven"):
        selections(games, pd.DataFrame(rows[1:]))
