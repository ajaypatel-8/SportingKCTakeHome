import numpy as np
import pandas as pd
import pytest

from team_strength.analysis.feature_screen import (
    METRICS,
    partial_r,
    screen_features,
    season_halves,
    transfer_rmse,
)


def test_conceded_progression_uses_opponent_values_and_separate_halves():
    sides = pd.DataFrame({
        "match_id": range(34), "season": 2024, "team_id": "A",
        "game_no": range(1, 35), "goals_against": 1, "npxg_against": 1.2,
    })
    teams = sides[["match_id", "team_id"]].copy()
    for key in METRICS:
        teams[f"team_match_{key}_conceded"] = 0.0
    teams["team_match_obv_pass_conceded"] = np.repeat([1, 3], 17)
    teams["team_match_obv_dribble_carry_conceded"] = 0.5
    teams["team_match_obv_pass"] = 99
    early, late = season_halves(sides, teams.iloc[::-1], "against")
    assert early["Progression OBV"].item() == 1.5
    assert late["Progression OBV"].item() == 3.5
    with pytest.raises(ValueError, match="Incomplete"):
        season_halves(sides, teams.iloc[1:], "against")


def test_partial_correlation_removes_shared_signal():
    controls = pd.DataFrame({"goals": [0, 0, 1, 1], "xg": [0, 1, 0, 1]})
    shared = 10 * controls.goals + controls.xg
    extra = np.array([1, -1, -1, 1])
    assert partial_r(shared + extra, shared - extra, controls) == pytest.approx(-1)
    assert np.isnan(partial_r(shared, shared + extra, controls))


def test_transfer_uses_only_2024_to_estimate_coefficients():
    index = pd.MultiIndex.from_product([[2024, 2025], ["A", "B", "C"]])
    x = pd.DataFrame({"stat": [0, 1, 2] * 2}, index=index)
    y = pd.Series([1, 3, 5, 2, 4, 6], index=index)
    assert transfer_rmse(x, y) == pytest.approx(1)


def test_screen_rejects_test_season():
    sides = pd.DataFrame({"season": [2026], "team_id": ["A"], "match_date": ["2026-03-01"]})
    with pytest.raises(ValueError, match="development seasons"):
        screen_features(sides, pd.DataFrame())
