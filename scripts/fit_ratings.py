"""Fit M4 and M5 through the last regular-season match and rebuild historical paths."""

import numpy as np
import pandas as pd

from team_strength import paths
from team_strength.data.loaders import load_tables
from team_strength.data.preparation import build_team_matches
from team_strength.models import npxg, ratings
from team_strength.models.personnel import prematch_gap
from team_strength.results import write_tables


def load_history(model, sides):
    folder = paths.OUTPUTS / "validation_2026"
    if (folder / "review" / "sampling_review.csv").exists():
        folder = folder / "review"
    file = "poisson_npxg_2025.csv" if model == "M4" else "poisson_lineup_2025.csv"
    frames = [
        pd.read_csv(path, dtype={"match_id": str, "home_team_id": str, "away_team_id": str},
                    parse_dates=["match_date", "history_through"])
        for path in [paths.PREDICTIONS / file, folder / "predictions" / f"{model}.csv"]
    ]
    return ratings.prematch_history(pd.concat(frames, ignore_index=True), sides).assign(model=model)


def main():
    raw = load_tables("sb_matches", "sb_team_match", "sb_lineups", "sb_player_match")
    sides = build_team_matches(raw["sb_matches"], raw["sb_team_match"], seasons=(2024, 2025, 2026))
    home = sides.loc[sides.side.eq("home")]
    if home.groupby("season").size().to_dict() != {2024: 493, 2025: 510, 2026: 510}:
        raise ValueError("Expected all 1,513 completed regular-season matches.")
    models = ["M4", "M5"]
    history = pd.concat([load_history(name, sides) for name in models], ignore_index=True)
    games = home.join(npxg.prematch_features(sides), on="match_id")
    gap = prematch_gap(sides, raw["sb_lineups"], raw["sb_player_match"], season=2026)
    closing = ratings.closing_features(sides)
    names = sides.groupby("team_id").team_name.last()
    through = games.match_date.max()
    folder = paths.OUTPUTS / "ratings"
    folder.mkdir(parents=True, exist_ok=True)
    results = []
    for name in models:
        print(f"{name} · {len(games)} matches through {through.date()}", flush=True)
        training = games if name == "M4" else games.join(gap.rename("lineup_gap"), on="match_id")
        tables, posterior = ratings.fit_snapshot(training, closing, names, seed=20261109)
        results.append({k: v.assign(model=name, through=through) for k, v in tables.items()})
        np.savez_compressed(folder / f"{name}_draws.npz", team=posterior.team.values.astype(str),
                            **{k: v.values for k, v in posterior.data_vars.items()})
        print(tables["fits"].round(5).to_string(index=False))
    combined = {key: pd.concat([result[key] for result in results], ignore_index=True)
                for key in results[0]}
    write_tables(folder, {**combined, "history": history,
                          "features": closing.reset_index().assign(through=through)})
    board = combined["ratings"]
    print(board.loc[board.model.eq("M4"), ["rank", "team_name", "goals_for", "goals_against",
                                           "strength", "p05", "p95"]].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
