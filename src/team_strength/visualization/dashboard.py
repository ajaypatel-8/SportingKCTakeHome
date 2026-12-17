"""Assemble the league view from the saved M4 ratings."""

import pandas as pd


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
