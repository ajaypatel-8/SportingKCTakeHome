# From team ratings to match preparation

Proposed internal workflow for Sporting KC. The take-home uses local files.
The database, scheduled updates and site below are a design for club use.

![Example club screen with a neutral rating, observed 2025 performance and two forecasts](club_view.svg)

The 2025 comparison comes from [notebook 02](../notebooks/02_exploratory_analysis.ipynb),
table `season_halves`, team 637. The rating and fixture panels use fictional values
to illustrate the display. Replace these with dated model estimates before use.

## Three decisions

- **Weekly review.** Compare clubs against the same neutral opponent. Show goals
  scored and allowed, net margin and its 90% credible interval. Calculate the
  margin within each posterior draw so the interval preserves dependence.
- **Video review.** In 2025, Sporting KC created 0.38 more non-penalty xG per
  game in the second half of the season and allowed 0.38 more. Review how the
  team protected space when attacking. The aggregates cannot identify the cause.
- **Match preparation.** Save the forecast with typical personnel. Once both XIs
  are announced, show the revision for the same opponent and venue. A scenario
  entered by a coach stays separate from forecasts used for evaluation.

## Daily update and matchday revision

1. **Ingest.** A scheduled Python job archives each provider delivery with its
   receipt time and checksum. Skip identical deliveries. Keep corrected versions
   so an earlier forecast can be reconstructed. Check IDs, fixture sides,
   score reconciliation and missing values using the existing audit rules.
2. **Rate.** For date D, select the latest valid records available at the cutoff
   for games dated before D. Update all clubs together. Store the input manifest,
   code revision, model settings and posterior draws with the run.
3. **Forecast.** At lineup release, check for 11 distinct starters per side.
   Use only the identities known at release and prior player histories. As a
   first experiment, shrink OBV per 90 toward position averages, then compare
   each XI with that club’s recent starters using the same player ratings.
   Estimate the adjustment from historical matches. Missing XIs leave the
   original forecast in place. Flag players without history.
4. **Publish and monitor.** Publish a complete batch in one transaction after
   data and model checks pass. On failure, flag the last successful ratings as
   stale and alert the analyst. Track log loss, calibration and lineup coverage
   by forecast type. Compare both forecasts on the same matches before rollout.

The supplied files lack reliable kickoff and announcement timestamps. Historical
lineup evaluation assumes the recorded starters were known before kickoff.
Live use requires timestamped announcements and a verified fixture clock.

## Small SQL design

Keep the raw deliveries and fitted models in file storage. Use a relational
database for joins and for serving the site. The keys below preserve successive
versions. Each run references a manifest of the exact input versions it used.

| Table | Primary key | Other columns |
| --- | --- | --- |
| `fixture` | match_id, revision | received_at, match_date, kickoff_at, home_id, away_id, stage, status, home_score, away_score |
| `team_match` | match_id, team_id, revision | received_at, npxg, np_shots |
| `player_match` | match_id, team_id, player_id, revision | received_at, position, minutes, obv, missing_obv |
| `starting_xi` | match_id, team_id, revision, player_id | announced_at, received_at |
| `model_run` | run_id | cutoff_at, published_at, model_version, manifest_uri, draws_uri, status |
| `team_rating` | run_id, team_id | goals_for, goals_against, margin_p05, margin_p95 |
| `forecast` | run_id, match_id, kind | issued_at, home_xi_revision, away_xi_revision, p_home, p_draw, p_away |

Use UTC timestamps and provider IDs. Each new forecast batch gets a run ID.
Link ratings and forecasts to the run. Require probabilities in [0, 1] summing
to one within rounding tolerance. Never overwrite forecasts after a correction.

For example, the site could retrieve the latest published comparison as of a
staff meeting using two bound parameters, the model version and meeting time.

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
