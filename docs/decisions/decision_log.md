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

### Proposed for review before modeling

- **Benchmarks.** Compare against league home/draw/away frequencies and Elo.
  Use three-outcome log loss as the primary measure and check calibration.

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
