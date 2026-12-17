import pandas as pd
import pytest

from team_strength.data.preparation import forecast_games
from team_strength.models.baseline import evaluate_baseline
from team_strength.models.elo import League, elo_tables, estimate_league, evaluate_grid
from team_strength.validation import PROBABILITIES, calibration_table


def fixtures():
    # Equal training counts. A plays twice on opening day to expose same-day leakage.
    rows = [
        ("2024-01-01", "A", "B", "home"),
        ("2024-01-02", "A", "B", "draw"),
        ("2024-01-03", "B", "A", "away"),
        ("2025-02-01", "A", "C", "draw"),
        ("2025-02-01", "B", "A", "home"),
        ("2025-02-02", "A", "B", "away"),
    ]
    games = pd.DataFrame(rows, columns=["match_date", "home_team_id", "away_team_id", "outcome"])
    games["match_date"] = pd.to_datetime(games.match_date)
    return games.assign(match_id=games.index, neutral_ground=False, season=games.match_date.dt.year)


def test_league_rates_and_neutral_venues():
    sample = pd.DataFrame({
        "outcome": ["home", "home", "draw", "away", "away"],
        "neutral_ground": [False] * 4 + [True],
    })
    league = estimate_league(sample)
    assert league.probabilities(1500, 1500) == pytest.approx((0.5, 0.25, 0.25))
    win, draw, loss = league.probabilities(1500, 1500, neutral=True)
    assert win == pytest.approx(loss)
    assert league.probabilities(1700, 1500, neutral=True)[1] < draw


def test_grid_retention_expansion_and_daily_cutoff():
    games = fixtures()
    future = games.tail(1).assign(match_id=6, season=2026, match_date=pd.Timestamp("2026-03-01"))
    league, grid, runs = evaluate_grid(pd.concat([games, future], ignore_index=True).iloc[::-1])
    assert league == League(0, 1)
    assert len(grid) == len(runs) == 16
    assert grid.matches.eq(3).all()
    scored, ratings = runs[20, 0.75]
    assert set(ratings.season) == {2024, 2025}
    assert scored.season.eq(2025).all()
    assert scored.history_matches.tolist() == [3, 3, 5]
    assert scored.iloc[0].away_rating == 1500  # C enters at league average.
    assert scored.iloc[0].home_rating == scored.iloc[1].away_rating
    assert scored.iloc[0].home_rating > 1500
    carry = runs[20, 1.0][0].iloc[0].home_rating - 1500
    assert scored.iloc[0].home_rating - 1500 == pytest.approx(0.75 * carry)
    assert ratings.iloc[0].rating == pytest.approx(1510)
    assert ratings.iloc[1].rating == pytest.approx(1490)
    assert ratings.groupby("team_id").rating.last().mean() == pytest.approx(1500)
    assert calibration_table(scored).groupby("outcome").matches.sum().eq(3).all()


def test_changing_an_opening_result_only_changes_later_forecasts():
    games = fixtures()
    original = evaluate_grid(games)[2][20, 0.75][0]
    games.loc[3, "outcome"] = "home"
    revised = evaluate_grid(games)[2][20, 0.75][0]
    pd.testing.assert_frame_equal(original[PROBABILITIES][:2], revised[PROBABILITIES][:2])
    assert revised.iloc[2].p_home > original.iloc[2].p_home


def test_reports_use_selected_pair_and_require_matching_baseline():
    games = fixtures()
    baseline, summaries = evaluate_baseline(games)
    assert summaries["daily"].fixtures.tolist() == [2, 1]
    assert summaries["opening"].iloc[0].tolist() == [2024, 1, 1, 1]
    league, grid, runs = evaluate_grid(games)
    sides = pd.DataFrame({
        "team_id": ["A", "B", "C"], "team_name": ["Alpha", "Beta", "Charlie"],
        "season": 2025, "points": [1, 6, 1],
    })
    grid = grid.sort_values("k")
    scored, tables = elo_tables(sides, baseline, league, grid, runs)
    assert scored.k.eq(20).all() and scored.retention.eq(0.75).all()
    assert tables["rankings"].set_index("team_id").points_rank.to_dict() == {
        "A": 2, "B": 1, "C": 2,
    }
    with pytest.raises(ValueError, match="same fixtures"):
        elo_tables(sides, baseline.iloc[:-1], league, grid, runs)


def test_forecast_games_omit_margin_and_away_rows():
    sides = pd.DataFrame({
        "match_id": [1, 1, 2], "season": 2025, "match_date": pd.Timestamp("2025-01-01"),
        "side": ["home", "away", "home"], "team_id": ["A", "B", "C"],
        "opponent_team_id": ["B", "A", "D"], "neutral_ground": False, "goal_diff": [1, -1, 5],
    })
    games = forecast_games(sides)
    assert games.outcome.tolist() == ["home", "home"]
    assert "goal_diff" not in games


def test_selected_elo_carries_ratings_into_2026_and_updates_after_each_date():
    from team_strength.models.elo import evaluate_selected

    games = fixtures()
    closing = evaluate_grid(games)[2][20, 0.75][1].groupby("team_id").rating.last()
    future = games.tail(3).assign(
        match_id=[6, 7, 8], season=2026,
        match_date=pd.to_datetime(["2026-02-01", "2026-02-01", "2026-02-02"]),
    )
    games = pd.concat([games, future], ignore_index=True)
    scored = evaluate_selected(games.iloc[::-1])
    assert scored.history_matches.tolist() == [6, 6, 8]
    assert scored.home_rating.iloc[0] == pytest.approx(1500 + 0.75 * (closing["A"] - 1500))
    assert scored.home_rating.iloc[0] == scored.away_rating.iloc[1]
    games.loc[games.match_id.eq(6), "outcome"] = "home"
    revised = evaluate_selected(games)
    pd.testing.assert_frame_equal(scored[PROBABILITIES][:2], revised[PROBABILITIES][:2])
    assert revised.p_home.iloc[2] > scored.p_home.iloc[2]
