"""Evaluate M4 against three benchmarks and test confirmed lineups separately."""

import argparse

import pandas as pd

from team_strength import paths
from team_strength.data.loaders import load_tables
from team_strength.data.preparation import build_team_matches, forecast_games
from team_strength.models.baseline import evaluate_baseline
from team_strength.models.comparison import replace_reviewed
from team_strength.models.elo import evaluate_selected
from team_strength.models.personnel import evaluate_lineups, prematch_gap
from team_strength.models.poisson_validation import validation_tables, walk_forward
from team_strength.results import write_tables


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--review", action="store_true", help="Refit only flagged model dates.")
    review = parser.parse_args().review
    raw = load_tables("sb_matches", "sb_team_match")
    sides = build_team_matches(raw["sb_matches"], raw["sb_team_match"], seasons=(2024, 2025, 2026))
    games = forecast_games(sides)
    if games.groupby("season").size().to_dict() != {2024: 493, 2025: 510, 2026: 510}:
        raise ValueError("Unexpected regular-season coverage.")
    if not sides.groupby(["season", "team_id"]).size().eq(34).all():
        raise ValueError("Expected 34 matches per club each season.")

    original = paths.OUTPUTS / "validation_2026"
    folder = original / "review" if review else original
    if review:
        first = pd.read_csv(original / "daily.csv", parse_dates=["match_date"])
        if not first.review.any():
            print("No flagged dates to review.")
            return
        changes = []
    baseline, _ = evaluate_baseline(games, season=2026)
    elo = evaluate_selected(games)
    dates = baseline.match_date.nunique()
    fits = []
    models = {"M0": baseline, "M1": elo}
    players = load_tables("sb_lineups", "sb_player_match")
    gap = prematch_gap(sides, players["sb_lineups"], players["sb_player_match"], season=2026)
    print(f"Comparable lineups: {gap.loc[baseline.match_id].count()} of {len(baseline)}", flush=True)
    for name in ["M4", "M2", "M5"]:
        flagged = None
        if review:
            prior = first.loc[first.model.eq(name)]
            flagged = prior.loc[prior.review, "match_date"]
            saved = pd.read_csv(
                original / "predictions" / f"{name}.csv",
                dtype={"match_id": str, "home_team_id": str, "away_team_id": str},
                parse_dates=["match_date", "history_through"],
            )
            if flagged.empty:
                fits.append(prior)
                models[name] = saved
                continue
        print(f"{name} · {dates if flagged is None else len(flagged)} fits", flush=True)
        scored, daily = walk_forward(
            sides, folder / "cache" / name, season=2026, use_xg=name != "M2",
            lineup_gap=gap if name == "M5" else None, review_dates=flagged,
        )
        if review:
            scored, shifts = replace_reviewed(saved, scored)
            changes.append(shifts.assign(model=name))
            daily = pd.concat([prior.loc[~prior.review], daily], ignore_index=True)
            daily = daily.sort_values("match_date")
        if len(daily) != dates or set(daily.match_date) != set(baseline.match_date):
            raise ValueError(f"Missing or duplicate fit dates for {name}.")
        fits.append(daily.assign(model=name))
        models[name] = scored
        print(f"{name} · {daily.review.sum()} dates flagged for review", flush=True)

    models["M5"], effects = evaluate_lineups(models["M5"], models["M4"])
    tables = validation_tables(
        models["M4"], pd.concat(fits, ignore_index=True), baseline, elo,
        m2=models["M2"], m5=models["M5"],
    )
    if review:
        keys = ["model", "match_date"]
        metrics = ["divergences", "max_r_hat", "min_bulk_ess", "min_tail_ess", "review"]
        shifts = pd.concat(changes, ignore_index=True)
        shifts = shifts.merge(first[keys + metrics], on=keys, validate="1:1")
        shifts = shifts.merge(tables["daily"][keys + metrics], on=keys, validate="1:1",
                              suffixes=("_before", "_after"))
        tables["sampling_review"] = shifts
        print(shifts.to_string(index=False, float_format="{:.5f}".format))
    write_tables(folder, tables | effects)
    write_tables(folder / "predictions", models)
    print(tables["comparison"].round(6).to_string(index=False))
    print(tables["paired"].round(6).to_string(index=False))


if __name__ == "__main__":
    main()
