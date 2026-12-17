# How I'd use this at Sporting KC

**I'd start with away games.** Over the last 17 matches of 2026, Sporting
KC allowed 1.95 non-penalty expected goals per away game. Those opponents
averaged 1.44 at home against everyone else. I'd review how teams entered
the box and which chances came after a turnover.

For a [transition defense review](../notebooks/17_skc.ipynb), I'd compare
the two St. Louis matches. Sporting KC conceded 0.99 transition xG away
and none at home. What cover did they have behind the ball when they lost
possession? I'd check the same patterns against Minnesota, where transition
xG conceded went up. Venue and personnel changed across these meetings.

## What changes when the lineups come out?

Here's how I'd have briefed the staff for the March 15, 2026 game at LA
Galaxy. I used matches through March 14 to rate the teams and players.

| Forecast | LA win | Draw | Sporting KC win |
| --- | ---: | ---: | ---: |
| Before lineups (M4) | 57.9% | 19.9% | 22.2% |
| Usual lineups (M5) | 57.9% | 19.9% | 22.2% |
| Recorded starters (M5) | 52.1% | 21.1% | 26.8% |

LA was still the favorite. The two starting XIs together moved Sporting
KC's win probability up 4.6 percentage points. I compare the two M5 rows
to keep the fitted model fixed. That change can't tell me what a single
player was worth or what would have happened with a different selection.

Sporting KC won 2–1. I'd judge the update across [all 510 matches](../notebooks/13_validation_2026.ipynb)
before using it in a matchday meeting. To reproduce this example, look up
match `4037621` in the 2026 M4 and M5 prediction files. The M5 columns
starting with `usual_p_` set the lineup difference to zero.

## How I'd update it

1. Archive provider files with receipt times and checksums. Skip duplicates,
   keep corrections and check fixture IDs, scores and coverage.
2. Each morning, update ratings using earlier dates' matches available by the
   cutoff. Save the input versions, code revision, settings and posterior draws.
3. Once both sides announce 11 distinct starters, compare each lineup with
   its recent starters using the same historical player ratings. Keep the
   original forecast if either lineup is incomplete.
4. Publish the batch in one transaction. If checks fail, flag the last update
   as stale and alert the analyst. Track lineup coverage and compare log
   loss and calibration on the same fixtures.

The supplied data lacks reliable kickoff and lineup release times. A historical
test assumes the recorded starters were known before kickoff. For live use,
I'd capture both timestamps.

## Proposed SQL tables

Keep the raw files and fitted models in file storage. Use UTC timestamps,
provider IDs and a new run ID for each batch. Preserve every issued forecast.

| Table | Primary key | Other columns |
| --- | --- | --- |
| `fixture` | match_id, revision | received_at, match_date, kickoff_at, home_id, away_id, stage, status, home_score, away_score |
| `team_match` | match_id, team_id, revision | received_at, npxg, np_shots |
| `player_match` | match_id, team_id, player_id, revision | received_at, position, minutes, obv, missing_obv |
| `starting_xi` | match_id, team_id, revision, player_id | announced_at, received_at |
| `model_run` | run_id | cutoff_at, published_at, model_version, manifest_uri, draws_uri, status |
| `team_rating` | run_id, team_id | goals_for, goals_against, margin_p05, margin_p95 |
| `forecast` | run_id, match_id, kind | issued_at, home_xi_revision, away_xi_revision, p_home, p_draw, p_away |

To recreate what staff could see at a meeting, filter by model version
and publication time.

```sql
SELECT r.team_id, r.goals_for, r.goals_against,
       r.goals_for - r.goals_against AS margin, r.margin_p05, r.margin_p95
FROM team_rating AS r
WHERE r.run_id = (
    SELECT m.run_id FROM model_run AS m
    WHERE m.status = 'published' AND m.model_version = :version
      AND m.published_at <= :meeting_time
      AND EXISTS (SELECT 1 FROM team_rating AS t WHERE t.run_id = m.run_id)
    ORDER BY m.cutoff_at DESC, m.published_at DESC, m.run_id DESC
    LIMIT 1
)
ORDER BY margin DESC;
```
