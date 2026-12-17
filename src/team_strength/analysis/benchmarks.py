"""Compare the closing M4 snapshot with 2026 prices and realized results."""

import numpy as np
import pandas as pd

from team_strength.validation import PROBABILITIES, score_predictions

ALIASES = {
    "Atlanta Utd": "Atlanta United", "FC Cincinnati": "Cincinnati",
    "Los Angeles FC": "LAFC", "Los Angeles Galaxy": "LA Galaxy",
    "New York City": "New York City FC",
}


def market_forecasts(odds, games, names):
    """Match Football-Data's regular season by venue pair and verify dates and scores."""
    prices = odds.loc[odds.Season.eq(2026) & odds.League.eq("MLS")].copy()
    prices["date"] = pd.to_datetime(prices.Date, format="%d/%m/%Y")
    prices = prices.loc[prices.date.between("2026-02-20", "2026-11-08")].copy()
    for side in ["Home", "Away"]:
        prices[f"{side.lower()}_team_id"] = prices[side].replace(ALIASES).map(names)
    keys = ["home_team_id", "away_team_id"]
    fields = keys + ["match_id", "match_date", "goals_for", "goals_against", "outcome"]
    paired = games[fields].merge(prices, on=keys, how="outer", validate="1:1", indicator=True)
    if paired.empty or not paired["_merge"].eq("both").all():
        raise ValueError("Expected exactly one market line per regular-season fixture.")
    offsets = (paired.date - paired.match_date).dt.days
    if not (offsets.abs().le(1) & paired.HG.eq(paired.goals_for)
            & paired.AG.eq(paired.goals_against)).all():
        raise ValueError("Fixture dates or scores disagree with Football-Data.")
    decimal = paired[["AvgCH", "AvgCD", "AvgCA"]].to_numpy(dtype=float)
    if not (np.isfinite(decimal) & (decimal > 1)).all():
        raise ValueError("Expected complete decimal closing odds above one.")
    inverse = 1 / decimal
    paired[PROBABILITIES] = inverse / inverse.sum(axis=1, keepdims=True)
    return score_predictions(paired[fields + PROBABILITIES].assign(date_offset=offsets))


def market_ratings(prices):
    """Fit log(P(home)/P(away)) = common home edge + home rating - away rating."""
    teams = pd.Index(sorted(set(prices.home_team_id) | set(prices.away_team_id)), name="team_id")
    design = np.zeros((len(prices), len(teams) + 1))
    rows = np.arange(len(prices))
    design[rows, teams.get_indexer(prices.home_team_id)] = 1
    design[rows, teams.get_indexer(prices.away_team_id)] = -1
    design[:, -1] = 1  # No neutral fixtures in the 2026 regular season.
    target = np.log(prices.p_home / prices.p_away)
    weights, _, rank, _ = np.linalg.lstsq(design, target, rcond=None)
    if rank != len(teams):
        raise ValueError("Cannot identify relative ratings and home advantage.")
    # The minimum-norm solution centers the team effects at zero.
    return pd.Series(weights[:-1], index=teams, name="market_rating")


def benchmark_tables(board, odds, m4, m5):
    if len(m4) != 510 or m4.neutral_ground.any() or not m4.season.eq(2026).all():
        raise ValueError("Expected 510 non-neutral 2026 matches.")
    prices = market_forecasts(odds, m4, board.set_index("team_name").team_id)
    clubs = board.join(market_ratings(prices), on="team_id")
    clubs["market_rank"] = clubs.market_rating.rank(ascending=False, method="min").astype(int)
    clubs["rank_gap"] = clubs.market_rank - clubs["rank"]
    margin = prices.goals_for - prices.goals_against
    results = pd.concat([
        pd.DataFrame({"team_id": prices.home_team_id, "gd": margin}),
        pd.DataFrame({"team_id": prices.away_team_id, "gd": -margin}),
    ], ignore_index=True)
    results["points"] = np.select([results.gd.gt(0), results.gd.eq(0)], [3, 1], default=0)
    clubs = clubs.join(results.groupby("team_id").agg(
        gd_per_match=("gd", "mean"), points=("points", "sum")
    ), on="team_id")
    agreement = pd.DataFrame([
        {"benchmark": key, "spearman": clubs.strength.corr(clubs[key], method="spearman")}
        for key in ["market_rating", "gd_per_match", "points"]
    ])
    scores = []
    for label, frame in [("M4", m4), ("M5", m5), ("Closing market", prices)]:
        actual = prices.set_index("match_id").outcome
        if len(frame) != len(prices) or not frame.match_id.is_unique or not (
            frame.match_id.map(actual).eq(frame.outcome).all()
        ):
            raise ValueError("Expected matching fixtures and outcomes.")
        scores.append({"model": label, "matches": len(frame),
                       "log_loss": frame.log_loss.mean(), "brier": frame.brier.mean()})
    return {"clubs": clubs, "agreement": agreement, "scores": pd.DataFrame(scores),
            "market_forecasts": prices}
