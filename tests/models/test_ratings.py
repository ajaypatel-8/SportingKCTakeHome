import numpy as np
import pandas as pd
import pytest
import xarray as xr

from team_strength.models.npxg import prematch_features
from team_strength.models.ratings import closing_features, prematch_history, strength_table


def test_closing_rates_match_next_prematch_cutoff_including_last_day():
    sides = pd.DataFrame({
        "match_id": [1, 1, 2, 2, 3, 3], "team_id": ["A", "B"] * 3,
        "side": ["home", "away"] * 3,
        "match_date": pd.date_range("2026-01-01", periods=3).repeat(2),
        "npxg_for": [1., 1., 3., 1., 0., 0.], "npxg_against": [1., 1., 1., 3., 0., 0.],
    })
    closing = closing_features(sides.iloc[:4])
    np.testing.assert_allclose(closing.loc["A"], [1 / 7, -1 / 7])
    np.testing.assert_allclose(closing.loc[["A", "B"]].to_numpy().ravel(),
                               prematch_features(sides).loc[3])


def test_neutral_ratings_align_teams_and_rank_each_draw():
    post = xr.Dataset({
        "mu": ("sample", [0., 0.]),
        "attack": (("team", "sample"), np.zeros((2, 2))),
        "defense": (("team", "sample"), np.zeros((2, 2))),
        "beta_att": ("sample", np.log([2., 0.75])),
        "beta_def": ("sample", np.log([0.5, 1.])),
        "gamma": ("sample", [2., 2.]),
    }, coords={"team": ["B", "A"]})
    names = pd.Series({"A": "Alpha", "B": "Beta"})
    features = pd.DataFrame({"npxg_for": [1., 0.], "npxg_against": [1., 0.]}, index=names.index)
    board = strength_table(post, features, names)
    assert board.team_name.tolist() == ["Alpha", "Beta"]
    club = board.iloc[0]
    assert club.goals_for == pytest.approx(1.375)
    assert club.goals_against == pytest.approx(0.75)
    assert club.strength == pytest.approx(0.625)
    assert club.p_above_average == 0.5
    assert (club.rank_p05, club.rank_p95) == (1, 2)
    assert club.defense_rank == 1


def test_history_preserves_prematch_estimates_and_rejects_leakage_or_missing_games():
    dates = pd.to_datetime(["2025-02-01", "2026-02-01"])
    games = pd.DataFrame({
        "match_id": ["1", "2"], "match_date": dates, "season": [2025, 2026],
        "history_through": dates - pd.Timedelta(days=1), "home_team_id": "A", "away_team_id": "B",
        "home_rating": [0.3, 0.1], "away_rating": -0.2, "home_rate": 1.5, "away_rate": 1.,
        "goals_for": 1, "goals_against": 0, "log_loss": 0.8, "brier": 0.4,
    })
    sides = pd.DataFrame({
        "match_id": ["1", "1", "2", "2"], "season": [2025, 2025, 2026, 2026],
        "match_date": dates.repeat(2), "team_id": ["A", "B"] * 2,
        "team_name": ["Alpha", "Beta"] * 2, "goal_diff": [1, -1] * 2,
    })
    history = prematch_history(games, sides)
    assert history.game.eq(1).all()
    assert history.rating.tolist() == [0.3, 0.1, -0.2, -0.2]
    with pytest.raises(ValueError, match="coverage"):
        prematch_history(games.iloc[:1], sides)
    with pytest.raises(ValueError, match="cutoffs"):
        prematch_history(games.assign(history_through=dates), sides)
