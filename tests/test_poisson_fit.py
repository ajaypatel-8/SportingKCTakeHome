import numpy as np
import pandas as pd
import pytest

from team_strength.models.poisson_fit import predictive_checks, ratings, training_games


def test_fit_keeps_only_2024_home_rows_and_rejects_missing_matches():
    sides = pd.DataFrame({
        "match_id": [*range(493), 0, 493],
        "season": [2024] * 494 + [2025],
        "side": ["home"] * 493 + ["away", "home"],
    })
    assert training_games(sides).match_id.tolist() == list(range(493))
    with pytest.raises(ValueError, match="493"):
        training_games(sides.iloc[1:])


def test_ratings_keep_draws_paired_and_reward_better_defense():
    teams = pd.Series(["A", "B"], index=["1", "2"])
    attack = np.log([[2, 1], [4, 1]])
    defense = -np.log([[3, 0.5], [5, 0.5]])
    result = ratings(teams, np.zeros(2), attack, defense)
    assert result.team_id.tolist() == ["2", "1"]
    assert result.strength.tolist() == pytest.approx([0.5, -1])
    assert result.p_above_average.tolist() == [1, 0]
    np.testing.assert_allclose(result.p05, result.p95)


def test_posterior_checks_separate_observed_and_replicated_scores():
    games = pd.DataFrame({
        "team_id": ["A", "B"], "opponent_team_id": ["B", "A"],
        "goals_for": [1, 0], "goals_against": [0, 1],
    })
    checks, replicas = predictive_checks(games, np.array([[0, 0], [2, 1]]), np.zeros((2, 2)))
    observed = checks.set_index("metric").observed
    assert observed["1–0 wins"] == observed["0–1 wins"] == 1
    assert replicas["Draws"].tolist() == [2, 0]
    assert replicas["Most goals by one team"].tolist() == [0, 2]
