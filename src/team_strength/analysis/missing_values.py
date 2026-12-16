"""Check rate denominators and reconcile player contributions with team totals."""

import pandas as pd

from team_strength.data.validation import PLAYER, SIDE, starter


def missing_tables(tables):
    def development(name):
        df = tables[f"sb_{name}"]
        regular = df.competition_stage.eq("Regular Season")
        return df.loc[regular & df.season_name.isin([2024, 2025])].copy()

    teams = development("team_match")
    players = development("player_match")
    lineups = development("lineups")
    rates = {"np_xg_per_shot": "np_shots", "sp_shot_distance": "sp_shots",
             "xg_per_corner": "corners", "xg_per_direct_free_kick": "direct_free_kicks",
             "direct_free_kick_goal_ratio": "direct_free_kicks"}
    rows = []
    for metric, denominator in rates.items():
        missing = teams["team_match_" + metric].isna()
        count = teams["team_match_" + denominator]
        rows.append({"metric": metric, "missing_at_zero": (missing & count.eq(0)).sum(),
                     "missing_at_positive": (missing & count.gt(0)).sum(),
                     "recorded_at_zero": (~missing & count.eq(0)).sum()})
    rate_summary = pd.DataFrame(rows)

    lineups["starter"] = lineups.positions.map(starter)
    p = players.merge(lineups[PLAYER + ["starter"]], on=PLAYER, how="left", validate="1:1")
    actions = ["pass", "shot", "dribble_carry", "defensive_action", "gk"]
    components = ["player_match_obv_" + action for action in actions]
    p["missing"] = p.player_match_obv.isna()
    p["no_touches"] = p.player_match_touches.eq(0)
    p["short"] = p.player_match_minutes.le(5)
    p["missing_minutes"] = p.player_match_minutes.where(p.missing, 0)
    p["has_component"] = p[components].notna().any(axis=1)
    summary = p.groupby(["starter", "short", "no_touches"], dropna=False).agg(
        appearances=("missing", "size"), missing=("missing", "sum"),
        minutes=("player_match_minutes", "sum"), missing_minutes=("missing_minutes", "sum"))
    totals = p.groupby(SIDE).agg(recorded=("player_match_obv", "sum"), blanks=("missing", "sum"))
    reconciliation = teams[SIDE + ["team_match_obv"]].merge(
        totals.reset_index(), on=SIDE, how="outer", validate="1:1")
    reconciliation["gap"] = (reconciliation.team_match_obv - reconciliation.recorded).abs()
    reconciliation["agrees"] = reconciliation.gap.le(0.001)
    # Preserve numeric report ordering while keeping identifiers as strings.
    reconciliation = reconciliation.sort_values(SIDE, key=pd.to_numeric)
    return {
        "missing_rates": rate_summary,
        "missing_obv": summary.reset_index(),
        "obv_reconciliation": reconciliation,
        "audit/missing_shot_quality": teams.loc[
            teams.team_match_np_xg_per_shot.isna(),
            ["match_date", "team_name", "team_match_np_shots", "team_match_np_xg"],
        ],
        "audit/obv_coverage": pd.DataFrame([{
            "missing_with_component": (p.missing & p.has_component).sum(),
            "affected_minutes_pct": 100 * p.missing_minutes.sum() / p.player_match_minutes.sum(),
        }]),
    }
