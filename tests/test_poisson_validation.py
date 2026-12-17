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

    def fake_fit(history, schedule, half_life, *, review=False):
        calls.append(history.match_id.tolist())
        assert "goals_for" not in schedule and "outcome" not in schedule
        return m2.predict_day(samples(), schedule, 1).assign(
            history_matches=len(history), history_through=history.match_date.max(),
            diag_divergences=0, diag_max_depth_hits=0, diag_max_r_hat=1.001, diag_strict=review,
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
    benchmark = scored.assign(log_loss=scored.log_loss + [0.1, 0.1, 0.4]).iloc[::-1]
    tables = m2.validation_tables(scored, daily, scored, benchmark, m2=scored, m5=benchmark)
    assert tables["comparison"].model.tolist() == ["M0", "M1", "M2", "M4", "M5"]
    paired = tables["paired"].set_index("benchmark")
    assert paired.loc["M1", "change"] == pytest.approx(-0.2)
    assert paired.loc["M4", "model"] == "M5"
    assert paired.loc["M4", "change"] == pytest.approx(0.2)
    assert paired.loc["M4", "paired_se"] == pytest.approx(0.4 / 3)
    assert paired.loc["M1", "paired_se"] == pytest.approx(0.4 / 3)
    assert paired.loc["M2", "paired_se"] == 0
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
    final, _ = m2.walk_forward(games, tmp_path, season=2026)
    assert calls[-1] == ["1", "2", "3", "4"]
    assert final.match_id.tolist() == ["5"]
    with pytest.raises(ValueError, match="equal match weights"):
        m2.walk_forward(games, tmp_path, season=2026, half_life=90)
    reviewed, diagnostics = m2.walk_forward(games, tmp_path, review_dates=["2025-02-01"])
    assert reviewed.match_id.tolist() == ["2", "3"]
    assert diagnostics.strict.all()
    assert calls[-1] == ["1"]
    with pytest.raises(ValueError, match="review dates"):
        m2.walk_forward(games, tmp_path, review_dates=["2026-01-01"])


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


def test_lineup_shift_uses_paired_draws_and_leaves_neutral_ratings_alone():
    post = samples().assign(gamma=("sample", [0., 1.]))
    schedule = pd.DataFrame({
        "home_team_id": "A", "away_team_id": "B", "neutral_ground": True,
        "lineup_gap": [0.4, -0.4, 0., np.nan],
    })
    games = m2.predict_day(post, schedule, seed=1)
    assert games.home_rating.eq(0).all() and games.away_rating.eq(0).all()
    assert games.home_rate.iloc[0] == pytest.approx(0.5 + np.exp(0.2))
    assert games.away_rate.iloc[0] == pytest.approx(0.5 + np.exp(-0.2))
    assert games.p_home.iloc[0] == pytest.approx(games.p_away.iloc[1])
    np.testing.assert_allclose(games.home_rate.iloc[2:], 1.5)


def test_missing_gap_uses_saved_m4_by_fixture_and_rescores():
    from team_strength.models.personnel import evaluate_lineups
    from team_strength.validation import score_predictions

    schedule = pd.DataFrame({
        "match_id": range(6), "match_date": 2, "history_through": 1, "history_matches": 10,
        "home_team_id": "A", "away_team_id": "B", "neutral_ground": True, "outcome": "home",
        "lineup_gap": [np.nan, 0., 0.1, 0.2, 0.3, 0.4],
    })
    usual = m2.predict_day(samples(), schedule, seed=1)
    baseline = score_predictions(m2.predict_day(
        samples().assign(mu=("sample", np.log([2., 3.]))), schedule, seed=1
    ))
    post = samples().assign(gamma=("sample", [0.5, 0.5]))
    games = m2.predict_day(post, schedule, seed=1)
    for column in [*PROBABILITIES, "home_rate", "away_rate"]:
        games[f"usual_{column}"] = usual[column]
    scored, effects = evaluate_lineups(games, baseline.iloc[::-1])
    assert scored.fallback.sum() == 1
    assert scored.log_loss.iloc[0] == baseline.log_loss.iloc[0]
    assert pd.isna(scored.usual_p_home.iloc[0])
    revisions = effects["revisions"].set_index("match_id")
    assert 0 not in revisions.index
    assert revisions.loc[1, "home_shift_pp"] == pytest.approx(0)
    assert revisions.loc[5, "change_vs_usual"] < 0


def test_review_matches_whole_days_by_id_and_preserves_other_days():
    from team_strength.models.comparison import replace_reviewed

    original = pd.DataFrame({
        "match_id": ["a", "b", "c"], "match_date": pd.to_datetime(["2026-03-01"] * 2
                                                                + ["2026-03-02"]),
        "home_team_id": "A", "away_team_id": "B", "neutral_ground": False,
        "outcome": "home", "history_through": pd.Timestamp("2026-02-28"), "history_matches": 10,
        "p_home": [0.4, 0.5, 0.6], "p_draw": 0.2, "p_away": [0.4, 0.3, 0.2],
        "log_loss": 0.8, "lineup_gap": [0.1, 0.2, 0.3],
    })
    revised = original.iloc[[1, 0]].assign(p_home=[0.51, 0.4], p_away=[0.29, 0.4])
    combined, shifts = replace_reviewed(original, revised)
    assert combined.p_home.tolist() == [0.4, 0.51, 0.6]
    assert shifts.iloc[0].max_abs_pp == pytest.approx(1)
    assert shifts.iloc[0].mean_abs_pp == pytest.approx(1 / 3)
    with pytest.raises(ValueError, match="fixtures"):
        replace_reviewed(original, revised.iloc[:1])
    with pytest.raises(ValueError, match="lineup_gap"):
        replace_reviewed(original, revised.assign(lineup_gap=0.))
