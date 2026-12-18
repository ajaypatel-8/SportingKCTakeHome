"""Compare M4 with the saved equal-weight M2 forecasts."""

import pandas as pd

from team_strength import paths
from team_strength.models.comparison import comparison_tables, load_m2
from team_strength.models.poisson_validation import walk_forward
from team_strength.results import TEAM_MATCHES, write_tables


def main():
    baseline, daily = load_m2()
    sides = pd.read_parquet(paths.PROCESSED / TEAM_MATCHES)
    folder = paths.OUTPUTS / "npxg_2025"
    scored, fits = walk_forward(sides, folder / "cache", use_xg=True)
    tables = comparison_tables({"M2": baseline, "M4": scored}, {"M2": daily, "M4": fits})
    write_tables(folder, tables)
    scored.to_csv(paths.PREDICTIONS / "poisson_npxg_2025.csv", index=False)
    print(tables["comparison"].round(6).to_string(index=False))
    print(fits.agg({"divergences": "sum", "max_depth_hits": "sum", "max_r_hat": "max",
                    "min_bulk_ess": "min", "min_tail_ess": "min"}).to_string())
    print(fits.filter(regex="^beta_").tail(1).round(4).to_string(index=False))


if __name__ == "__main__":
    main()
