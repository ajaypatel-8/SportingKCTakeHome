from itertools import permutations

import numpy as np
import pandas as pd
import pytest

from team_strength.analysis.benchmarks import market_forecasts, market_ratings


def test_prices_allow_one_day_offset_and_remove_margin():
    games = pd.DataFrame({
        "match_id": [1], "match_date": pd.to_datetime(["2026-11-07"]),
        "home_team_id": "A", "away_team_id": "B", "goals_for": 2, "goals_against": 1,
        "outcome": "home",
    })
    odds = pd.DataFrame({
        "Season": 2026, "League": "MLS", "Home": "Los Angeles FC", "Away": "Chicago Fire",
        "Date": ["08/11/2026", "22/11/2026"], "HG": 2, "AG": 1,
        "AvgCH": 2., "AvgCD": 3., "AvgCA": 4.,
    })
    names = {"LAFC": "A", "Chicago Fire": "B"}
    result = market_forecasts(odds, games, names)
    assert len(result) == 1
    assert result.p_home.iloc[0] == pytest.approx(6 / 13)
    assert result.date_offset.iloc[0] == 1
    with pytest.raises(ValueError, match="dates or scores"):
        market_forecasts(odds.assign(HG=3), games, names)
    with pytest.raises(ValueError, match="dates or scores"):
        market_forecasts(odds, games.assign(match_date=pd.Timestamp("2026-11-05")), names)
    with pytest.raises(ValueError, match="decimal"):
        market_forecasts(odds.assign(AvgCA=np.nan), games, names)


def test_market_recovers_centered_strengths_with_home_edge_and_uneven_schedule():
    skill = {"A": 0.4, "B": -0.1, "C": -0.3}
    pairs = list(permutations(skill, 2)) + [("B", "C")] * 3
    games = pd.DataFrame(pairs, columns=["home_team_id", "away_team_id"])
    ratio = np.exp(0.3 + games.home_team_id.map(skill) - games.away_team_id.map(skill))
    games["p_home"] = 0.75 * ratio / (1 + ratio)
    games["p_away"] = 0.75 / (1 + ratio)
    np.testing.assert_allclose(market_ratings(games), list(skill.values()))
    with pytest.raises(ValueError, match="identify"):
        market_ratings(games.iloc[:1])
