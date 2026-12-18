"""Check M2 priors against the 2024 regular season."""

import pandas as pd

from team_strength import paths
from team_strength.models.poisson import prior_checks
from team_strength.results import TEAM_MATCHES, write_tables


def main(processed=paths.PROCESSED, outputs=paths.OUTPUTS):
    tables = prior_checks(pd.read_parquet(processed / TEAM_MATCHES))
    write_tables(outputs / "tables" / "priors", tables)
    print("Share of simulated seasons with each event")
    print(tables["tails"].set_index("Scale").map("{:.2%}".format).to_string())


if __name__ == "__main__":
    main()
