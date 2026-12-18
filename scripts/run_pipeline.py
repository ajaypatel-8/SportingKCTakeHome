"""Rebuild the development artifacts, optionally checking a previous run first."""

import argparse
from pathlib import Path
from shutil import copytree
from tempfile import TemporaryDirectory

import pandas as pd
from development import run_baseline, run_elo, run_priors
from preparation import prepare_data, run_audit, run_eda

from team_strength import paths
from team_strength.results import BASELINE, ELO, TEAM_MATCHES


def build(processed, outputs):
    run_audit.main(outputs)
    prepare_data.main(processed)
    run_eda.main(processed, outputs)
    run_baseline.main(processed, outputs)
    run_elo.main(processed, outputs)
    run_priors.main(processed, outputs)


def compare(processed, outputs):
    """Compare existing development tables before installing any new outputs."""
    pd.testing.assert_frame_equal(
        pd.read_parquet(paths.PROCESSED / TEAM_MATCHES),
        pd.read_parquet(processed / TEAM_MATCHES),
    )
    references = [paths.PREDICTIONS / BASELINE, paths.PREDICTIONS / ELO]
    references.extend(paths.TABLES.rglob("*.csv"))
    for reference in references:
        relative = reference.relative_to(paths.OUTPUTS)
        pd.testing.assert_frame_equal(
            pd.read_csv(reference), pd.read_csv(outputs / relative),
            rtol=1e-10, atol=1e-12, obj=str(relative),
        )
    print(f"Matched the development dataset and {len(references)} saved CSVs.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="Verify against existing results")
    if not parser.parse_args().check:
        build(paths.PROCESSED, paths.OUTPUTS)
        return

    with TemporaryDirectory() as directory:
        processed = Path(directory) / "processed"
        outputs = Path(directory) / "outputs"
        build(processed, outputs)
        compare(processed, outputs)
        copytree(processed, paths.PROCESSED, dirs_exist_ok=True)
        copytree(outputs, paths.OUTPUTS, dirs_exist_ok=True)


if __name__ == "__main__":
    main()
