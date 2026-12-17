"""Fit static M2 once and check how well it reproduces its training season."""

from time import perf_counter

import arviz as az
import numpy as np
import pandas as pd
import pymc as pm

from team_strength.models.poisson import build_model, club_spread, season_metrics

PARAMETERS = ["mu", "h", "sigma_attack", "sigma_defense"]


def training_games(sides):
    games = sides.loc[sides.season.eq(2024) & sides.side.eq("home")].copy()
    if len(games) != 493 or games.match_id.nunique() != 493:
        raise ValueError("Expected 493 distinct 2024 regular-season fixtures.")
    return games


def ratings(teams, mu, attack, defense):
    """Compute neutral margins within each draw before taking quantiles."""
    scored = np.exp(mu[:, None] + attack)
    conceded = np.exp(mu[:, None] - defense)
    margin = scored - conceded
    lower, upper = np.quantile(margin, [0.05, 0.95], axis=0)
    table = pd.DataFrame({
        "team_id": teams.index, "team_name": teams.to_numpy(),
        "goals_for": scored.mean(axis=0), "goals_against": conceded.mean(axis=0),
        "strength": margin.mean(axis=0), "p05": lower, "p95": upper,
        "p_above_average": (margin > 0).mean(axis=0),
    })
    return table.sort_values("strength", ascending=False, ignore_index=True)


def predictive_checks(games, home, away):
    """Compare replicated seasons with actual scores on the same schedule."""
    def metrics(h, a):
        frame = season_metrics(h, a)
        frame["1–0 wins"] = ((h == 1) & (a == 0)).sum(axis=1)
        frame["0–1 wins"] = ((h == 0) & (a == 1)).sum(axis=1)
        frame["Club GD per match SD"] = club_spread(games, h, a)
        return frame

    replicas = metrics(home, away)
    observed = metrics(games.goals_for.to_numpy()[None, :], games.goals_against.to_numpy()[None, :])
    checks = replicas.quantile([0.05, 0.5, 0.95]).T
    checks.columns = ["p05", "median", "p95"]
    checks["observed"] = observed.iloc[0]
    return checks.rename_axis("metric").reset_index(), replicas


def sample_model(seed, progressbar=True, *, tune=1000, draws=1000, target_accept=0.90):
    """Run four NUTS chains with the original M2 settings as defaults."""
    return pm.sample(
        chains=4, cores=4, tune=tune, draws=draws, target_accept=target_accept,
        nuts_sampler="pymc", random_seed=seed, progressbar=progressbar,
    )


def fit_diagnostics(fit, matches, fit_seconds):
    post = fit["posterior"].to_dataset()
    stats = fit["sample_stats"].to_dataset()
    diagnostics = az.summary(fit, kind="diagnostics", round_to="none")
    diagnostics = diagnostics.rename_axis("parameter").reset_index()
    health = diagnostics[["r_hat", "ess_bulk", "ess_tail"]]
    run = pd.DataFrame([{
        "matches": matches, "chains": post.sizes["chain"], "draws_per_chain": post.sizes["draw"],
        "fit_seconds": fit_seconds, "divergences": int(stats.diverging.sum().item()),
        "max_depth_hits": int(stats.reached_max_treedepth.sum().item()),
        "max_r_hat": health.r_hat.max(), "min_bulk_ess": health.ess_bulk.min(),
        "min_tail_ess": health.ess_tail.min(), "missing_diagnostics": health.isna().sum().sum(),
    }])
    return run, diagnostics


def fit_2024(sides, seed=42):
    games = training_games(sides)
    start = perf_counter()
    with build_model(games):
        fit = sample_model(seed)
        fit_seconds = perf_counter() - start
        predictive = pm.sample_posterior_predictive(
            fit, var_names=["home_goals", "away_goals"], random_seed=seed + 1,
            return_inferencedata=False,
        )
        prior = pm.sample_prior_predictive(
            draws=fit["posterior"]["mu"].size, var_names=PARAMETERS,
            random_seed=seed + 2, return_inferencedata=False,
        )

    run, diagnostics = fit_diagnostics(fit, len(games), fit_seconds)
    post = fit["posterior"].to_dataset()
    names = games.set_index("team_id").team_name.groupby(level=0).first()
    teams = names.loc[post.coords["team"].values]
    samples = post.stack(sample=("chain", "draw")).transpose("sample", "team")
    table = ratings(teams, samples.mu.values, samples.attack.values, samples.defense.values)
    checks, replicas = predictive_checks(
        games, predictive["home_goals"].reshape(-1, len(games)),
        predictive["away_goals"].reshape(-1, len(games)),
    )
    parameters = post[PARAMETERS].to_dataframe().reset_index()
    for name in PARAMETERS:
        parameters[f"prior_{name}"] = prior[name]
    peak = replicas["Most goals by one team"]
    run["share_10_plus"] = peak.ge(10).mean()
    run["share_20_plus"] = peak.ge(20).mean()
    run["total_seconds"] = perf_counter() - start
    return {
        "run": run, "diagnostics": diagnostics, "parameters": parameters,
        "checks": checks, "replicas": replicas, "ratings": table,
    }
