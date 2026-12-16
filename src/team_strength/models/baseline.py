"""M0 uses the same league outcome frequencies for every fixture on a date."""

import pandas as pd

from team_strength.validation import OUTCOMES


def league_baseline(history: pd.DataFrame, schedule: pd.DataFrame) -> pd.DataFrame:
    """Estimate home, draw and away probabilities from all prior results."""
    if history.empty or not history.outcome.isin(OUTCOMES).all():
        raise ValueError("Expected completed matches with known outcomes.")
    rates = history.outcome.value_counts(normalize=True)
    return schedule.assign(
        model="league_baseline",
        history_through=history.match_date.max(),
        history_matches=len(history),
        **{f"p_{label}": rates.get(label, 0.0) for label in OUTCOMES},
    )
