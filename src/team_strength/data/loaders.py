"""Read the supplied tables without filtering or joining records."""

import pandas as pd

from team_strength import paths

# Candidate keys to check, including team for players who switch clubs.
KEYS = {
    "sb_matches": ["match_id"],
    "sb_team_match": ["match_id", "team_id"],
    "sb_lineups": ["match_id", "team_id", "player_id"],
    "sb_player_match": ["match_id", "team_id", "player_id"],
    "sb_team_season": ["competition_id", "season_id", "team_id"],
    "sb_player_season": ["competition_id", "season_id", "team_id", "player_id"],
    "sk_players": ["sk_competition_id", "sk_season_id", "sk_player_id"],
    "sk_player_physical_season": ["id"],
}


def load_tables(*names: str) -> dict[str, pd.DataFrame]:
    """Read selected tables, or all eight when called without arguments."""
    tables = {}
    for name in names or KEYS:
        if name not in KEYS:
            raise KeyError(f"Unknown table {name}")
        folder = paths.STATSBOMB if name.startswith("sb_") else paths.SKILLCORNER
        path = folder / f"{name}.csv"
        if not path.is_file():
            raise FileNotFoundError(f"Missing source file {path}. See README for data layout.")
        columns = pd.read_csv(path, nrows=0).columns
        ids = {c: "string" for c in columns if c == "id" or c.endswith("_id")}
        tables[name] = pd.read_csv(path, dtype=ids, low_memory=False)
    return tables
