"""Run M0 on the 2025 validation schedule."""

import pandas as pd

from team_strength import paths
from team_strength.data.preparation import forecast_games
from team_strength.models.baseline import evaluate_baseline
from team_strength.results import BASELINE, TEAM_MATCHES, write_tables


def main(processed=paths.PROCESSED, outputs=paths.OUTPUTS):
    games = forecast_games(pd.read_parquet(processed / TEAM_MATCHES))
    scored, tables = evaluate_baseline(games)
    predictions = outputs / "predictions"
    predictions.mkdir(parents=True, exist_ok=True)
    scored.to_csv(predictions / BASELINE, index=False)
    write_tables(outputs / "tables" / "validation", {
        f"league_baseline_2025_{name}": data for name, data in tables.items()
    })
    print(f"M0 · {len(scored)} matches · log loss {scored.log_loss.mean():.8f}")


if __name__ == "__main__":
    main()
