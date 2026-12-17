import numpy as np
import pandas as pd
import pytest

from team_strength.visualization.dashboard import league_table, pairwise_comparisons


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


def test_comparison_preserves_paired_draws_and_rewards_fewer_goals_allowed():
    clubs = pd.DataFrame({
        "team_id": [2, 1], "through": "2026-11-08",
        "goals_for": [2.5, 3], "goals_against": [2, 1],
    })
    features = clubs.assign(npxg_for=0, npxg_against=0)
    draws = {
        "team": np.array(["1", "2"]), "mu": np.zeros((2, 2)),
        "beta_att": np.zeros((2, 2)), "beta_def": np.zeros((2, 2)),
        "attack": np.log([[[2, 1], [3, 2]], [[4, 3], [3, 4]]]),
        "defense": -np.log(np.tile([1, 2], (2, 2, 1))),
    }
    pairs = pairwise_comparisons(clubs, features, draws)
    overall, attack, defense = pairs[1][2]
    assert overall[:3] == pytest.approx([1.5, 0.3, 2])
    assert attack == pytest.approx([0.5, -0.7, 1, 0.75])
    assert defense == pytest.approx([1, 1, 1, 1])
    assert pairs[2][1][1] == pytest.approx([-0.5, -1, 0.7, 0.25])
    with pytest.raises(ValueError, match="reproduce"):
        pairwise_comparisons(clubs.assign(goals_for=0), features, draws)
