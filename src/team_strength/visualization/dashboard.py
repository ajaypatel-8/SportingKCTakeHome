"""Assemble offline dashboard views from saved ratings and forecasts."""

import numpy as np
import pandas as pd
from scipy.stats import skellam

from team_strength.models.poisson import adjusted_effects


def club_effects(clubs, features, draws):
    """Align the closing features with the posterior team dimension."""
    ids = draws["team"].astype(int)
    rates = features.set_index("team_id").loc[ids]
    board = clubs.set_index("team_id").loc[ids]
    if not rates.through.equals(board.through) or len(ids) != len(clubs):
        raise ValueError("Expected features and ratings from the same snapshot.")
    attack, defense = adjusted_effects(
        draws["attack"], draws["defense"], draws["beta_att"][..., None],
        draws["beta_def"][..., None], rates.npxg_for.to_numpy(), rates.npxg_against.to_numpy(),
    )
    return ids, attack, defense


def pairwise_comparisons(clubs, features, draws):
    """Compare clubs within each M4 draw. Positive differences favor the first club."""
    ids, attack, defense = club_effects(clubs, features, draws)
    board = clubs.set_index("team_id").loc[ids]
    mu = draws["mu"][..., None]
    scored = np.exp(mu + attack).reshape(-1, len(ids))
    allowed = np.exp(mu - defense).reshape(-1, len(ids))
    for values, column in [(scored, "goals_for"), (allowed, "goals_against")]:
        if not np.allclose(values.mean(axis=0), board[column], rtol=0, atol=1e-6):
            raise ValueError("M4 draws do not reproduce the published ratings.")

    # Keep the original chain and draw order across clubs and across both components.
    metrics = np.stack([scored - allowed, scored, -allowed])
    result = {int(team): {} for team in ids}
    for i, first in enumerate(ids):
        for j in range(i):
            gap = metrics[:, :, i] - metrics[:, :, j]
            lower, upper = np.quantile(gap, [0.05, 0.95], axis=1)
            mean = gap.mean(axis=1)
            probability = (gap > 0).mean(axis=1)
            result[first][int(ids[j])] = np.stack([mean, lower, upper, probability]).T.tolist()
            reverse = np.stack([-mean, -upper, -lower, (gap < 0).mean(axis=1)])
            result[ids[j]][int(first)] = reverse.T.tolist()
    return result


def score_bins(rate):
    """Poisson probabilities for 0, 1, 2, 3, 4 and 5+ goals in each draw."""
    bins = [np.exp(-rate)]
    for goals in range(1, 5):
        bins.append(bins[-1] * rate / goals)
    bins.append(np.maximum(0, 1 - sum(bins)))
    return np.stack(bins)


def matchups(clubs, features, draws):
    """Store one orientation per fixture. The browser reverses rows and columns on swap."""
    ids, attack, defense = club_effects(clubs, features, draws)
    mu = draws["mu"].ravel()
    half_home = draws["h"].ravel() / 2
    result = {}
    for i, first in enumerate(ids):
        for j in range(i):
            a = mu + (attack[..., i] - defense[..., j]).ravel()
            b = mu + (attack[..., j] - defense[..., i]).ravel()
            fixtures = {}
            for venue, shift in [("home", half_home), ("neutral", 0), ("away", -half_home)]:
                left, right = np.exp(a + shift), np.exp(b - shift)
                # Match predict_day's unbounded outcome probabilities, even for 5+ vs 5+.
                loss = skellam.cdf(-1, left, right).mean()
                draw = skellam.pmf(0, left, right).mean()
                grid = score_bins(left) @ score_bins(right).T / mu.size
                fixtures[venue] = {
                    "goals": [left.mean(), right.mean()],
                    "outcomes": [1 - loss - draw, draw, loss],
                    "grid": grid.tolist(),
                }
            result[f"{first}-{ids[j]}"] = fixtures
    return result


def replays(m4, m5):
    """Keep the original pre-match forecasts separate from closing scenarios."""
    keys = ["match_id", "match_date", "home_team_id", "away_team_id"]
    probs = ["p_home", "p_draw", "p_away"]
    usual = ["usual_" + name for name in probs]
    games = m4[keys + probs + ["goals_for", "goals_against"]].merge(
        m5[keys + probs + usual + ["fallback"]], on=keys, validate="one_to_one",
        suffixes=("_m4", "_m5"),
    )
    if len(games) != len(m4) or len(games) != len(m5):
        raise ValueError("M4 and M5 forecasts must cover the same matches.")
    return games.sort_values("match_date")


def league_table(ratings, history, market=None):
    clubs = ratings.loc[ratings.model.eq("M4")].copy()
    if clubs.empty or clubs.through.nunique() != 1 or clubs.team_id.duplicated().any():
        raise ValueError("Expected one M4 snapshot with one row per club.")
    season = pd.Timestamp(clubs.through.iloc[0]).year
    prior = history.loc[history.model.eq("M4") & history.season.eq(season)]
    timeline = prior.pivot(index="team_id", columns="game", values="rating")
    timeline = timeline.reindex(index=clubs.team_id, columns=range(1, 35))
    if timeline.isna().any().any():
        raise ValueError("Expected 34 pre-match ratings for each club.")
    clubs["change"] = clubs.strength - clubs.team_id.map(timeline[18])
    clubs["history"] = timeline.to_numpy().tolist()
    dates = prior.pivot(index="team_id", columns="game", values="match_date")
    clubs["dates"] = dates.loc[timeline.index, timeline.columns].to_numpy().tolist()
    if market is not None:
        clubs = clubs.merge(
            market[["team_id", "through", "market_rank", "points"]],
            on=["team_id", "through"], how="left", validate="one_to_one",
        )
        if clubs[["market_rank", "points"]].isna().any().any():
            raise ValueError("Refresh the market comparison for this ratings snapshot.")
    return clubs.sort_values("rank")
