"""End-of-season neutral ratings and the estimates available before each match."""

from time import perf_counter

import numpy as np
import pandas as pd
from scipy.stats import rankdata

from team_strength.models import npxg, poisson, poisson_fit
from team_strength.models.comparison import appearances
from team_strength.models.poisson_validation import REVIEW_SAMPLING


def closing_features(sides):
    """Use the same five-match shrinkage as M4, now including the last matchday."""
    league = sides.npxg_for.mean()
    clubs = sides.groupby("team_id")
    rates = clubs[["npxg_for", "npxg_against"]].mean() - league
    games = clubs.size()
    return rates.mul(games / (games + npxg.PRIOR_MATCHES), axis=0)


def strength_table(samples, features, names):
    """Neutral opponent, zero lineup gap. Keep club and parameter draws paired."""
    teams = samples.indexes["team"]
    rates = features.loc[teams]
    mu = samples.mu.values
    attack, defense = poisson.adjusted_effects(
        samples.attack.transpose("sample", "team").values,
        samples.defense.transpose("sample", "team").values,
        samples.beta_att.values[:, None], samples.beta_def.values[:, None],
        rates.npxg_for.to_numpy(), rates.npxg_against.to_numpy(),
    )
    table = poisson_fit.ratings(names.loc[teams], mu, attack, defense)
    scored = np.exp(mu[:, None] + attack)
    allowed = np.exp(mu[:, None] - defense)
    ranks = rankdata(allowed - scored, axis=1, method="min")
    intervals = pd.DataFrame(index=teams)
    for label, values in [("goals_for", scored), ("goals_against", allowed), ("rank", ranks)]:
        method = "inverted_cdf" if label == "rank" else "linear"
        lower, upper = np.quantile(values, [0.05, 0.95], axis=0, method=method)
        intervals[f"{label}_p05"] = lower
        intervals[f"{label}_p95"] = upper
    table = table.join(intervals, on="team_id")
    for label, metric, ascending in [
        ("rank", "strength", False), ("attack_rank", "goals_for", False),
        ("defense_rank", "goals_against", True),
    ]:
        table[label] = table[metric].rank(method="min", ascending=ascending).astype(int)
    return table


def fit_snapshot(games, features, names, seed):
    """Fit once through the last regular-season result and retain the posterior."""
    start = perf_counter()
    with poisson.build_model(games, use_xg=True):
        fit = poisson_fit.sample_model(seed, **REVIEW_SAMPLING)
    run, diagnostics = poisson_fit.fit_diagnostics(fit, len(games), perf_counter() - start)
    run = run.assign(tune=REVIEW_SAMPLING["tune"], target_accept=REVIEW_SAMPLING["target_accept"])
    posterior = fit["posterior"].to_dataset()
    samples = posterior.stack(sample=("chain", "draw"))
    coefficients = []
    for term in [*poisson_fit.PARAMETERS, "beta_att", "beta_def", "gamma"]:
        if term in samples:
            values = samples[term].values
            lower, upper = np.quantile(values, [0.05, 0.95])
            coefficients.append({"term": term, "mean": values.mean(), "p05": lower, "p95": upper})
    tables = {"ratings": strength_table(samples, features, names), "fits": run,
              "diagnostics": diagnostics, "coefficients": pd.DataFrame(coefficients)}
    return tables, posterior


def prematch_history(forecasts, sides):
    """Only use ratings saved at forecast time. Restart game counts each season."""
    frames = []
    for season, games in forecasts.groupby("season"):
        clubs = appearances(games)
        clubs["season"] = season
        games = games.set_index("match_id")
        clubs["history_through"] = clubs.match_id.map(games.history_through)
        clubs["fallback"] = clubs.match_id.map(games.fallback) if "fallback" in games else False
        frames.append(clubs)
    history = pd.concat(frames, ignore_index=True)
    keys = ["season", "match_id", "match_date", "team_id"]
    expected = sides.loc[sides.season.isin([2025, 2026]), keys + ["team_name", "goal_diff"]]
    history = history.merge(expected, on=keys, how="outer", validate="1:1")
    if (not history.history_through.lt(history.match_date).all()
            or not history.observed.eq(history.goal_diff).all() or history.rating.isna().any()):
        raise ValueError("Check fixture coverage, scores and forecast cutoffs.")
    return history.drop(columns="goal_diff").sort_values(["team_id", "match_date", "match_id"])
