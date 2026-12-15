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
  by forecast time. Use actual fixture times so overlapping matches cannot
  leak results. Keep each forecast as issued and use 2026 errors only for
  evaluation. We previously inspected descriptive 2026 results, including
  Sporting KC’s xG trends.

### Proposed for review before modeling

- **Sample.** Start with regular-season matches to keep the outcome definition
  consistent. Use official match scores because team goal totals exclude
  opposition own goals in 136 team records.
- **Benchmarks.** Compare against league home/draw/away frequencies and Elo.
  Use three-outcome log loss as the primary measure and check calibration.
