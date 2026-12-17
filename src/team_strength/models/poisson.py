"""Independent Poisson scores with optional decay, historical npxG and lineup effects."""

import numpy as np
import pandas as pd
import pymc as pm


def adjusted_effects(attack, defense, beta_att, beta_def, xgf, xga):
    """Higher defense means fewer goals conceded, so positive xGA reduces defense."""
    return attack + beta_att * xgf, defense - beta_def * xga


def build_model(games: pd.DataFrame, team_scale=0.20, *, weights=None, use_xg=False) -> pm.Model:
    """Use one row per fixture from the home team's perspective."""
    if games.empty or not games.side.eq("home").all() or games.match_id.duplicated().any():
        raise ValueError("Expected one home row per fixture.")
    teams = pd.Index(sorted(set(games.team_id) | set(games.opponent_team_id)))
    home = teams.get_indexer(games.team_id)
    away = teams.get_indexer(games.opponent_team_id)
    venue = np.where(games.neutral_ground, 0.0, 0.5)

    with pm.Model(coords={"team": teams, "match": games.match_id.to_numpy()}) as model:
        mu = pm.Normal("mu", mu=np.log(1.4), sigma=0.2)
        h = pm.Normal("h", mu=0.2, sigma=0.15)

        def team_effect(name):
            scale = pm.HalfNormal(f"sigma_{name}", sigma=team_scale)
            raw = pm.ZeroSumNormal(f"raw_{name}", dims="team")
            return pm.Deterministic(name, scale * raw, dims="team")

        attack = team_effect("attack")
        defense = team_effect("defense")
        ah, dh = attack[home], defense[home]
        aa, da = attack[away], defense[away]
        if use_xg:
            beta_att = pm.Normal("beta_att", mu=0, sigma=0.3)
            beta_def = pm.Normal("beta_def", mu=0, sigma=0.3)
            ah, dh = adjusted_effects(ah, dh, beta_att, beta_def,
                                      games.home_xgf.to_numpy(), games.home_xga.to_numpy())
            aa, da = adjusted_effects(aa, da, beta_att, beta_def,
                                      games.away_xgf.to_numpy(), games.away_xga.to_numpy())
        else:
            # M4 strength varies by date and is computed at prediction time.
            pm.Deterministic("strength", pm.math.exp(mu + attack) - pm.math.exp(mu - defense),
                             dims="team")

        shift = h * venue
        if "lineup_gap" in games:
            gamma = pm.Normal("gamma", mu=0, sigma=0.5)
            # Keep both scores in training even when a club has no previous XI.
            shift = shift + gamma * games.lineup_gap.fillna(0).to_numpy() / 2
        home_rate = pm.math.exp(mu + shift + ah - da)
        away_rate = pm.math.exp(mu - shift + aa - dh)
        home_goals = games.goals_for.to_numpy()
        away_goals = games.goals_against.to_numpy()
        if weights is None:
            pm.Poisson("home_goals", mu=home_rate, observed=home_goals, dims="match")
            pm.Poisson("away_goals", mu=away_rate, observed=away_goals, dims="match")
        else:
            weights = np.asarray(weights, dtype=float)
            if weights.shape != (len(games),) or not ((weights > 0) & (weights <= 1)).all():
                raise ValueError("Expected one weight in (0, 1] per match.")
            # Replace both observed terms so each score contributes exactly once.
            logp = pm.logp(pm.Poisson.dist(mu=home_rate), home_goals)
            logp = logp + pm.logp(pm.Poisson.dist(mu=away_rate), away_goals)
            pm.Potential("weighted_scores", pm.math.sum(weights * logp))
    return model


def season_metrics(home, away):
    """Summarize each season separately, keeping extreme scorelines visible."""
    total = home + away
    return pd.DataFrame({
        "Goals per match": total.mean(axis=1),
        "Home margin": (home - away).mean(axis=1),
        "Draws": (home == away).sum(axis=1),
        "0–0 draws": (total == 0).sum(axis=1),
        "1–1 draws": ((home == 1) & (away == 1)).sum(axis=1),
        "Matches with 7+ goals": (total >= 7).sum(axis=1),
        "Most goals by one team": np.maximum(home, away).max(axis=1),
    })


def club_spread(games, home, away):
    """Across-club SD of realized goal difference per match in each season."""
    margin = home - away
    rates = []
    for team in sorted(set(games.team_id) | set(games.opponent_team_id)):
        hosts = games.team_id.eq(team).to_numpy(dtype=bool)
        visits = games.opponent_team_id.eq(team).to_numpy(dtype=bool)
        net = margin[:, hosts].sum(axis=1) - margin[:, visits].sum(axis=1)
        rates.append(net / (hosts.sum() + visits.sum()))
    return np.std(rates, axis=0)


def prior_checks(sides: pd.DataFrame, draws=2000, seed=42, scales=(0.15, 0.20, 0.25)):
    """Vary only the two team scales on the same 2024 schedule and seed."""
    games = sides.loc[sides.season.eq(2024) & sides.side.eq("home")]
    home = games.goals_for.to_numpy()[None, :]
    away = games.goals_against.to_numpy()[None, :]
    observed = season_metrics(home, away)
    observed["Club GD per match SD"] = club_spread(games, home, away)

    seasons = []
    tails = []
    for scale in scales:
        prior = pm.sample_prior_predictive(
            draws=draws, model=build_model(games, scale), random_seed=seed,
            return_inferencedata=False, var_names=["home_goals", "away_goals", "strength"],
        )
        home, away = prior["home_goals"], prior["away_goals"]
        simulated = season_metrics(home, away)
        simulated["Club GD per match SD"] = club_spread(games, home, away)
        strength = prior["strength"]
        gap = np.ptp(strength, axis=1)
        seasons.append(simulated.assign(
            Scale=scale, Weakest=strength.min(axis=1), Strongest=strength.max(axis=1), Gap=gap,
        ))
        peak = simulated["Most goals by one team"]
        tails.append({
            "Scale": scale,
            "Team scores 10+": peak.ge(10).mean(),
            "Team scores 13+": peak.ge(13).mean(),
            "Team scores 20+": peak.ge(20).mean(),
            "Absolute strength > 2": (np.abs(strength).max(axis=1) > 2).mean(),
            "Gap >= 4": (gap >= 4).mean(),
        })

    seasons = pd.concat(seasons, ignore_index=True)
    summary = seasons.melt(id_vars="Scale", var_name="Metric").groupby(["Metric", "Scale"])
    checks = summary["value"].quantile([0.05, 0.5, 0.95]).unstack()
    checks.columns = ["Prior p05", "Prior median", "Prior p95"]
    checks["MLS 2024"] = checks.index.get_level_values("Metric").map(observed.iloc[0])
    return {"checks": checks.reset_index(), "seasons": seasons, "tails": pd.DataFrame(tails)}
