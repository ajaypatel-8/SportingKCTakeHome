import pandas as pd
import pytest

from team_strength.visualization.dashboard import league_table


def test_league_change_uses_pre_match_18_and_keeps_models_separate():
    ratings = pd.DataFrame({
        "team_id": [637, 637], "model": ["M4", "M5"], "through": "2026-11-08",
        "strength": [-0.66, -0.67], "rank": 30,
    })
    history = pd.DataFrame({
        "team_id": 637, "season": 2026, "model": "M4",
        "match_date": pd.date_range("2026-02-22", periods=34, freq="7D").strftime("%Y-%m-%d")[::-1],
        "game": range(34, 0, -1), "rating": [-game / 100 for game in range(34, 0, -1)],
    })
    club = league_table(ratings, history).iloc[0]
    assert club.change == pytest.approx(-0.66 + 0.18)
    assert club.history[0] == -0.01
    assert club.history[-1] == -0.34
    assert club.dates[0] == "2026-02-22"
    assert club.dates[17] == "2026-06-21"
    with pytest.raises(ValueError, match="34 pre-match"):
        league_table(ratings, history.iloc[1:])
