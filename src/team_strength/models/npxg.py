"""M4 · Expanding non-penalty xG relative to the league before each matchday."""

PRIOR_MATCHES = 5
SAMPLING = {"tune": 1500, "draws": 1500, "target_accept": 0.95}
FEATURES = ["home_xgf", "home_xga", "away_xgf", "away_xga"]


def prematch_features(sides):
    """Return centered, shrunk rates indexed by fixture. Debutants start at zero."""
    rows = sides.assign(day=sides.match_date.dt.normalize(), games=1)
    stats = ["npxg_for", "npxg_against", "games"]
    if rows[stats].isna().any().any():
        raise ValueError("Missing non-penalty xG in match history.")
    league = rows.groupby("day")[stats].sum().cumsum().shift(fill_value=0)
    mean = league.npxg_for / league.games.clip(lower=1)
    daily = rows.groupby(["team_id", "day"])[stats].sum()
    totals = daily.groupby(level="team_id").cumsum()
    prior = totals.groupby(level="team_id").shift(fill_value=0)
    baseline = prior.index.get_level_values("day").map(mean).to_numpy()
    # (total + k * mean) / (n + k) - mean
    for name, column in [("xgf", "npxg_for"), ("xga", "npxg_against")]:
        prior[name] = (prior[column] - prior.games * baseline) / (prior.games + PRIOR_MATCHES)
    rows = rows.join(prior[["xgf", "xga"]], on=["team_id", "day"])
    features = rows.pivot(index="match_id", columns="side", values=["xgf", "xga"])
    features.columns = [f"{side}_{metric}" for metric, side in features.columns]
    if features.isna().any().any():
        raise ValueError("Expected both teams for each fixture.")
    return features[FEATURES]
