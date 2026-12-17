import numpy as np
import pandas as pd
import pytest
import xarray as xr

from team_strength.models.poisson_validation import predict_day
from team_strength.visualization.dashboard import (
    league_table,
    matchups,
    pairwise_comparisons,
    replays,
    review_series,
)


def test_review_smoothing_stays_within_club_and_uses_no_future_matches():
    review = pd.DataFrame({
        "team_id": [1] * 6 + [2] * 6, "game": list(range(1, 7)) * 2,
        "match_id": list(range(100, 106)) * 2,
        "npxg_for": [1, 2, 3, 4, 5, 12] + [8] * 6,
        "npxg_against": 1, "npxg_diff": 0, "transition": 0, "shots": 10, "goal_diff": 0,
    })
    history = review.assign(model="M4", season=2026, rating=review.team_id / 10)
    games = review_series(review.iloc[::-1], history, 2026)
    assert games.loc[games.game.lt(5), "npxg_for_5"].isna().all()
    assert games.loc[games.game.eq(5), "npxg_for_5"].tolist() == [3, 8]
    assert games.loc[games.game.eq(6), "rating"].tolist() == [0.1, 0.2]
    with pytest.raises(ValueError, match="Incomplete"):
        review_series(review, history.iloc[1:], 2026)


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


def test_simulator_matches_validation_and_preserves_high_scores():
    clubs = pd.DataFrame({"team_id": [2, 1], "through": "2026-11-08"})
    features = clubs.assign(npxg_for=[0.2, 0], npxg_against=[0, -0.1])
    draws = {
        "team": np.array(["1", "2"]), "mu": np.log([[1.2, 5.0]]), "h": np.array([[0.2, 0.3]]),
        "beta_att": np.array([[0.5, 0.4]]), "beta_def": np.array([[0.2, 0.3]]),
        "attack": np.array([[[0.1, -0.1], [-0.2, 0.2]]]),
        "defense": np.array([[[-0.1, 0.1], [0.05, -0.05]]]),
    }
    fixtures = matchups(clubs, features, draws)["2-1"]
    samples = xr.Dataset({
        key: (("sample", "team") if value.ndim == 3 else ("sample",), value[0])
        for key, value in draws.items() if key != "team"
    }, coords={"team": draws["team"]})
    schedule = pd.DataFrame({
        "home_team_id": ["2", "2", "1"], "away_team_id": ["1", "1", "2"],
        "neutral_ground": [False, True, False], "home_xgf": [0.2, 0.2, 0],
        "away_xgf": [0, 0, 0.2], "home_xga": [0, 0, -0.1], "away_xga": [-0.1, -0.1, 0],
    })
    expected = predict_day(samples, schedule, seed=1)
    for venue, row in zip(["home", "neutral", "away"], expected.itertuples(), strict=True):
        forecast = fixtures[venue]
        outcomes = [row.p_home, row.p_draw, row.p_away]
        goals = [row.home_rate, row.away_rate]
        if venue == "away":
            outcomes.reverse()
            goals.reverse()
        assert forecast["outcomes"] == pytest.approx(outcomes)
        assert forecast["goals"] == pytest.approx(goals)
        grid = np.array(forecast["grid"])
        assert grid.sum() == pytest.approx(1)
        assert grid[5, 5] > 0
        assert grid[1, 0] == pytest.approx(row.p_01 if venue == "away" else row.p_10)


def test_replay_matches_by_fixture_and_keeps_lineup_scenarios_separate():
    m4 = pd.DataFrame({
        "match_id": [1, 2], "match_date": ["2026-03-01", "2026-04-01"],
        "home_team_id": 1, "away_team_id": 2, "goals_for": 1, "goals_against": 0,
        "p_home": 0.5, "p_draw": 0.2, "p_away": 0.3,
    })
    m5 = m4.assign(p_home=[0.6, 0.4], p_away=[0.2, 0.4], fallback=False,
                   usual_p_home=0.55, usual_p_draw=0.2, usual_p_away=0.25)
    game = replays(m4, m5.iloc[::-1]).iloc[0]
    assert (game.p_home_m4, game.usual_p_home, game.p_home_m5) == (0.5, 0.55, 0.6)
    with pytest.raises(ValueError, match="same matches"):
        replays(m4, m5.iloc[:1])
