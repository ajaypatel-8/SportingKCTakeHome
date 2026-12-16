import pandas as pd

from team_strength.models.poisson import club_spread, prior_checks, season_metrics


def test_prior_predictions_ignore_scores_and_later_seasons():
    games = pd.DataFrame({
        "season": [2024, 2024, 2025], "match_id": [1, 2, 3], "side": "home",
        "team_id": ["A", "B", "C"], "opponent_team_id": ["B", "A", "A"],
        "neutral_ground": [True, False, False], "goals_for": [1, 2, 0], "goals_against": [1, 0, 0],
    })
    original = prior_checks(games, draws=10)
    changed = prior_checks(games.iloc[:2].assign(goals_for=0), draws=10)
    pd.testing.assert_frame_equal(original["seasons"], changed["seasons"])
    assert original["seasons"].groupby("Scale").size().to_dict() == {0.15: 10, 0.2: 10, 0.25: 10}
    checks = original["checks"]
    assert checks.loc[checks.Metric.eq("Goals per match"), "MLS 2024"].eq(2).all()
    assert checks.loc[checks.Metric.eq("Gap"), "MLS 2024"].isna().all()
    expected = original["seasons"]["Most goals by one team"].ge(10)
    rates = expected.groupby(original["seasons"].Scale).mean()
    assert original["tails"]["Team scores 10+"].tolist() == rates.tolist()


def test_club_spread_accounts_for_venue_and_games_played():
    games = pd.DataFrame({"team_id": ["A", "B"], "opponent_team_id": ["B", "C"]})
    home = pd.DataFrame([[3, 2], [1, 1]]).to_numpy()
    away = pd.DataFrame([[1, 0], [1, 1]]).to_numpy()
    # Season one has margins per match of +2, 0 and -2.
    assert club_spread(games, home, away).tolist() == [(8 / 3) ** 0.5, 0]


def test_scoreline_counts_by_season():
    home = pd.DataFrame([[0, 1, 4], [2, 2, 0]]).to_numpy()
    away = pd.DataFrame([[0, 1, 3], [2, 1, 1]]).to_numpy()
    metrics = season_metrics(home, away)
    assert metrics["Draws"].tolist() == [2, 1]
    assert metrics["0–0 draws"].tolist() == [1, 0]
    assert metrics["1–1 draws"].tolist() == [1, 0]
    assert metrics["Matches with 7+ goals"].tolist() == [1, 0]
    assert metrics["Most goals by one team"].tolist() == [4, 2]
