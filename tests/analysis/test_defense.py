import numpy as np
import pandas as pd
import pytest

from team_strength.analysis.defense import (
    TEAM_STATS,
    defense_tables,
    defensive_matches,
    split_gap,
    summarize,
)
from team_strength.visualization.dashboard import team_profiles


def sample():
    sides = pd.DataFrame({
        "match_id": np.repeat(np.arange(34), 2), "season": 2026,
        "match_date": pd.date_range("2026-03-01", periods=34).repeat(2),
        "side": ["home", "away"] * 34, "team_id": ["637", "2"] * 34,
        "opponent_team_id": ["2", "637"] * 34, "team_name": ["KC", "Other"] * 34,
        "goals_against": 1, "npxg_against": [2., 1.] * 34,
        "np_shots": [8, 10] * 34, "npxg_for": [1., 2.] * 34,
    })
    teams = sides[["match_id", "team_id"]].copy()
    for stat in TEAM_STATS:
        teams[f"team_match_{stat}"] = 0
    teams["team_match_np_shots_conceded"] = [10, 8] * 34
    players = teams[["match_id", "team_id"]].assign(
        player_match_npot_psxg_faced=1.25, player_match_gsaa=0.25,
    )
    return sides, teams, players


def test_keeper_changes_penalties_and_own_goals():
    sides, teams, players = sample()
    sides.loc[0, "goals_against"] = 3
    teams.loc[0, ["team_match_penalty_goals_conceded", "team_match_own_goals"]] = 1
    players.loc[0, ["player_match_npot_psxg_faced", "player_match_gsaa"]] = [0.8, -0.2]
    extra = players.iloc[[0]].assign(player_match_npot_psxg_faced=0.3, player_match_gsaa=0.3)
    players = pd.concat([players, extra], ignore_index=True)
    row = defensive_matches(sides, teams, players).loc[0]
    assert row.np_goals == 1
    assert row.psxg == pytest.approx(1.1)
    assert row.gsaa == pytest.approx(0.1)
    teams.loc[0, "team_match_own_goals"] = 0
    with pytest.raises(ValueError, match="keeper totals"):
        defensive_matches(sides, teams, players)


def test_quality_pools_shots_and_retains_zero_shot_matches():
    rows = defensive_matches(*sample()).loc[[0, 2, 4]].copy()
    rows["shots"] = [0, 5, 15]
    rows["npxg_against"] = [0., 0.5, 3.]
    summary = summarize(rows).iloc[0]
    assert summary.matches == 3
    assert summary.quality == pytest.approx(3.5 / 20)
    assert pd.isna(summarize(rows.iloc[[0]]).quality.iloc[0])


def test_volume_quality_split_reconciles_in_both_directions():
    kc = pd.DataFrame({"shots": [15.], "quality": [0.12], "npxg_against": [1.8]})
    league = pd.DataFrame({"shots": [10.], "quality": [0.1], "npxg_against": [1.]})
    for sign, a, b in [(1, kc, league), (-1, league, kc)]:
        row = split_gap(a, b).iloc[0]
        assert row.volume == pytest.approx(sign * 0.55)
        assert row.quality == pytest.approx(sign * 0.25)
        assert row.gap == pytest.approx(row.volume + row.quality)


def test_club_ranks_half_seasons_and_video_examples():
    sides, teams, players = sample()
    tables = defense_tables(sides.iloc[::-1], teams, players)
    kc = tables["comparison"].query("team_id == '637'")
    assert sorted(kc.matches) == [17, 17, 34]
    assert kc.shots_rank.eq(2).all()
    assert tables["sporting_kc"].opponent.eq("Other").all()
    assert tables["sporting_kc"].game.tolist() == list(range(1, 35))
    np.testing.assert_allclose(tables["gap"].gap, 0.5)


def test_team_profiles_compare_matching_periods_and_orient_percentiles():
    sides, teams, players = sample()
    sides.loc[(sides.match_id >= 17) & sides.team_id.eq("637"), "npxg_against"] = 0.5
    tables = defense_tables(sides, teams, players)
    profiles = team_profiles(tables["clubs"], tables["comparison"], 2026)
    assert len(profiles) == 6
    kc = profiles.loc[profiles.team_id.eq("637")].set_index("period")
    assert kc.loc["First 17", "npxg_against_pct"] == 0
    assert kc.loc["Last 17", "npxg_against_pct"] == 100
    assert kc.loc["Last 17", "mls_npxg_against"] == pytest.approx(0.75)
    assert kc.loc["Last 17", "volume"] > 0
    assert kc.loc["Last 17", "quality_gap"] < 0
    assert kc.npxg_for_pct.eq(0).all()
    assert kc.gsaa_pct.eq(50).all()
    np.testing.assert_allclose(kc.mls_quality_for, 3 / 18)
    np.testing.assert_allclose(profiles.volume + profiles.quality_gap, profiles.gap)
    np.testing.assert_allclose(profiles.attack_volume + profiles.attack_quality_gap,
                               profiles.npxg_for - profiles.mls_npxg_for)
