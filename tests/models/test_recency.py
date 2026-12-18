import numpy as np
import pandas as pd
import pytest

from team_strength.models.comparison import comparison_tables
from team_strength.models.poisson import build_model
from team_strength.models.poisson_validation import match_weights


def test_decay_includes_offseason_and_does_not_renormalize():
    dates = pd.Series(pd.to_datetime(["2024-10-20", "2024-11-24"]))
    start = pd.Timestamp("2025-02-22")
    weights = match_weights(dates, start, 90)
    np.testing.assert_allclose(weights, [2 ** (-125 / 90), 0.5])
    np.testing.assert_allclose(match_weights(dates, start + pd.Timedelta(days=90), 90), weights / 2)
    with pytest.raises(ValueError):
        match_weights(dates, start, 0)
    with pytest.raises(ValueError):
        match_weights(dates, dates.max(), 90)


def test_weight_each_match_once_and_keep_priors_unchanged():
    games = pd.DataFrame({
        "side": "home", "match_id": [1, 2], "team_id": ["A", "B"],
        "opponent_team_id": ["B", "A"], "goals_for": [2, 0], "goals_against": [1, 3],
        "neutral_ground": [False, True],
    })
    base = build_model(games)
    weights = np.array([0.25, 0.5])
    weighted = build_model(games, weights=weights)
    point = base.initial_point()
    likelihood = base.compile_logp(vars=base.observed_RVs, sum=False)(point)
    change = np.dot(weights - 1, np.sum(likelihood, axis=0))
    assert weighted.compile_logp()(point) == pytest.approx(base.compile_logp()(point) + change)


def test_pair_across_dates_and_align_sporting_kc_away_matches():
    days = pd.date_range("2025-03-01", periods=2)
    reference = pd.DataFrame({
        "match_id": ["1", "2"], "match_date": days, "neutral_ground": False,
        "history_through": days - pd.Timedelta(days=1), "history_matches": [10, 11],
        "home_team_id": ["637", "B"], "away_team_id": ["A", "637"],
        "home_rating": 0.2, "away_rating": -0.1, "home_rate": 2, "away_rate": 1,
        "goals_for": 1, "goals_against": 0, "outcome": "home",
        "p_home": 0.5, "p_draw": 0.3, "p_away": 0.2, "log_loss": 0.7, "brier": 0.4,
    })
    fits = pd.DataFrame({"match_date": days, "fit_seconds": 1, "review": False})
    candidate = reference.assign(log_loss=[0.6, 0.8]).iloc[::-1]
    tables = comparison_tables({"M2": reference, "M3": candidate}, {"M2": fits, "M3": fits})
    score = tables["comparison"].iloc[1]
    assert score.change_vs_m2 == pytest.approx(0)
    assert score.paired_se == pytest.approx(0.1)
    kc = tables["sporting_kc"]
    assert kc.rating.tolist() == [0.2, -0.1] * 2
    assert kc.predicted.tolist() == [1, -1] * 2
