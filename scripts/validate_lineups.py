"""Compare confirmed starting XI forecasts with M4 on the same 2025 dates."""

import pandas as pd

from team_strength import paths
from team_strength.data.loaders import load_tables
from team_strength.models.comparison import comparison_tables
from team_strength.models.personnel import evaluate_lineups, load_m4, prematch_gap
from team_strength.models.poisson_validation import walk_forward
from team_strength.results import TEAM_MATCHES, write_tables


def main():
    baseline, daily = load_m4()
    sides = pd.read_parquet(paths.PROCESSED / TEAM_MATCHES)
    raw = load_tables("sb_lineups", "sb_player_match")
    gap = prematch_gap(sides, raw["sb_lineups"], raw["sb_player_match"])
    print(f"Comparable matches: {gap.loc[baseline.match_id].count()} of {len(baseline)}", flush=True)
    folder = paths.OUTPUTS / "personnel_2025"
    forecasts, fits = walk_forward(sides, folder / "cache", use_xg=True, lineup_gap=gap)
    scored, effects = evaluate_lineups(forecasts, baseline)
    tables = comparison_tables({"M4": baseline, "M5": scored}, {"M4": daily, "M5": fits},
                               benchmark="M4")
    write_tables(folder, tables | effects)
    scored.to_csv(paths.PREDICTIONS / "poisson_lineup_2025.csv", index=False)
    print(tables["comparison"].round(6).to_string(index=False))
    print(fits.agg({"divergences": "sum", "max_depth_hits": "sum", "max_r_hat": "max",
                    "min_bulk_ess": "min", "min_tail_ess": "min"}).to_string())
    print(fits.filter(regex="^gamma").tail(1).round(4).to_string(index=False))
    print(effects["groups"].round(5).to_string(index=False))


if __name__ == "__main__":
    main()
