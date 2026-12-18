"""Fit 2024 once before deciding how to run daily validation."""

import pandas as pd

from team_strength import paths
from team_strength.models.poisson_fit import fit_2024
from team_strength.results import TEAM_MATCHES, write_tables


def main():
    sides = pd.read_parquet(paths.PROCESSED / TEAM_MATCHES)
    tables = fit_2024(sides)
    write_tables(paths.OUTPUTS / "fit_2024", tables)
    print(tables["run"].T.to_string(header=False))
    print(tables["checks"].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
