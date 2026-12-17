"""Screen total player OBV against saved M4 forecasts for notebook 11."""

import pandas as pd

from team_strength import paths
from team_strength.analysis.lineups import lineup_tables
from team_strength.data.loaders import load_tables
from team_strength.results import TEAM_MATCHES, write_tables


def main():
    sides = pd.read_parquet(paths.PROCESSED / TEAM_MATCHES)
    forecasts = pd.read_csv(paths.PREDICTIONS / "poisson_npxg_2025.csv",
                            dtype={k: str for k in ["match_id", "home_team_id", "away_team_id"]})
    raw = load_tables("sb_lineups", "sb_player_match")
    tables = lineup_tables(sides, raw["sb_lineups"], raw["sb_player_match"], forecasts)
    write_tables(paths.OUTPUTS / "lineups_2025", tables)
    print(f"Comparable matches: {tables['errors'].gap.count()} of {len(forecasts)}")
    print(tables["groups"].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
