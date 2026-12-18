# How I'd use this at Sporting KC

At the end of 2026, my team strength model (M4) ranked us 30th overall,
23rd in attack and 30th in defense. I'd start our weekly review by looking into
why our defense improved at home while we still allowed nearly two
non-penalty expected goals (npxG) per match on the road.

## Coaching and tactical analysis

| npxG conceded per match | First 17 matches | Last 17 matches |
| --- | ---: | ---: |
| Home | 2.21 | 1.49 |
| Away | 1.91 | 1.95 |

![Sporting KC's full-season profile. We conceded 0.50 more npxG per match than the MLS average, split between shot volume (0.26) and chance quality (0.24).](images/team_analysis.png)

Our last eight away opponents averaged 1.44 npxG at home against other
teams and 1.95 against us. I'd start with transitions. In our final 17
matches, we allowed 0.54 transition xG per game away and 0.22 at home.
Both groups of opponents averaged 0.34 at those venues against other clubs.

I'd pull [home and away matches](../notebooks/05_club_analysis/17_skc.ipynb) against two
opponents we faced twice in that stretch.

- **FC Dallas** created 1.02 transition xG in Dallas and none in Kansas City.
- **Houston Dynamo** created 0.62 in Kansas City and none in Houston.
  What did we do in Houston and Kansas City that we could repeat? What changed?

Eight away games give us a place to start. I'd compare clips of turnovers
in similar areas and game situations, including counters we stopped.
How many players were behind the ball? Who pressured the ball carrier
and who covered the first forward pass?

Over the next few games, I'd propose tagging turnovers on video (or if we have the data already) and tracking how often opponents enter our box within 10 seconds of winning the ball. I'd compare home and away games, accounting for where we lost the ball and whether we were ahead, tied or behind.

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
put more weight on how the forecasts held up across
[all 510 matches](../notebooks/04_validation_and_ratings/13_validation_2026.ipynb).
Adding the starters brought log loss down from 1.0476 to 1.0426.
That's promising, but I'd want to see how well that small edge holds up
over another season.

M5 compares each XI's historical On-Ball Value (OBV) with recent lineups. For the usual lineup forecast, I set that gap to zero for both clubs. We could also simulate individual lineup changes to estimate how a player's inclusion might affect our forecast. This would serve as a proxy for their impact, with the caveat that we don't explicitly account for tactical fit, player interactions or off-ball contributions.

## Recruitment and roster construction

Would I spend our next dollar on a defender? I'd ask scouts and analysts to identify
players who fit the roles we saw on video. If defenders who fit those
roles are scarce, the same budget might buy a bigger upgrade at striker.

To compare those options, I'd build a player model that accounts for OBV,
off-ball contributions, projected minutes and development. I'd estimate
whose minutes each signing would take, then compare the projected change
in team strength with salary and acquisition costs.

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
Giving older matches less weight hurt our forecasts in 2025.

I'd also separate chance creation from finishing and shot prevention from
goalkeeping. That would help the staff decide which phases of play to
review. During busy stretches of the schedule, I'd work with performance
staff to test whether availability, recovery and workload improve our
forecasts before lineups are announced.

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
