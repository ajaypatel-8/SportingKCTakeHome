"""Create the 2024–25 regular-season development dataset."""

from team_strength import paths
from team_strength.data.loaders import load_tables
from team_strength.data.preparation import build_team_matches
from team_strength.results import TEAM_MATCHES


def main(processed=paths.PROCESSED):
    raw = load_tables("sb_matches", "sb_team_match")
    sides = build_team_matches(raw["sb_matches"], raw["sb_team_match"], seasons=(2024, 2025))
    home = sides.loc[sides.side.eq("home")]
    if home.groupby("season").size().to_dict() != {2024: 493, 2025: 510}:
        raise ValueError("Unexpected development season coverage.")
    if not home.match_id.is_unique or not sides.groupby(["season", "team_id"]).size().eq(34).all():
        raise ValueError("Expected 34 regular-season matches per club.")
    processed.mkdir(parents=True, exist_ok=True)
    sides.to_parquet(processed / TEAM_MATCHES, index=False)
    print(f"Prepared {len(home):,} matches and {len(sides):,} team rows.")


if __name__ == "__main__":
    main()
