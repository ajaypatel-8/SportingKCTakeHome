"""Build the exploratory tables for notebooks 02 and 10."""

import pandas as pd

from team_strength import paths
from team_strength.analysis.feature_screen import screen_features
from team_strength.analysis.persistence import persistence_tables
from team_strength.analysis.scoring import club_tables, scoring_tables
from team_strength.data.loaders import load_tables
from team_strength.results import TEAM_MATCHES, write_tables


def main(processed=paths.PROCESSED, outputs=paths.OUTPUTS):
    sides = pd.read_parquet(processed / TEAM_MATCHES)
    tables = scoring_tables(sides) | club_tables(sides) | persistence_tables(sides)
    tables["feature_screen"] = screen_features(sides, load_tables("sb_team_match")["sb_team_match"])
    write_tables(outputs / "tables" / "eda", tables)
    print(f"Saved {len(tables)} exploratory tables.")


if __name__ == "__main__":
    main()
