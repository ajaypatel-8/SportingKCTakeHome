"""M1: results-only Elo-Davidson benchmark. Ratings are in Elo points."""

from collections import defaultdict
from dataclasses import dataclass
from itertools import product
from math import log10, sqrt

import pandas as pd

from team_strength.validation import calibration_table, daily_splits, score_predictions

AVERAGE = 1500.0
SCALE = 400.0
K_VALUES = (10, 20, 30, 40)
RETENTIONS = (0.50, 0.75, 0.90, 1.00)
# Selected on 2025 validation. Keep independent of the sweep ordering.
SELECTED_K = 20
SELECTED_RETENTION = 0.75
RESULT = {"home": 1.0, "draw": 0.5, "away": 0.0}


@dataclass(frozen=True)
class League:
    home_advantage: float
    draw_weight: float

    def probabilities(self, home, away, neutral=False):
        """Davidson weights are x, draw_weight and 1/x, in home/draw/away order."""
        gap = home - away + (0 if neutral else self.home_advantage)
        x = 10 ** (gap / (2 * SCALE))
        total = x + self.draw_weight + 1 / x
        return x / total, self.draw_weight / total, (1 / x) / total


def estimate_league(training: pd.DataFrame) -> League:
    """Match equal-rated teams' home/draw/away odds to non-neutral training rates."""
    counts = training.loc[~training.neutral_ground, "outcome"].value_counts()
    home, draw, away = (counts.get(label, 0) for label in RESULT)
    if min(home, draw, away) <= 0:
        raise ValueError("Need all three outcomes in non-neutral training fixtures.")
    return League(SCALE * log10(home / away), draw / sqrt(home * away))


def _replay(batches, outcomes, league, k, retention):
    """Forecast a whole date before applying any results from that date."""
    ratings = {}
    predictions, trajectory = [], []
    previous_season = None
    for season, day, fixtures, through, count in batches:
        if previous_season is not None and season != previous_season:
            ratings = {t: AVERAGE + retention * (r - AVERAGE) for t, r in ratings.items()}
        previous_season = season
        expected = {}
        for game in fixtures:
            home = ratings.get(game.home_team_id, AVERAGE)
            away = ratings.get(game.away_team_id, AVERAGE)
            win, draw, loss = league.probabilities(home, away, game.neutral_ground)
            expected[game.match_id] = win + 0.5 * draw
            if through is not None:  # The initial season only builds ratings.
                predictions.append({
                    "match_id": game.match_id, "season": season, "match_date": day,
                    "home_team_id": game.home_team_id, "away_team_id": game.away_team_id,
                    "neutral_ground": game.neutral_ground, "model": "elo",
                    "history_through": through, "history_matches": count,
                    "home_rating": home, "away_rating": away,
                    "p_home": win, "p_draw": draw, "p_away": loss,
                })

        changes = defaultdict(float)
        for game in fixtures:
            change = k * (RESULT[outcomes[game.match_id]] - expected[game.match_id])
            changes[game.home_team_id] += change
            changes[game.away_team_id] -= change
        for team, change in changes.items():
            before = ratings.get(team, AVERAGE)
            ratings[team] = before + change
            trajectory.append({
                "season": season, "match_date": day, "team_id": team,
                "before": before, "rating": ratings[team],
            })

    forecasts = pd.DataFrame(predictions)
    forecasts["outcome"] = forecasts.match_id.map(outcomes)
    return score_predictions(forecasts), pd.DataFrame(trajectory)


def _opening_losses(scored):
    """Average match losses over each club's first N appearances (equal club weight)."""
    appearances = scored.melt(
        id_vars=["match_date", "match_id", "log_loss"],
        value_vars=["home_team_id", "away_team_id"], value_name="team_id",
    ).sort_values(["match_date", "match_id"])
    clubs = appearances.groupby("team_id")
    return {f"first_{n}": clubs.head(n).log_loss.mean() for n in (5, 10)}


def _batches(games, season):
    training = games.loc[games.season.lt(season)]
    if training.match_date.max() >= games.loc[games.season.eq(season), "match_date"].min():
        raise ValueError("Training must end before validation begins.")
    batches = [
        (rows.season.iloc[0], day, list(rows.itertuples(index=False)), None, 0)
        for day, rows in training.groupby(training.match_date.dt.normalize())
    ]
    for history, schedule in daily_splits(games, season):
        batches.append((
            season, schedule.match_date.iloc[0].normalize(), list(schedule.itertuples(index=False)),
            history.match_date.max(), len(history),
        ))
    return batches


def evaluate_selected(games: pd.DataFrame):
    """Carry the selected Elo through both offseasons without repeating the grid."""
    games = games.loc[games.season.isin([2024, 2025, 2026])].sort_values(
        ["match_date", "match_id"]
    )
    league = estimate_league(games.loc[games.season.eq(2024)])
    outcomes = games.set_index("match_id").outcome.to_dict()
    batches = _batches(games, 2026)
    scored, _ = _replay(batches, outcomes, league, SELECTED_K, SELECTED_RETENTION)
    return scored


def evaluate_grid(games: pd.DataFrame):
    """Replay the training season and validation dates for each K and retention pair.

    Return the league assumptions, comparison table and (forecasts, ratings) by pair.
    Only the first season informs the league parameters. No later season enters the grid.
    """
    season = 2025  # Model selection ends here. Keep the test season out of this search.
    games = games.loc[games.season.isin([season - 1, season])].sort_values(
        ["match_date", "match_id"]
    )
    training = games.loc[games.season.eq(season - 1)]
    league = estimate_league(training)
    outcomes = games.set_index("match_id").outcome.to_dict()
    batches = _batches(games, season)

    results, runs = [], {}
    for k, retention in product(K_VALUES, RETENTIONS):
        scored, ratings = _replay(batches, outcomes, league, k, retention)
        runs[k, retention] = (scored.assign(k=k, retention=retention), ratings)
        results.append({
            "k": k, "retention": retention, "matches": len(scored),
            "log_loss": scored.log_loss.mean(), "brier": scored.brier.mean(),
            **_opening_losses(scored),
        })
    grid = pd.DataFrame(results).sort_values("log_loss", ignore_index=True)
    return league, grid, runs


def closing_rankings(sides, history, season=2025):
    """Compare end-of-season Elo with regular-season points, sharing ties."""
    closing = history.loc[history.season.eq(season)].groupby("team_id").rating.last()
    ranking = sides.loc[sides.season.eq(season)].groupby("team_id").agg(
        team_name=("team_name", "first"), points=("points", "sum")
    )
    ranking["elo"] = closing
    ranking["elo_rank"] = ranking.elo.rank(ascending=False, method="min").astype(int)
    ranking["points_rank"] = ranking.points.rank(ascending=False, method="min").astype(int)
    ranking["places_above_points"] = ranking.points_rank - ranking.elo_rank
    ranking = ranking.sort_values("elo_rank").reset_index()
    return ranking


def elo_tables(sides, baseline, league, grid, runs):
    """Report the selected specification, even when another pair leads the grid."""
    scored, ratings = runs[SELECTED_K, SELECTED_RETENTION]
    if not (scored.history_through < scored.match_date).all():
        raise ValueError("Forecast history must precede the match date.")
    keys = ["match_id", "outcome"]
    paired = scored.merge(baseline[keys], on=keys, validate="1:1")
    if len(paired) != len(scored) or len(paired) != len(baseline):
        raise ValueError("Baseline and Elo must cover the same fixtures and outcomes.")
    metrics = ["log_loss", "brier"]
    comparison = pd.DataFrame({
        "M0": baseline[metrics].mean(),
        "M1 candidate": scored[metrics].mean(),
    }).T
    comparison["loss_change_vs_m0"] = comparison.log_loss - comparison.loc["M0", "log_loss"]
    names = sides.drop_duplicates("team_id").set_index("team_id").team_name
    history = ratings.assign(team_name=ratings.team_id.map(names))
    parameters = pd.DataFrame([{
        "home_advantage": league.home_advantage, "draw_weight": league.draw_weight,
        "k": SELECTED_K, "retention": SELECTED_RETENTION,
    }])
    return scored, {
        "parameters": parameters, "grid": grid, "comparison": comparison.reset_index(names="model"),
        "calibration": calibration_table(scored), "ratings": history,
        "rankings": closing_rankings(sides, history),
    }
