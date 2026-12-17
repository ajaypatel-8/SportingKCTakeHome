"""Compare historical MLS signals using the same club resamples for each metric."""

import numpy as np
import pandas as pd


def window(ordered, start, end):
    """One row per club-season over inclusive match numbers, with per-match rates."""
    club_key = ["season", "team_id"]
    block = ordered.loc[ordered.game_no.between(start, end)].groupby(club_key)
    assert block.ngroups == 59 and block.size().eq(end - start + 1).all()
    cols = ["points", "goal_diff", "npxg_diff", "goals_for", "goals_against",
            "npxg_for", "npxg_against", "np_shots"]
    rates = block[cols].mean().rename(columns={"points": "ppg"})
    shots = block.np_shots.sum()
    rates["npxg_per_shot"] = block.npxg_for.sum() / shots.replace(0, np.nan)
    rates["scoring_gap"] = rates.goals_for - rates.npxg_for
    return rates


def club_weights(index, samples=2000, seed=42):
    """Resample clubs as units so both seasons always share a multiplicity."""
    codes, clubs = pd.factorize(index.get_level_values("team_id"))
    rng = np.random.default_rng(seed)
    n = len(clubs)
    counts = rng.multinomial(n, np.full(n, 1 / n), size=samples)
    return counts[:, codes]


def correlations(history, outcome, weights):
    """Observed Pearson r and the same statistic for each club resample."""
    if not history.index.equals(outcome.index):
        raise ValueError("Club-season indices must match.")
    x, y = history.to_numpy(), outcome.to_numpy()
    assert np.isfinite(x).all() and np.isfinite(y).all()
    w = weights / weights.sum(axis=1, keepdims=True)
    dx = x - (w @ x)[:, None]
    dy = y - (w @ y)[:, None]
    covariance = (w * dx * dy).sum(axis=1)
    scale = np.sqrt((w * dx**2).sum(axis=1) * (w * dy**2).sum(axis=1))
    return history.corr(outcome), covariance / scale


def compare_signals(history, outcome, weights):
    season_ids = history.index.get_level_values("season")
    records = []
    for metric, values in history.items():
        r, draws = correlations(values, outcome, weights)
        low, high = np.quantile(draws, [0.025, 0.975])
        row = {"history": metric, "target": outcome.name, "r": r, "low": low, "high": high}
        for year in (2024, 2025):
            mask = season_ids == year
            row[f"r_{year}"] = values[mask].corr(outcome[mask])
        records.append(row)
    return pd.DataFrame(records)


def number_games(sides):
    ordered = sides.sort_values(["season", "team_id", "match_date"]).copy()
    club_key = ["season", "team_id"]
    if set(ordered.season) != {2024, 2025}:
        raise ValueError("Expected only the 2024 and 2025 development seasons.")
    assert not ordered.duplicated(club_key + ["match_date"]).any()
    ordered["game_no"] = ordered.groupby(club_key).cumcount() + 1
    return ordered


def persistence_tables(sides):
    tables = {}
    ordered = number_games(sides)
    early, late = window(ordered, 1, 17), window(ordered, 18, 34)
    assert early.index.equals(late.index)
    halves = early.add_prefix("first_").join(late.add_prefix("last_")).reset_index()
    tables["season_halves"] = halves
    weights = club_weights(early.index)
    repeat = pd.concat(
        [compare_signals(early[[col]], late[col], weights) for col in early], ignore_index=True
    )
    tables["repeatability"] = repeat

    candidates = {
        "goal_diff": ["ppg", "goal_diff", "npxg_diff"],
        "goals_for": ["goals_for", "npxg_for", "np_shots", "npxg_per_shot"],
        "goals_against": ["goals_against", "npxg_against"],
    }
    signals = pd.concat(
        [compare_signals(early[cols], late[target], weights)
         for target, cols in candidates.items()],
        ignore_index=True,
    )
    tables["future_goals"] = signals

    # Directly compare npxG with goals on paired draws for each outcome.
    contrasts = []
    for target, metric in [("goal_diff", "npxg_diff"), ("goals_for", "npxg_for"),
                           ("goals_against", "npxg_against")]:
        r_xg, draws_xg = correlations(early[metric], late[target], weights)
        r_goals, draws_goals = correlations(early[target], late[target], weights)
        low, high = np.quantile(draws_xg - draws_goals, [0.025, 0.975])
        contrasts.append({"target": target, "delta_r": r_xg - r_goals, "low": low, "high": high})

    tables["npxg_comparison"] = pd.DataFrame(contrasts)

    blocks = {
        "First 5": window(ordered, 1, 5), "Last 5": window(ordered, 13, 17),
        "Last 10": window(ordered, 8, 17), "All 17": early,
    }
    next_five = window(ordered, 18, 22).goal_diff
    recency = pd.concat(
        [compare_signals(block[["goal_diff", "npxg_diff"]], next_five, weights).assign(window=label)
         for label, block in blocks.items()], ignore_index=True
    )
    tables["recency"] = recency

    before = late.loc[2024]
    after = early.loc[2025].reindex(before.index)
    end = late.loc[2025].reindex(before.index)
    assert len(before) == 29 and not after.isna().any().any() and not end.isna().any().any()
    carryover = []
    for period, past, future in [
        ("Across offseason", before, after), ("Within 2025", after, end)
    ]:
        for metric in ["ppg", "goal_diff", "npxg_diff", "npxg_for", "npxg_against"]:
            carryover.append({
                "period": period, "clubs": len(past), "metric": metric,
                "repeat_r": past[metric].corr(future[metric]),
                "future_goal_diff_r": past[metric].corr(future.goal_diff),
            })
    tables["offseason"] = pd.DataFrame(carryover)
    return tables
