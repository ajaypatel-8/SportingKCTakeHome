"""Compare the selected Elo settings with league frequencies on 2025 matches."""

import pandas as pd

from team_strength import paths
from team_strength.data.preparation import forecast_games
from team_strength.models.elo import elo_tables, evaluate_grid
from team_strength.results import BASELINE, ELO, TEAM_MATCHES, write_tables


def main(processed=paths.PROCESSED, outputs=paths.OUTPUTS):
    sides = pd.read_parquet(processed / TEAM_MATCHES)
    predictions = outputs / "predictions"
    baseline = pd.read_csv(predictions / BASELINE, dtype={"match_id": str})
    league, grid, runs = evaluate_grid(forecast_games(sides))
    scored, tables = elo_tables(sides, baseline, league, grid, runs)
    scored.to_csv(predictions / ELO, index=False)
    write_tables(outputs / "tables" / "elo", tables)
    print(f"M1 · {len(grid)} settings · selected log loss {scored.log_loss.mean():.8f}")


if __name__ == "__main__":
    main()
