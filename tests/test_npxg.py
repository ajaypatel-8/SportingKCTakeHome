import numpy as np
import pandas as pd
from scipy.stats import poisson

from team_strength.models import poisson_fit
from team_strength.models.npxg import SAMPLING, prematch_features
from team_strength.models.poisson import build_model


def test_longer_sampling_is_opt_in(monkeypatch):
    monkeypatch.setattr(poisson_fit.pm, "sample", lambda **kwargs: kwargs)
    original = poisson_fit.sample_model(42)
    revised = poisson_fit.sample_model(42, **SAMPLING)
    assert original["chains"] == revised["chains"] == 4
    assert (original["tune"], original["draws"], original["target_accept"]) == (1000, 1000, 0.90)
    assert (revised["tune"], revised["draws"], revised["target_accept"]) == (1500, 1500, 0.95)


def test_prior_days_only_for_club_and_league_even_with_unsorted_rows():
    sides = pd.DataFrame({
        "match_id": [1, 1, 2, 2, 3, 3, 4, 4],
        "team_id": list("ABACBAAC"),
        "side": ["home", "away"] * 4,
        "match_date": pd.to_datetime(["2024-10-01"] * 2 + ["2025-03-01"] * 4 + ["2025-03-02"] * 2),
        "npxg_for": [2, 0, 4, 2, 1, 3, 0, 0],
        "npxg_against": [0, 2, 2, 4, 3, 1, 0, 0],
    })
    features = prematch_features(sides.iloc[::-1])
    np.testing.assert_allclose(features.loc[1], 0)
    np.testing.assert_allclose(features.loc[2], [1 / 6, -1 / 6, 0, 0])
    np.testing.assert_allclose(features.loc[3], [-1 / 6, 1 / 6, 1 / 6, -1 / 6])
    # Prior league average is now 2. A has played three times and C once.
    np.testing.assert_allclose(features.loc[4], [3 / 8, -3 / 8, 0, 2 / 6])


def test_likelihood_uses_own_creation_and_opposing_concessions():
    games = pd.DataFrame({
        "side": "home", "match_id": [1], "team_id": "A", "opponent_team_id": "B",
        "goals_for": 2, "goals_against": 0, "neutral_ground": True,
        "home_xgf": 0.2, "home_xga": -0.4, "away_xgf": -0.1, "away_xga": 0.3,
    })
    model = build_model(games, use_xg=True)
    point = model.initial_point()
    point.update(mu=np.array(0.), beta_att=np.array(0.5), beta_def=np.array(0.2))
    observed = model.compile_logp(vars=model.observed_RVs, sum=False)(point)
    expected = poisson.logpmf([2, 0], np.exp([0.16, -0.13]))
    np.testing.assert_allclose(np.ravel(observed), expected)


def test_lineup_likelihood_splits_log_shift_and_keeps_missing_matches():
    games = pd.DataFrame({
        "side": "home", "match_id": [1, 2], "team_id": "A", "opponent_team_id": "B",
        "goals_for": 2, "goals_against": 0, "neutral_ground": True,
        "home_xgf": 0., "home_xga": 0., "away_xgf": 0., "away_xga": 0.,
        "lineup_gap": [0.4, np.nan],
    })
    model = build_model(games, use_xg=True)
    point = model.initial_point()
    point.update(mu=np.array(0.), gamma=np.array(0.5))
    observed = model.compile_logp(vars=model.observed_RVs, sum=False)(point)
    expected = poisson.logpmf([2, 2, 0, 0], np.exp([0.1, 0., -0.1, 0.]))
    np.testing.assert_allclose(np.ravel(observed), expected)
