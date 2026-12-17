import numpy as np
import pandas as pd
import pytest
import xarray as xr
from scipy.stats import poisson

from team_strength.models import poisson_validation as m2
from team_strength.validation import PROBABILITIES


def samples():
    return xr.Dataset({
        "mu": ("sample", np.log([1.0, 2.0])),
        "h": ("sample", np.log([4.0, 4.0])),
        "sigma_attack": ("sample", [0.1, 0.2]),
        "sigma_defense": ("sample", [0.2, 0.1]),
        "attack": (("team", "sample"), np.zeros((2, 2))),
        "defense": (("team", "sample"), np.zeros((2, 2))),
    }, coords={"team": ["A", "B"]})


def test_integrate_probabilities_per_draw_and_remove_neutral_advantage():
    schedule = pd.DataFrame({
        "home_team_id": ["A", "A"], "away_team_id": ["B", "B"], "neutral_ground": [False, True],
    })
    forecasts = m2.predict_day(samples(), schedule, seed=1)
    np.testing.assert_allclose(forecasts[PROBABILITIES].sum(axis=1), 1)
    home, neutral = forecasts.itertuples(index=False)
    assert neutral.p_home == pytest.approx(neutral.p_away)
    assert home.home_rate == pytest.approx(3)
    assert home.away_rate == pytest.approx(0.75)
    goals = np.arange(50)
    matrix = sum(np.outer(poisson.pmf(goals, h), poisson.pmf(goals, a))
                 for h, a in [(2, 0.5), (4, 1)]) / 2
    assert home.p_home == pytest.approx(np.tril(matrix, -1).sum())
    assert home.p_draw == pytest.approx(matrix.trace())
    assert home.p_01 == pytest.approx(matrix[0, 1])


def test_debut_uses_league_scales_and_is_reproducible():
    schedule = pd.DataFrame({
        "home_team_id": ["C"], "away_team_id": ["B"], "neutral_ground": [True],
    })
    first = m2.predict_day(samples(), schedule, seed=42)
    pd.testing.assert_frame_equal(first, m2.predict_day(samples(), schedule, seed=42))
    assert first.home_rating.iloc[0] != 0
    assert first.away_rating.iloc[0] == 0


def test_resume_and_cutoff_after_corrected_result(monkeypatch, tmp_path):
    games = pd.DataFrame({
        "match_id": ["1", "2", "3", "4", "5"], "season": [2024, 2025, 2025, 2025, 2026],
        "match_date": pd.to_datetime(["2024-10-01", "2025-02-01", "2025-02-01",
                                      "2025-02-02", "2026-01-01"]),
        "team_id": "A", "opponent_team_id": "B", "side": "home", "neutral_ground": False,
        "goals_for": 1, "goals_against": 0, "goal_diff": 1,
    })
    calls = []

    def fake_fit(history, schedule, half_life):
        calls.append(history.match_id.tolist())
        assert "goals_for" not in schedule and "outcome" not in schedule
        return m2.predict_day(samples(), schedule, 1).assign(
            history_matches=len(history), history_through=history.match_date.max(),
            diag_divergences=0, diag_max_depth_hits=0, diag_max_r_hat=1.001,
            diag_min_bulk_ess=800, diag_min_tail_ess=700, diag_missing_diagnostics=0,
        )

    monkeypatch.setattr(m2, "fit_day", fake_fit)
    scored, daily = m2.walk_forward(games, tmp_path)
    assert calls == [["1"], ["1", "2", "3"]]
    assert scored.match_id.tolist() == ["2", "3", "4"]
    assert not daily.review.any()
    tables = m2.validation_tables(scored, daily, scored, scored)
    assert tables["comparison"].matches.tolist() == [3, 3, 3]
    assert tables["trend"].cumulative_difference.eq(0).all()
    m2.walk_forward(games, tmp_path)
    assert len(calls) == 2
    m2.walk_forward(games, tmp_path, half_life=90)
    assert len(calls) == 4
    games.loc[1, ["goals_for", "goal_diff"]] = 0
    changed, _ = m2.walk_forward(games, tmp_path)
    assert calls[4:] == [["1", "2", "3"]]
    assert changed.outcome.iloc[0] == "draw"
    with pytest.raises(ValueError, match="cutoffs"):
        m2.validation_tables(changed, daily, scored, scored)


def test_xg_changes_both_neutral_ratings_and_match_rates_per_draw():
    post = samples().assign(beta_att=("sample", np.log([2, 2])),
                            beta_def=("sample", np.log([3, 3])))
    schedule = pd.DataFrame({
        "home_team_id": ["A"], "away_team_id": ["B"], "neutral_ground": True,
        "home_xgf": 1, "home_xga": -1, "away_xgf": -1, "away_xga": 1,
    })
    game = m2.predict_day(post, schedule, seed=1).iloc[0]
    assert game.home_rate == pytest.approx(1.5 * 2 * 3)
    assert game.away_rate == pytest.approx(1.5 / 2 / 3)
    assert game.home_rating == pytest.approx(1.5 * (2 - 1 / 3))
    assert game.away_rating == pytest.approx(1.5 * (1 / 2 - 3))
