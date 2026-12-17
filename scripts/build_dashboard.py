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
)


def main():
    folder = paths.OUTPUTS / "ratings"
    market = paths.OUTPUTS / "benchmarks" / "clubs.csv"
    clubs = league_table(
        pd.read_csv(folder / "ratings.csv"),
        pd.read_csv(folder / "history.csv"),
        pd.read_csv(market) if market.exists() else None,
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
    scripts = ["dashboard.js", "comparison.js", "simulator.js"]
    code = "\n".join((assets / name).read_text(encoding="utf-8") for name in scripts)
    page = page.replace("/* JS */", code)
    data = clubs.to_json(orient="records", double_precision=6).replace("<", r"\u003c")
    page = page.replace("<!-- MATCHUPS -->", json.dumps(scenarios, allow_nan=False))
    page = page.replace("<!-- REPLAYS -->", history.to_json(orient="records", double_precision=6))
    output = paths.OUTPUTS / "SportingKC.html"
    output.write_text(page.replace("<!-- DATA -->", data), encoding="utf-8")
    print(f"{len(clubs)} clubs · {output}")


if __name__ == "__main__":
    main()
