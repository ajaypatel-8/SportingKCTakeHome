# Team strength decisions

## December 15, 2026

### Agreed

- **D001 · Objective.** Choose Option 3. Compare MLS teams and forecast future
  matches. Use Sporting KC to show how the estimates inform a club decision.
- **D002 · Definition.** Estimate current attacking and defensive ability against
  league-average opposition at a neutral venue. This gives teams a common
  comparison even when schedules differ.
- **D003 · Rating.** Report predicted goals scored minus predicted goals conceded
  per match in that matchup, alongside both components and credible intervals.
  A rating of +0.4 means an expected margin of 0.4 goals. This is distinct from
  observed shot-based xG difference.
- **D004 · Starting model.** Fit a hierarchical Bayesian Poisson model with
  team attack, team defense and home advantage using MCMC. Partial pooling
  stabilizes estimates when a team has played few matches. Check for excessive
  shrinkage at both ends of the table.
- **D005 · Feature selection.** Introduce one change at a time and compare
  forecasts on the same fixtures. Test evolving strength, historical xG and
  lineup information separately so we can explain what each contributes.
  Use confirmed starters only for forecasts made after lineups are announced.
- **D006 · Walk-forward validation.** Train initially on 2024 and compare models
  in 2025 using an expanding window. Before evaluating 2026, lock the model
  structure, feature definitions, priors, tuned hyperparameters and scoring
  rules. For each forecast in both seasons, update team and player estimates
  and historical features using all eligible matches completed and available
  by forecast time, subject to the daily cutoff in D009.
  Keep each forecast as issued and use 2026 errors only for
  evaluation. We previously inspected descriptive 2026 results, including
  Sporting KC’s xG trends.
- **D007 · Sample.** Use completed regular-season fixtures for training and
  evaluation. Exclude playoffs and cancellations to keep match conditions comparable.
- **D008 · Outcomes.** Use official home and away scores from `sb_matches`.
  Team goal totals exclude opposition own goals in 136 regular-season team records.
- **D009 · Daily updates.** The [audit](../../notebooks/01_data_audit.ipynb)
  found no complete kickoff times in 1,599 played fixtures. Forecast all matches
  on date D with history strictly before D. Update after the entire batch.
  This assumes earlier dates' results are available by the forecast cutoff.
- **D010 · Missing values.** Retain all 1,513 eligible matches. The baseline inputs
  and non-penalty xG are complete. Keep undefined rates missing and use totals
  over prior opportunities when constructing rates. For historical OBV per 90,
  sum recorded contributions and retain all minutes when component values are
  absent and team totals reconcile. Flag missing observations and compare with
  excluding those minutes. Keep players without any observed history at the
  position prior.

- **D011 · Personnel.** Test how much knowing both starting XIs adds to the
  team forecast. Keep the neutral rating anchored to each club’s usual
  personnel. Compare the same fixtures with and without the lineup adjustment.
  Record coverage and retain the team forecast when lineups are incomplete.
  Treat changes under hypothetical selections as scenarios, without attributing
  a causal effect to a player.
- **D012 · Club use.** Show ratings with uncertainty alongside match forecasts.
  Preserve the original forecast when a lineup update arrives. The
  [club workflow](../club_workflow.md) sketches how staff could use both.
- **D013 · Benchmarks and scoring.** Start with [league outcome frequencies](../../notebooks/03_baseline_validation.ipynb)
  from all earlier regular-season dates, then compare Elo and team models
  on the same 510 fixtures in 2025. Rank by mean three-outcome log loss
  (natural log). Also report mean Brier score (sum over outcomes per match)
  and compare forecast probabilities with observed frequencies by outcome.
  Weight each fixture equally. Reserve 2026 for the comparisons fixed in D006.
- **D014 · Elo-Davidson (M1).** Start each club at 1500, including expansion
  teams. Use a 400-point scale and update from results alone, ignoring margin.
  Set home advantage and draw weight so equally rated teams reproduce 2024
  non-neutral outcome rates. This approximation ignores schedule imbalance.
  Remove home advantage on neutral grounds.
- **D015 · Elo selection.** Use **K = 20 and 75% offseason retention**.
  This pair had the lowest 2025 log loss across [16 settings](../../notebooks/04_elo.ipynb).
  At K = 20 it also led over clubs' first five and ten matches. The full-season
  gap to 50% retention was only 0.00024. One offseason gives limited evidence
  about the exact retention rate.

### 2025 league baseline (M0)

Across 510 matches on 97 dates, M0 scored **1.0735 log loss** and **0.6496 Brier**.
For each outcome, the average forecast was within 0.87 percentage points of
its observed rate. This checks aggregate calibration. Calibration across
probability levels asks whether, for example, home teams win about 60% of
matches when assigned a 60% chance. M0's home forecasts ranged only from
43.9% to 45.4%, so we need a model with a wider range to assess that question.

### 2025 Elo benchmark (M1)

- **Validation.** On the same 510 matches, Elo reduced log loss by 2.24%
  to 1.04947 and Brier score to 0.63121. All 16 settings beat M0 on log loss.
  We used these fixtures for selection, so the gain may be optimistic.
- **Draws.** Elo assigned draw probabilities of 19.8% to 24.7%. Test whether
  modeling each side's scoring rate improves draw forecasts in low- and
  high-scoring matchups.
- **Sporting KC.** From the first to the last 17 matches, goal difference
  fell from −0.29 to −1.12 per match and closing Elo fell from 1423 to 1376.
  Non-penalty xG difference held near −0.65 as both chances created and
  conceded rose. Check how attack and defense changed after adjusting for
  opponents and venue.

### Proposed rating checks

- **Rating checks.** Group future results by pre-match strength differences
  within venue groups. Check whether larger advantages translate into larger
  observed margins. Compare clubs using paired posterior draws.

### Evidence for the starting model

The [2024–25 EDA](../../notebooks/02_exploratory_analysis.ipynb) covers 1,003 fixtures.

- **Scoring.** Variance-to-mean ratios range from 0.94 to 1.13 by season and
  venue. Keep the Poisson baseline in D004. Independent league-average rates
  predict about 46 goalless draws and 109 draws at 1–1. We observed 63 and 98.
  Check both scorelines in posterior predictive simulations after accounting
  for team strength, along with overall draw frequency and high scores.
- **Venue.** Home margins averaged +0.32 and +0.28 goals per match in 2024
  and 2025. Non-penalty xG margins were +0.33 and +0.25. The correlation
  between seasons in clubs' home minus away goal differential per match
  was −0.03 across 29 returning clubs. Start with one league home effect.
- **Sporting KC.** Non-penalty xG created held near 1.05 per match as
  fewer shots offset higher chance quality. Non-penalty xG allowed rose
  from 1.45 to 1.70. Check whether this defensive decline persists after
  adjusting for opponents and venue.

### Persistence and feature selection

Sections 4–6 compare 59 club-seasons. These correlations inform the experiments
in D005. Use walk-forward forecast scores to select models.

- **Goals and chances.** First-half goal difference correlated 0.51 with
  second-half goal difference, versus 0.42 for non-penalty xG difference.
  The ordering reversed between seasons. The paired 95% club bootstrap range
  for the difference in correlations (npxG minus goals) was −0.33 to +0.14.
  Test whether npxG adds information alongside goals. Defer a separate scoring
  gap feature given weak repeatability (r = 0.06) and the inclusion of penalties
  and own goals in official scores.
- **Recency.** Goal difference over the last 5, 10 and 17 matches correlated
  0.31, 0.37 and 0.43 with goal difference in matches 18–22. Retain longer
  history in the baseline. One cutoff per club-season cannot identify a decay rate.
- **Offseason.** Among 29 returning clubs, goal difference correlated 0.16
  across the offseason and 0.49 across the halves of 2025. Consider partial
  regression toward league average at season boundaries. Only one offseason
  is available for development.

### Audit evidence

- All eight candidate keys are complete and unique. The 1,513 regular-season
  matches cover 34 games per team each season. Scores reconcile after own goals,
  and non-penalty xG agrees across opponents. All 3,026 sides have 11 starters.
- The sole missing non-penalty xG per shot followed zero non-penalty shots
  and zero non-penalty xG (Sporting KC, May 4, 2025).
- In 2024–25, set-piece shot distance was missing 27 times with shots
  and present six times without shots. Direct free-kick goal ratio was
  populated 465 times with zero recorded direct free kicks. Confirm the
  provider definitions before considering either field as a predictor.
- Across all stages, 220 of 49,123 player-match rows lack OBV. In the
  [2024–25 regular-season check](../../notebooks/01b_missing_values.ipynb),
  138 of 141 missing rows were substitutes. Missing rows accounted for 0.032%
  of minutes. All five main OBV components were blank on these rows and
  recorded contributions reconciled within 0.001 for all 131 affected sides.
- Of 5,222 physical rows, 18 lack a unique mapping and 14 more lack a matching
  StatsBomb appearance that season. Keep these issues separate from team eligibility.
