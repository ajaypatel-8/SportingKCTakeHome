"""Resume the three M3 experiments without refitting M2."""

import pandas as pd

from team_strength import paths
from team_strength.models.poisson_validation import check_fixtures, walk_forward
from team_strength.models.recency import HALF_LIVES, comparison_tables
from team_strength.results import TEAM_MATCHES, write_tables


def main():
    sides = pd.read_parquet(paths.PROCESSED / TEAM_MATCHES)
    folder = paths.OUTPUTS / "recency_2025"
    baseline = pd.read_csv(
        paths.PREDICTIONS / "poisson_2025.csv",
        dtype={"match_id": str, "home_team_id": str, "away_team_id": str},
        parse_dates=["match_date", "history_through"],
    )
    daily = pd.read_csv(paths.OUTPUTS / "poisson_2025" / "daily.csv", parse_dates=["match_date"])
    if len(baseline) != 510 or daily.match_date.nunique() != 97:
        raise ValueError("Run validate_poisson.py first to build the full 2025 comparison.")
    models = {"M2": baseline}
    diagnostics = {"M2": daily.assign(weight_sum=daily.history_matches)}
    for days in HALF_LIVES:
        name = f"M3 {days}d"
        print(f"{name} · checking 97 forecast dates", flush=True)
        scored, fits = walk_forward(sides, folder / "cache", half_life=days)
        check_fixtures(scored, baseline)
        scored.to_csv(paths.PREDICTIONS / f"poisson_{days}d_2025.csv", index=False)
        models[name], diagnostics[name] = scored, fits
        print(f"{name} · log loss {scored.log_loss.mean():.6f} · {fits.review.sum()} flagged dates")
    tables = comparison_tables(models, diagnostics)
    write_tables(folder, tables)
    print(tables["comparison"].round(6).to_string(index=False))


if __name__ == "__main__":
    main()
