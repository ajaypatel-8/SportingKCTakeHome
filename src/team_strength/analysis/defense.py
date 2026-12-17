"""Descriptive regular-season defense comparisons with no opponent adjustment."""

import numpy as np
import pandas as pd

from team_strength.data.validation import SIDE

SKC = "637"
TEAM_STATS = {
    "np_shots_conceded": "shots", "op_xg_conceded": "open_play",
    "sp_xg_conceded": "set_piece", "transition_xg_conceded": "transition",
    "corner_xg_conceded": "corners", "penalty_goals_conceded": "penalties",
    "own_goals": "own_goals",
}
KEEPER_STATS = {"player_match_npot_psxg_faced": "psxg", "player_match_gsaa": "gsaa"}
RATES = ["np_shots", "npxg_for", "shots", "npxg_against", "open_play", "set_piece",
         "transition", "corners", "goals_against", "psxg", "gsaa", "penalties",
         "own_goals", "np_goals"]


def defensive_matches(sides, teams, players):
    """One row per defending club. Combine keeper changes within the same match."""
    fields = {f"team_match_{key}": value for key, value in TEAM_STATS.items()}
    rows = sides.merge(teams[SIDE + list(fields)].rename(columns=fields),
                       on=SIDE, how="left", validate="1:1")
    keepers = players.groupby(SIDE)[list(KEEPER_STATS)].sum(min_count=1)
    rows = rows.join(keepers.rename(columns=KEEPER_STATS), on=SIDE, validate="1:1")
    rows["np_goals"] = rows.goals_against - rows.penalties - rows.own_goals
    if not np.isfinite(rows[RATES].to_numpy(dtype=float)).all():
        raise ValueError("Missing defensive match data.")
    if not np.allclose(rows.psxg - rows.gsaa, rows.np_goals, atol=0.001, rtol=0):
        raise ValueError("Check keeper totals, penalties and own goals against official scores.")
    rows = rows.sort_values(["season", "match_date", "match_id"])
    rows["game"] = rows.groupby(["season", "team_id"]).cumcount() + 1
    rows["period"] = np.where(rows.game <= 17, "First 17", "Last 17")
    return rows


def summarize(rows):
    """Use pooled shots for chance quality, including zero-shot games in rates."""
    keys = ["season", "period", "team_id", "team_name"]
    grouped = rows.groupby(keys)
    table = grouped[RATES].mean()
    table["matches"] = grouped.size()
    table["quality_for"] = table.npxg_for / table.np_shots.replace(0, np.nan)
    table["quality"] = table.npxg_against / table.shots.replace(0, np.nan)
    table["post_shot_change"] = table.psxg - table.npxg_against
    table["above_psxg"] = table.np_goals - table.psxg
    return table.reset_index()


def split_gap(club, league):
    """Split the npxG gap symmetrically, sharing the interaction equally."""
    volume = (club.shots - league.shots) * (club.quality + league.quality) / 2
    quality = (club.quality - league.quality) * (club.shots + league.shots) / 2
    return pd.DataFrame({"volume": volume, "quality": quality,
                         "gap": club.npxg_against - league.npxg_against}).reset_index()


def defense_tables(sides, teams, players):
    rows = defensive_matches(sides, teams, players)
    if not rows.groupby(["season", "team_id"]).size().eq(34).all():
        raise ValueError("Expected 34 games per club-season.")
    periods = pd.concat([rows.assign(period="Full season"), rows], ignore_index=True)
    clubs = summarize(periods)
    league = summarize(periods.assign(team_id="MLS", team_name="MLS"))
    keys = ["season", "period"]
    metrics = ["shots", "quality", "npxg_against", "open_play", "set_piece", "transition",
               "corners", "psxg", "above_psxg", "goals_against"]
    ranks = clubs.groupby(keys)[metrics].rank(method="min").add_suffix("_rank")
    clubs = clubs.join(ranks)
    kc = clubs.loc[clubs.team_id.eq(SKC)]
    gap = split_gap(kc.set_index(keys), league.set_index(keys))
    if not np.allclose(gap.volume + gap.quality, gap.gap):
        raise ValueError("Shot volume and quality must reconcile to the npxG difference.")
    comparison = pd.concat([kc, league], ignore_index=True).sort_values(keys + ["team_id"])
    columns = ["season", "game", "match_id", "match_date", "opponent_team_id", "side", *RATES]
    fixtures = rows.loc[rows.team_id.eq(SKC), columns].copy()
    names = sides.set_index(SIDE).team_name
    opponents = pd.MultiIndex.from_frame(fixtures[["match_id", "opponent_team_id"]])
    fixtures["opponent"] = names.reindex(opponents).to_numpy()
    return {"clubs": clubs, "comparison": comparison, "gap": gap, "sporting_kc": fixtures}
