import pandas as pd
import pytest

from team_strength.analysis.lineups import (
    appearances,
    forecast_errors,
    lineup_features,
    player_ratings,
)


def test_shrink_excess_over_minutes_in_each_role():
    past = pd.DataFrame({
        "player_id": [1, 2, 1], "role": ["MID", "MID", "DEF"],
        "minutes": [450, 450, 450], "obv": [3., 1., -2.],
    })
    # Player 1 beats the midfield average by one OBV and matches the defensive mean.
    assert player_ratings(past).loc[1, "rating"] == pytest.approx(90 / 1800)


def test_revalue_old_xis_and_transfer_using_strictly_prior_dates():
    sides = pd.DataFrame({"match_id": [1, 2, 3, 4], "team_id": "A", "match_date": [1, 2, 2, 3]})
    starters = pd.DataFrame([
        (match, "A", player)
        for match, xi in enumerate([range(11), range(1, 12), range(11), range(10)], start=1)
        for player in xi
    ], columns=["match_id", "team_id", "player_id"])
    history = pd.DataFrame({
        "player_id": [0, 11, 11], "team_id": ["A", "B", "A"], "match_date": [1, 1, 2],
        "role": "MID", "minutes": 90, "obv": [-1., 1., -90.],
    })
    result = lineup_features(sides, starters, history)
    assert result.prior_xis.tolist() == [0, 1, 1, 3]
    assert result.loc[0, "debuts"] == 11
    assert result.loc[0, "median_minutes"] == 0
    assert result.delta.isna().tolist() == [True, False, False, True]
    assert result.loc[1, "delta"] == pytest.approx(2 / 11)
    assert result.loc[1, "changes"] == 1
    assert result.loc[2, "delta"] == 0
    assert not result.loc[3, "complete"]


def test_home_minus_away_join_by_fixture_and_preserve_missing_gap():
    sides = pd.DataFrame({
        "match_id": [1, 2, 1, 2], "side": ["home", "home", "away", "away"],
        "team_id": ["A", "B", "B", "A"], "delta": [.2, None, -.1, 0],
        "goal_diff": [2, 1, -2, -1],
    })
    forecasts = pd.DataFrame({
        "match_id": [2, 1], "match_date": [2, 1], "home_team_id": ["B", "A"],
        "away_team_id": ["A", "B"], "home_rate": 1.5, "away_rate": 1.,
    })
    games = forecast_errors(sides, forecasts)
    assert pd.isna(games.loc[0, "gap"])
    assert games.loc[1, "gap"] == pytest.approx(.3)
    assert games.loc[1, "error"] == 1.5
    with pytest.raises(ValueError, match="every 2025"):
        forecast_errors(sides, forecasts.iloc[:1])
    with pytest.raises(ValueError, match="one M4 forecast"):
        forecast_errors(sides, pd.concat([forecasts, forecasts.iloc[:1]]))


def test_holdout_excluded():
    with pytest.raises(ValueError, match="development"):
        appearances(pd.DataFrame({"season": [2026]}), None, None)


def test_2026_lineup_uses_previous_season_but_no_matchday_performance():
    from team_strength.models.personnel import prematch_gap

    sides = pd.DataFrame({
        "match_id": [1, 1, 2, 2], "team_id": ["A", "B"] * 2, "side": ["home", "away"] * 2,
        "season": [2025, 2025, 2026, 2026],
        "match_date": pd.to_datetime(["2025-10-01"] * 2 + ["2026-02-01"] * 2),
    })
    rows = [(game, team, player) for game, team, xi in [
        (1, "A", range(11)), (1, "B", range(11, 22)),
        (2, "A", range(1, 12)), (2, "B", [0, *range(12, 22)]),
    ] for player in xi]
    keys = pd.DataFrame(rows, columns=["match_id", "team_id", "player_id"])
    lineups = keys.assign(positions='[{"position_id": 9, "start_reason": "Starting XI"}]')
    players = keys.assign(
        player_match_minutes=90., player_match_obv=keys.player_id.map({0: -1., 11: 1.}).fillna(0.),
        player_match_obv_pass=0., player_match_obv_dribble_carry=0.,
        player_match_obv_shot=0., player_match_obv_defensive_action=0.,
    )
    gap = prematch_gap(sides, lineups, players, season=2026)
    assert pd.isna(gap.loc[1])
    assert gap.loc[2] == pytest.approx(4 / 11)
    players.loc[players.match_id.eq(2), "player_match_obv"] *= -100
    pd.testing.assert_series_equal(gap, prematch_gap(sides, lineups, players, season=2026))
