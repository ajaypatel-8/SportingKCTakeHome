"""Build MLS club profiles and Sporting KC defensive comparisons for notebook 16."""

from team_strength import paths
from team_strength.analysis.defense import defense_tables
from team_strength.data.loaders import load_tables
from team_strength.data.preparation import build_team_matches
from team_strength.results import write_tables


def main():
    raw = load_tables("sb_matches", "sb_team_match", "sb_player_match")
    sides = build_team_matches(raw["sb_matches"], raw["sb_team_match"], seasons=(2024, 2025, 2026))
    tables = defense_tables(sides, raw["sb_team_match"], raw["sb_player_match"])
    write_tables(paths.OUTPUTS / "defense", tables)
    cols = ["season", "period", "team_name", "shots", "quality", "npxg_against",
            "open_play", "set_piece", "transition", "psxg", "above_psxg", "goals_against"]
    comparison = tables["comparison"]
    print(comparison.loc[comparison.season.eq(2026), cols].round(3).to_string(index=False))
    print(tables["gap"].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
