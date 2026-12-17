"""Investigate the change in Sporting KC's defensive numbers during 2026."""

import pandas as pd

from team_strength import paths
from team_strength.analysis.skc import skc_tables
from team_strength.data.loaders import load_tables
from team_strength.data.preparation import build_team_matches
from team_strength.results import write_tables


def main():
    defense = pd.read_csv(paths.OUTPUTS / "defense" / "sporting_kc.csv", dtype={"match_id": str})
    raw = load_tables("sb_matches", "sb_team_match", "sb_lineups")
    sides = build_team_matches(raw["sb_matches"], raw["sb_team_match"], seasons=(2026,))
    tables = skc_tables(sides, raw["sb_team_match"], raw["sb_lineups"], defense)
    write_tables(paths.OUTPUTS / "skc_2026", tables)
    print(tables["halves"].set_index("period").T.round(3).to_string())
    cols = ["formation", "period", "matches", "npxg_for", "npxg_against", "transition"]
    print(tables["formations"][cols].round(3).to_string(index=False))


if __name__ == "__main__":
    main()
