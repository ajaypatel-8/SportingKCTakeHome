"""Package the dashboard as a standalone, offline HTML file."""

import json
from base64 import b64encode

import numpy as np
import pandas as pd

from team_strength import paths
from team_strength.visualization.dashboard import (
    league_table,
    matchups,
    pairwise_comparisons,
    replays,
    review_series,
    team_profiles,
)


def main():
    folder = paths.OUTPUTS / "ratings"
    market = paths.OUTPUTS / "benchmarks" / "clubs.csv"
    paths_by_club = pd.read_csv(folder / "history.csv")
    clubs = league_table(
        pd.read_csv(folder / "ratings.csv"),
        paths_by_club,
        pd.read_csv(market) if market.exists() else None,
    )
    defense = paths.OUTPUTS / "defense"
    profiles = team_profiles(
        pd.read_csv(defense / "clubs.csv"), pd.read_csv(defense / "comparison.csv"),
        pd.Timestamp(clubs.through.iloc[0]).year,
    )
    expected = pd.MultiIndex.from_product([clubs.team_id, ["Full season", "First 17", "Last 17"]])
    actual = profiles.set_index(["team_id", "period"]).index
    if not actual.is_unique or not expected.isin(actual).all():
        raise ValueError("Expected a profile for every rated club and period.")
    review = review_series(
        pd.read_csv(paths.OUTPUTS / "skc_2026" / "review.csv"), paths_by_club, 2026
    )
    features = pd.read_csv(folder / "features.csv")
    with np.load(folder / "M4_draws.npz") as draws:
        pairs = pairwise_comparisons(clubs, features, draws)
        print("Calculating home, neutral and away forecasts…", flush=True)
        scenarios = matchups(clubs, features, draws)
    validation = paths.OUTPUTS / "validation_2026"
    if (validation / "review" / "sampling_review.csv").exists():
        validation = validation / "review"
    predictions = validation / "predictions"
    history = replays(pd.read_csv(predictions / "M4.csv"), pd.read_csv(predictions / "M5.csv"))
    scores = pd.read_csv(validation / "comparison.csv")
    m4 = scores.set_index("model").loc["M4"]
    scores = scores[["model", "matches", "log_loss", "brier"]]
    benchmark = market.with_name("scores.csv")
    if market.exists() and benchmark.exists():
        odds = pd.read_csv(benchmark)
        scores = pd.concat([scores, odds.loc[odds.model.eq("Closing market"), scores.columns]])
    if not scores.matches.eq(len(history)).all():
        raise ValueError("Performance scores and match replays must cover the same season.")
    calibration = pd.read_csv(validation / "calibration.csv")
    performance = {
        "draws": [round(m4.expected_draws), int(m4.actual_draws)],
        "scores": scores.to_dict("records"),
        "calibration": calibration.loc[calibration.model.eq("M4")].to_dict("records"),
        "margins": pd.read_csv(validation / "margins.csv").to_dict("records"),
    }
    clubs["comparisons"] = clubs.team_id.map(pairs)
    assets = paths.ROOT / "presentation" / "dashboard"
    clubs["crest"] = [
        "data:image/png;base64," + b64encode(
            (assets / "crests" / f"{team_id}.png").read_bytes()
        ).decode("ascii")
        for team_id in clubs.team_id
    ]
    page = (assets / "index.html").read_text(encoding="utf-8")
    page = page.replace("/* CSS */", (assets / "styles.css").read_text(encoding="utf-8"))
    scripts = ["dashboard.js", "comparison.js", "simulator.js", "analysis.js", "performance.js"]
    code = "\n".join((assets / name).read_text(encoding="utf-8") for name in scripts)
    page = page.replace("/* JS */", code)
    data = clubs.to_json(orient="records", double_precision=6).replace("<", r"\u003c")
    page = page.replace("<!-- MATCHUPS -->", json.dumps(scenarios, allow_nan=False))
    page = page.replace("<!-- PROFILES -->", profiles.to_json(orient="records", double_precision=6))
    page = page.replace("<!-- REVIEW -->", review.to_json(orient="records", double_precision=6))
    page = page.replace("<!-- REPLAYS -->", history.to_json(orient="records", double_precision=6))
    page = page.replace("<!-- PERFORMANCE -->", json.dumps(performance, allow_nan=False))
    output = paths.OUTPUTS / "SportingKC.html"
    output.write_text(page.replace("<!-- DATA -->", data), encoding="utf-8")
    print(f"{len(clubs)} clubs · {output}")


if __name__ == "__main__":
    main()
