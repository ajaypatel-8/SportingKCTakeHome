"""Check raw data coverage and investigate missing development features."""

from team_strength import paths
from team_strength.analysis.missing_values import missing_tables
from team_strength.data.audit import audit_tables
from team_strength.data.loaders import load_tables
from team_strength.results import write_tables


def main(outputs=paths.OUTPUTS):
    raw = load_tables()
    tables = audit_tables(raw) | missing_tables(raw)
    write_tables(outputs / "tables", tables)
    print(f"Audited {len(raw)} sources. Review integrity_checks.csv for exceptions.")


if __name__ == "__main__":
    main()
