"""Build notebook 15 inputs from the saved forecasts and public MLS odds."""

import pandas as pd

from team_strength import paths
from team_strength.analysis.benchmarks import benchmark_tables
from team_strength.results import write_tables


def main():
    board = pd.read_csv(paths.OUTPUTS / "ratings" / "ratings.csv", dtype={"team_id": str})
    odds = pd.read_csv(paths.RAW / "market" / "USA.csv", encoding="utf-8-sig",
                       usecols=["League", "Season", "Date", "Home", "Away", "HG", "AG",
                                "AvgCH", "AvgCD", "AvgCA"])
    folder = paths.OUTPUTS / "validation_2026"
    if (folder / "review" / "sampling_review.csv").exists():
        folder = folder / "review"
    games = [
        pd.read_csv(folder / "predictions" / f"{name}.csv", parse_dates=["match_date"],
                    dtype={"match_id": str, "home_team_id": str, "away_team_id": str})
        for name in ["M4", "M5"]
    ]
    tables = benchmark_tables(board.loc[board.model.eq("M4")], odds, *games)
    write_tables(paths.OUTPUTS / "benchmarks", tables)
    for key in ["agreement", "scores"]:
        print(tables[key].round(5).to_string(index=False))
    cols = ["team_name", "rank", "market_rank", "rank_gap"]
    print(tables["clubs"][cols].to_string(index=False))


if __name__ == "__main__":
    main()
