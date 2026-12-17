"""Assemble the league and comparison views from the saved M4 ratings."""

import numpy as np
import pandas as pd

from team_strength.models.poisson import adjusted_effects


def pairwise_comparisons(clubs, features, draws):
    """Compare clubs within each M4 draw. Positive differences favor the first club."""
    ids = draws["team"].astype(int)
    rates = features.set_index("team_id").loc[ids]
    board = clubs.set_index("team_id").loc[ids]
    if not rates.through.equals(board.through) or len(ids) != len(clubs):
        raise ValueError("Expected features and ratings from the same snapshot.")
    attack, defense = adjusted_effects(
        draws["attack"], draws["defense"], draws["beta_att"][..., None],
        draws["beta_def"][..., None], rates.npxg_for.to_numpy(), rates.npxg_against.to_numpy(),
    )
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
