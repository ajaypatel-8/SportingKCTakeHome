# How I'd use this at Sporting KC

Where do we as a club stand in MLS, and what might change that assessment?
At the end of 2026, my team strength model (M4) ranked us 30th overall,
23rd in attack and 30th in defense. I'd open our weekly review with
the difference between our home and away performances, which was fairly surprising.

## Coaching and tactical analysis

We cut non-penalty expected goals (npxG) conceded at home.
On the road, we still allowed nearly two per game.

| npxG conceded per match | First 17 matches | Last 17 matches |
| --- | ---: | ---: |
| Home | 2.21 | 1.49 |
| Away | 1.91 | 1.95 |

![Sporting KC's full-season profile. We conceded 0.50 more npxG per match than the MLS average, split between shot volume (0.26) and chance quality (0.24).](images/team_analysis.png)

Our last eight away opponents averaged 1.44 npxG at home against everyone
else. I'd start by pulling clips of their box entries after we lost possession.

I'd [compare both St. Louis games](../notebooks/17_skc.ipynb). We conceded
0.99 transition xG away in July and none at home in August. Against Minnesota
we played at home first, but again conceded more transition xG on the road
(0.92 vs. 0.07). I'd ask the coaches how
many players they wanted behind the ball. Who covered the first forward
pass when we lost possession? Was there something identifiable in our tactics causing this?

I'd also look at turnovers where we stopped the attack. If we consistently
left the first pass open, I'd work with the coaches on who should cover it
and track how often opponents reached our box after turnovers in the next
few away games.

## Match preparation and lineup selection

I'd start with M4 and update with M5 once both teams announce their XIs.
For our visit to LA Galaxy on March 15, 2026, I used data through March 14.

| Forecast | LA win | Draw | Sporting KC win |
| --- | ---: | ---: | ---: |
| Before lineups (M4) | 57.9% | 19.9% | 22.2% |
| Usual lineups (M5) | 57.9% | 19.9% | 22.2% |
| Recorded starters (M5) | 52.1% | 21.1% | 26.8% |

LA was still the favorite. Holding M5 fixed, the two lineups together
raised our win probability by 4.6 percentage points. We won 2–1, but I'd
put more weight on the modest improvement in log loss across
[all 510 matches](../notebooks/13_validation_2026.ipynb), from 1.0476 to 1.0426.

M5 compares each XI's historical On-Ball Value (OBV) with recent lineups.
The `usual_p_` columns for match `4037621` set that gap to zero.
We can't isolate the impact of swapping one player.

## Recruitment and roster construction

Would I spend our next dollar on a defender? If quality defenders are
scarce, a striker might offer a bigger improvement over the incumbent
for the same money. Which would lead to a bigger impact on our team's strength?

I'd ask scouts which players fit the roles we identified on video. Longer
term, I'd build a separate player model using OBV alongside off-ball
contributions, projected minutes and development. Integrating that into our team strength model would be the dream, to where we can test and evaluate different acquisition and development scenarios. I'd also compare the expected
improvement over our current options with salary and acquisition costs.

## Implementation and maintenance

1. Archive each delivery with a receipt time and checksum. Check fixture IDs,
   scores and coverage. Skip duplicates and keep revisions.
2. Each morning, update ratings using earlier dates' matches available by
   the cutoff. Save input versions, code revision, settings and posterior draws.
3. Update the forecast when both teams announce 11 distinct starters.
   Keep M4 if either lineup or its history is missing.
4. Publish each batch in one transaction. If checks fail, mark the previous
   update as stale and alert the analyst.

I assumed the recorded starters were known before kickoff. I'd capture
announcement, receipt and kickoff times to verify that in production.

## Model monitoring

- **Daily.** Check for late feeds, unusual shifts in inputs or ratings,
  sampling divergences, high R-hat and low effective sample sizes.
- **Monthly.** Review rolling log loss, Brier score and calibration against
  Elo and closing odds on the same fixtures. I'd track draws separately
  given the 117 we expected and 130 we saw in 2026.
- **Staff feedback.** Ask coaches and the front office which decisions
  the reports influenced and what they still had to look up themselves.

As the department grows, I'd consider Airflow for scheduling, MLflow for
tracking experiments and model versions, and Grafana for monitoring.

## Future development

Our club's npxG difference improved from −1.06 to −0.40 per game between halves
of 2026, while our average pre-match rating slipped from −0.58 to −0.67.
I'd test a dynamic model across more seasons to see if it responds sooner.
Downweighting older matches hurt our 2025 forecasts in initial findings.

I'd also separate chance creation from finishing and shot prevention from
goalkeeping. In this vein, breaking out the components that make up offense and defense for further interpretability would be quite valuable. For congested stretches of the schedule, I'd work with the
performance staff to bring availability, recovery and workload into
lineup planning and ideally integrate that into our game forecasts.

## Proposed SQL tables

I'd archive raw files and models in file storage, use UTC timestamps
and provider IDs, and preserve each forecast under its batch's run ID.

| Table | Primary key | Other columns |
| --- | --- | --- |
| `fixture` | match_id, revision | received_at, match_date, kickoff_at, home_id, away_id, stage, status, home_score, away_score |
| `team_match` | match_id, team_id, revision | received_at, npxg, np_shots |
| `player_match` | match_id, team_id, player_id, revision | received_at, position, minutes, obv, missing_obv |
| `starting_xi` | match_id, team_id, revision, player_id | announced_at, received_at |
| `model_run` | run_id | cutoff_at, published_at, model_version, manifest_uri, draws_uri, status |
| `team_rating` | run_id, team_id | goals_for, goals_against, margin_p05, margin_p95 |
| `forecast` | run_id, match_id, kind | issued_at, home_xi_revision, away_xi_revision, p_home, p_draw, p_away |

Here's how I'd retrieve the ratings available at a staff meeting.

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
