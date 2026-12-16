import numpy as np
import pandas as pd
import pytest

from team_strength.analysis.persistence import club_weights, correlations
from team_strength.analysis.scoring import goal_frequencies


def test_club_resamples_keep_seasons_paired_and_reproduce():
    index = pd.MultiIndex.from_product(
        [[2024, 2025], ["A", "B", "C"]], names=["season", "team_id"]
    )
    weights = club_weights(index, samples=20)
    np.testing.assert_array_equal(weights, club_weights(index, samples=20))
    np.testing.assert_array_equal(weights[:, :3], weights[:, 3:])
    assert (weights[:, :3].sum(axis=1) == 3).all()


def test_weighted_correlation_matches_explicit_resampling():
    x = pd.Series([1.0, 4.0, 2.0, 3.0])
    y = pd.Series([3.0, 2.0, 5.0, 1.0])
    observed, draws = correlations(x, y, np.array([[2, 0, 1, 1]]))
    indices = [0, 0, 2, 3]
    assert observed == pytest.approx(x.corr(y))
    assert draws[0] == pytest.approx(x.iloc[indices].corr(y.iloc[indices]))


def test_score_distribution_keeps_five_or_more_as_one_bin():
    table = goal_frequencies(pd.Series([0, 1, 5, 7]))
    assert table.loc["5+", "Observed"] == 0.5
    np.testing.assert_allclose(table.sum(), [1, 1])
