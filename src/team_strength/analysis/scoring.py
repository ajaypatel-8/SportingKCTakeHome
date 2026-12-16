"""League scoring distributions, venue splits and club profiles."""

import numpy as np
import pandas as pd
from scipy.stats import poisson


def goal_frequencies(goals):
    labels = ["0", "1", "2", "3", "4", "5+"]
    bins = np.arange(len(labels))
    observed = goals.clip(upper=5).value_counts(normalize=True).reindex(bins, fill_value=0)
    model = poisson(goals.mean())
    expected = np.r_[model.pmf(bins[:-1]), model.sf(4)]
    return pd.DataFrame({"Observed": observed.to_numpy(), "Poisson": expected}, index=labels)


def scoring_tables(sides):
    games = sides.loc[sides.side.eq("home")]
    tables = {}
    dispersion = sides.groupby(["season", "side"]).goals_for.agg(["size", "mean", "var"])
    dispersion["variance_to_mean"] = dispersion["var"] / dispersion["mean"]
    tables["goal_dispersion"] = dispersion.reset_index()

    total = games.goals_for + games.goals_against
    events = pd.DataFrame({
        "draw": games.goal_diff.eq(0), "goalless": total.eq(0), "five_or_more": total.ge(5)
    })
    tables["match_events_pct"] = (100 * events.groupby(games.season).mean()).reset_index()
    scores = games.value_counts(["goals_for", "goals_against"]).rename("matches")
    tables["scorelines"] = scores.rename_axis(["home", "away"]).reset_index()

    home = goal_frequencies(games.goals_for)
    away = goal_frequencies(games.goals_against)
    tables["goal_frequencies"] = pd.concat({"home": home, "away": away}).rename_axis(
        ["side", "goals"]
    ).reset_index()
    labels = home.index
    bins = np.arange(len(labels))
    observed = pd.crosstab(
        games.goals_for.clip(upper=5), games.goals_against.clip(upper=5), normalize=True
    ).reindex(index=bins, columns=bins, fill_value=0).to_numpy()
    expected = np.outer(home["Poisson"], away["Poisson"])
    assert np.isclose(observed.sum(), 1) and np.isclose(expected.sum(), 1)
    gap = 100 * (observed - expected)
    for name, matrix in [
        ("scoreline_observed", observed), ("scoreline_expected", expected),
        ("scoreline_gap_pp", gap),
    ]:
        tables[name] = pd.DataFrame(matrix, index=labels, columns=labels).rename_axis(
            "home"
        ).reset_index()
    return tables


def club_tables(sides):
    games = sides.loc[sides.side.eq("home")]
    tables = {}
    venue = games.loc[~games.neutral_ground].copy()
    venue["home_win_pct"] = 100 * venue.goal_diff.gt(0)
    venue["draw_pct"] = 100 * venue.goal_diff.eq(0)
    venue["away_win_pct"] = 100 * venue.goal_diff.lt(0)
    league = venue.groupby("season").agg(
        matches=("match_id", "size"), home_win_pct=("home_win_pct", "mean"),
        draw_pct=("draw_pct", "mean"), away_win_pct=("away_win_pct", "mean"),
        home_goals=("goals_for", "mean"), away_goals=("goals_against", "mean"),
        home_margin=("goal_diff", "mean"), home_npxg=("npxg_for", "mean"),
        away_npxg=("npxg_against", "mean"), home_npxg_margin=("npxg_diff", "mean"),
    )
    tables["home_advantage"] = league.reset_index()

    keys = ["season", "team_id", "team_name"]
    by_venue = sides.loc[~sides.neutral_ground].groupby(keys + ["side"]).agg(
        matches=("match_id", "size"), scored=("goals_for", "mean"),
        conceded=("goals_against", "mean"), margin=("goal_diff", "mean"),
        npxg_margin=("npxg_diff", "mean"),
    )
    tables["team_venue"] = by_venue.reset_index()
    change = by_venue.xs("home", level="side") - by_venue.xs("away", level="side")
    tables["venue_change"] = change.reset_index()
    clubs = sides.groupby(keys).agg(
        matches=("match_id", "size"), ppg=("points", "mean"),
        goals_for=("goals_for", "mean"), goals_against=("goals_against", "mean"),
        goal_diff=("goal_diff", "mean"), npxg_for=("npxg_for", "mean"),
        npxg_against=("npxg_against", "mean"), npxg_diff=("npxg_diff", "mean"),
        np_shots=("np_shots", "mean"),
    )
    totals = sides.groupby(keys)[["npxg_for", "np_shots"]].sum()
    clubs["npxg_per_shot"] = totals.npxg_for / totals.np_shots.replace(0, np.nan)
    clubs["margin_gap"] = clubs.goal_diff - clubs.npxg_diff
    clubs = clubs.reset_index().sort_values(["season", "ppg"], ascending=[True, False])
    assert len(clubs) == 59
    skc = clubs.team_id.eq("637")
    assert skc.sum() == 2
    tables["team_seasons"] = clubs
    metrics = ["goals_for", "goals_against", "npxg_for", "npxg_against"]
    spread = clubs.groupby("season")[metrics].std()
    for season, group in clubs.groupby("season"):
        spread.loc[season, "creation_prevention_r"] = group.npxg_for.corr(-group.npxg_against)
    tables["club_spread"] = spread.reset_index()
    return tables
