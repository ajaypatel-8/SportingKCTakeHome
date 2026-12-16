"""Summarize fixture, lineup and player linkage checks across all supplied seasons."""

import pandas as pd

from team_strength.data.validation import (
    PLAYER,
    SIDE,
    absent,
    fixture_sides,
    profile,
    season_checks,
    starter,
    team_checks,
)


def _lineups(lineups, players, sides, regular):
    starts = lineups.positions.map(starter).astype("boolean")
    xi = lineups.loc[starts.fillna(False), PLAYER]
    counts = xi.groupby(SIDE).player_id.nunique().rename("starters")
    coverage = regular.merge(counts, on=SIDE, how="left")
    coverage["starters"] = coverage.starters.fillna(0).astype(int)
    player_results = {
        "Unreadable positions across all stages": starts.isna().sum(),
        "Unexpected lineup team rows": absent(lineups, sides, SIDE).sum(),
        "Unexpected player match team rows": absent(players, sides, SIDE).sum(),
        "Fixture sides without player match records": absent(sides, players, SIDE).sum(),
        "Regular season sides without 11 unique starters": coverage.starters.ne(11).sum(),
        "Player match records absent from lineup": absent(players, lineups, PLAYER).sum(),
        "Starters missing player match records": absent(xi, players, PLAYER).sum(),
        "Player match records without OBV": players.player_match_obv.isna().sum(),
    }
    return player_results, coverage


def _links(tables, players):
    physical = tables["sk_player_physical_season"]
    mapping = tables["sk_players"]
    key = ["sk_competition_id", "sk_season_id", "sk_player_id"]
    links = mapping.dropna(subset=key + ["sb_player_id"])[key + ["sb_player_id"]].drop_duplicates()
    ambiguous = links.duplicated(key, keep=False)
    unique_links = links.loc[~ambiguous]
    linked = physical.merge(unique_links, on=key, how="left", validate="m:1")
    linked["year"] = linked.sk_season_name.str.extract(r"^(\d{4})/", expand=False)
    sb = players[["player_id", "season_name"]].drop_duplicates()
    sb = sb.rename(columns={"player_id": "sb_player_id"})
    sb["year"] = sb.season_name.astype("string")
    linked["found"] = linked.sb_player_id.notna() & ~absent(linked, sb, ["sb_player_id", "year"])
    link_results = {
        "Ambiguous SkillCorner player-season keys": len(links.loc[ambiguous, key].drop_duplicates()),
        "Physical rows without unique mapping": linked.sb_player_id.isna().sum(),
        "Mapped rows without same-season appearances": (
            linked.sb_player_id.notna() & ~linked.found
        ).sum(),
        "Repeated physical player-team-position rows": physical.duplicated(
            key + ["sk_team_id", "position_group"], keep=False
        ).sum(),
    }
    summary = linked.groupby("sk_season_name").agg(
        physical_rows=("id", "size"), mapped=("sb_player_id", "count"), matched=("found", "sum")
    )
    return link_results, summary.reset_index()


def audit_tables(tables):
    """Keep the original integrity counts and the details needed to investigate them."""
    matches = tables["sb_matches"]
    teams = tables["sb_team_match"]
    players = tables["sb_player_match"]
    lineups = tables["sb_lineups"]
    inventory, missingness = profile(tables)
    checks = {
        f"{row.table} · {field}": getattr(row, field)
        for row in inventory.itertuples()
        for field in ("missing_key_rows", "duplicate_key_rows")
    }

    status = ["season_name", "competition_stage", "play_status", "match_status"]
    fixtures = matches.groupby(status, dropna=False).size().reset_index(name="fixtures")
    available = matches.match_status.eq("available") & matches.play_status.eq("Normal")
    completed = matches.loc[available].copy()
    scores = completed[["home_score", "away_score"]]
    checks["Available fixtures missing scores"] = scores.isna().any(axis=1).sum()
    checks["Identical home and away IDs"] = completed.home_team_id.eq(completed.away_team_id).sum()
    sides = fixture_sides(completed)
    regular = sides.loc[sides.competition_stage.eq("Regular Season")]
    schedule = regular.groupby(["season_name", "team_id"]).size()
    schedule = schedule.groupby(level=0).agg(["size", "min", "max"]).rename(
        columns={"size": "teams", "min": "fewest_games", "max": "most_games"}
    )
    clubs = regular.groupby("season_name").team_id.unique()
    for previous, current in zip(clubs.index, clubs.index[1:]):
        new = sorted(set(clubs[current]) - set(clubs[previous]))
        schedule.loc[current, "new_team_ids"] = ", ".join(map(str, new))
    aliases = teams.groupby("team_id").team_name.unique()
    aliases = aliases.loc[aliases.map(len) > 1].map(list)

    dates = pd.to_datetime(completed.match_date, format="%m/%d/%y", errors="coerce")
    kickoff = completed.kick_off.astype("string").str.strip()
    clock = kickoff.str.fullmatch(r"(?:[01]?\d|2[0-3]):[0-5]\d:[0-5]\d(?:\.\d+)?", na=False)
    checks["Unparseable match dates"] = dates.isna().sum()
    checks["Kickoffs without full clock time"] = (~clock).sum()
    calendar = completed.assign(date=dates)
    dates_by_season = calendar.groupby("season_name").date.agg(["min", "max", "nunique"])
    weeks = calendar.loc[calendar.competition_stage.eq("Regular Season")]
    distinct = weeks.groupby(["season_name", "match_week"]).date.nunique()
    dates_by_season["max_dates_per_week"] = distinct.groupby(level=0).max()

    team = team_checks(sides, teams) | season_checks(sides, players, tables)
    player, coverage = _lineups(lineups, players, sides, regular)
    links, mapping = _links(tables, players)
    sections = {"fixtures": checks, "team": team, "player": player, "links": links}
    detail = pd.concat({name: pd.Series(rows) for name, rows in sections.items()})
    detail = detail.rename_axis(["section", "check"]).reset_index(name="count")
    return {
        "data_inventory": inventory,
        "missingness_summary": missingness,
        "integrity_checks": detail[["check", "count"]],
        "audit/checks": detail,
        "audit/fixtures": fixtures,
        "audit/excluded": matches.loc[~available, ["match_id", "match_date", *status[2:]]],
        "audit/schedule": schedule.reset_index(),
        "audit/aliases": aliases.reset_index(),
        "audit/kickoff": kickoff.value_counts(dropna=False).head(8).reset_index(name="records"),
        "audit/calendar": dates_by_season.reset_index(),
        "audit/starters": pd.crosstab(coverage.season_name, coverage.starters).reset_index(),
        "audit/lineup_gaps": coverage.loc[coverage.starters.ne(11), SIDE + ["starters"]],
        "audit/mapping": mapping,
    }
