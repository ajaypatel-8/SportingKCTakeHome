import pandas as pd
import pytest

from team_strength.data.preparation import build_team_matches


@pytest.fixture
def sample():
    game = {
        "match_id": "1", "competition_id": "44", "season_id": "a", "season_name": 2025,
        "match_date": "5/4/25", "competition_stage": "Regular Season", "neutral_ground": False,
        "play_status": "Normal", "match_status": "available",
        "home_team_id": "h", "away_team_id": "a", "home_score": 2, "away_score": 1,
    }
    matches = pd.DataFrame([
        game,
        dict(game, match_id="2", season_name=2026),
        dict(game, match_id="3", competition_stage="Playoffs"),
        dict(game, match_id="4", play_status="Cancelled"),
        dict(game, match_id="5", match_status="unavailable"),
    ])
    teams = pd.DataFrame({
        "match_id": ["1", "1"], "team_id": ["a", "h"], "team_name": ["Away", "Home"],
        "opponent_team_id": ["h", "a"], "team_match_np_shots": [0, 10],
        "team_match_np_xg": [0, 1.5], "team_match_np_xg_conceded": [1.5, 0],
        "team_match_goals": [0, 2],  # The away side benefited from an own goal.
    })
    return matches, teams


def test_eligible_sides_and_official_scores(sample):
    rows = build_team_matches(*sample, seasons=(2024, 2025)).set_index("side")
    assert rows.match_id.tolist() == ["1", "1"]
    assert rows.match_date.eq(pd.Timestamp("2025-05-04")).all()
    assert rows.loc["home", ["goals_for", "goals_against", "points"]].tolist() == [2, 1, 3]
    assert rows.loc["away", ["goals_for", "goals_against", "points"]].tolist() == [1, 2, 0]
    assert rows.loc["away", "npxg_for"] == 0
    assert rows.loc["home", "npxg_diff"] == 1.5


def test_draw(sample):
    matches, teams = sample
    matches.loc[0, "home_score"] = 1
    rows = build_team_matches(matches, teams, seasons=(2025,))
    assert rows.points.tolist() == [1, 1]


def test_missing_team_is_an_error(sample):
    matches, teams = sample
    with pytest.raises(ValueError, match="both sides"):
        build_team_matches(matches, teams.iloc[:1], seasons=(2025,))
