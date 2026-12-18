import pandas as pd
import pytest

from team_strength import paths
from team_strength.results import validation_folder, write_tables, write_validation


@pytest.fixture
def validation(tmp_path, monkeypatch):
    monkeypatch.setattr(paths, "OUTPUTS", tmp_path)
    return tmp_path / "validation_2026"


def test_new_run_retires_previous_review_even_if_same_dates_are_flagged(validation):
    daily = pd.DataFrame({"model": ["M4"], "match_date": ["2026-03-15"], "review": [True]})
    report = daily[["model", "match_date"]]
    write_validation(validation, {"daily": daily}, {})
    write_validation(validation, {"daily": daily.assign(review=False)}, {}, review_report=report)
    assert validation_folder() == validation / "review"

    write_validation(validation, {"daily": daily}, {})
    assert validation_folder() == validation


def test_unflagged_run_ignores_leftover_review(validation):
    daily = pd.DataFrame({"model": ["M4"], "match_date": ["2026-03-15"], "review": [True]})
    report = daily[["model", "match_date"]]
    write_tables(validation, {"daily": daily})
    write_tables(validation / "review", {"sampling_review": report})
    assert validation_folder() == validation / "review"

    # Older runs could leave the report in place when there was nothing to refit.
    write_tables(validation, {"daily": daily.assign(review=False)})
    assert validation_folder() == validation
    write_tables(validation, {"daily": daily.assign(model="M5")})
    assert validation_folder() == validation
