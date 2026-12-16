"""Resume the 2025 M2 backtest and compare with the saved M0 and M1 forecasts."""

import pandas as pd

from team_strength import paths
from team_strength.models.poisson_validation import validation_tables, walk_forward
from team_strength.results import BASELINE, ELO, TEAM_MATCHES, write_tables


def main():
    sides = pd.read_parquet(paths.PROCESSED / TEAM_MATCHES)
    folder = paths.OUTPUTS / "poisson_2025"
    baseline, elo = [
        pd.read_csv(
            paths.PREDICTIONS / name,
            dtype={"match_id": str, "home_team_id": str, "away_team_id": str},
            parse_dates=["match_date", "history_through"],
        )
        for name in (BASELINE, ELO)
    ]
    scored, daily = walk_forward(sides, folder / "cache")
    if len(scored) != 510 or len(daily) != 97:
        raise ValueError("Expected all 510 matches on 97 dates.")
    tables = validation_tables(scored, daily, baseline, elo)
    write_tables(folder, tables)
    scored.to_csv(paths.PREDICTIONS / "poisson_2025.csv", index=False)
    print(tables["comparison"].to_string(index=False))
    print(f"{daily.review.sum()} of {len(daily)} fits flagged for review.")


if __name__ == "__main__":
    main()
