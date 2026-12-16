import numpy as np
import pandas as pd
import pytest

from team_strength.models.baseline import league_baseline
from team_strength.validation import PROBABILITIES, daily_splits, score_predictions


def test_daily_forecasts_use_only_prior_dates():
    games = pd.DataFrame({
        "match_id": [4, 2, 1, 3, 5],
        "season": [2025, 2025, 2024, 2025, 2026],
        "match_date": pd.to_datetime([
            "2025-03-02 15:00", "2025-03-01 12:00", "2024-10-01 18:00",
            "2025-03-01 20:00", "2026-02-01 20:00",
        ]),
        "home_team_id": [1, 1, 2, 3, 4],
        "away_team_id": [3, 2, 1, 4, 1],
        "neutral_ground": False,
        "outcome": ["away", "draw", "home", "away", "home"],
    })
    first, second = daily_splits(games, 2025)
    history, schedule = first
    assert history.match_id.tolist() == [1]
    assert schedule.match_id.tolist() == [2, 3]
    assert "outcome" not in schedule
    np.testing.assert_allclose(league_baseline(*first)[PROBABILITIES], [[1, 0, 0], [1, 0, 0]])
    assert second[0].match_id.tolist() == [1, 2, 3]
    np.testing.assert_allclose(league_baseline(*second)[PROBABILITIES], [[1/3, 1/3, 1/3]])


def test_scores_use_observed_outcome_and_sum_brier_across_classes():
    forecasts = pd.DataFrame({
        "match_id": [1, 2, 3], "outcome": ["home", "draw", "away"],
        "p_home": 0.5, "p_draw": 0.3, "p_away": 0.2,
    })
    scores = score_predictions(forecasts)
    np.testing.assert_allclose(scores.log_loss, -np.log([0.5, 0.3, 0.2]))
    np.testing.assert_allclose(scores.brier, [0.38, 0.78, 0.98])
    with pytest.raises(ValueError, match="sum to one"):
        score_predictions(forecasts.assign(p_home=0.6))
