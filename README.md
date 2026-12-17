# MLS team strength

**How good is Sporting KC right now?** In 2025, their goal difference went from
−0.29 per match over the first 17 games to −1.12 over the last 17. Their
non-penalty expected goal difference barely moved. How much did the team
actually change?

I rate each club by its expected goal difference against an average MLS
team at a neutral site. My Bayesian Poisson model (M4) estimates attack
and defense separately using goals and historical non-penalty xG.

I chose M4 on 2025 and tested it on 510 regular-season matches in 2026.
Its log loss was 1.04763, close to Elo's 1.04946. Adding the confirmed
starting lineups (M5) lowered log loss to 1.04257. I use M4 for team
ratings and M5 to update the forecast once both teams announce their XIs.

M4 and the [rankings I estimated from closing odds](notebooks/15_benchmarks.ipynb)
both put Sporting KC 30th. Across MLS, the rankings were closely aligned
(Spearman ρ = 0.92). The market did better on individual matches, with
a log loss of 1.01796.

[Decisions](docs/decisions.md) · [Research notes](docs/research.md) · [How I'd use this at Sporting KC](docs/club_workflow.md)

## Run the analysis

Put the six `sb_*.csv` files in `data/raw/statsbomb/` and the two `sk_*.csv`
files in `data/raw/skillcorner/`. From the repo root, run

```bash
uv sync --locked
uv run python scripts/run_pipeline.py
```

That builds the dataset in `data/processed/` and writes tables and predictions
to `outputs/`. Open any notebook in VS Code with the `.venv/bin/python` kernel
to review the results. Notebooks 02 and 04 also save plots in `outputs/figures/`.

| Stage | Script | Review |
| --- | --- | --- |
| Check the eight source files | `run_audit.py` | [01 · Coverage and missing values](notebooks/01_data_audit.ipynb) |
| Build 2024–25 team matches | `prepare_data.py` | 1,003 fixtures, two rows per match |
| Explore scoring and form | `run_eda.py` | [02 · Sporting KC and the league](notebooks/02_exploratory_analysis.ipynb) |
| Forecast from league results | `run_baseline.py` | [03 · League baseline](notebooks/03_baseline_validation.ipynb) |
| Compare Elo with the baseline | `run_elo.py` | [04 · Elo](notebooks/04_elo.ipynb) |
| Compare three M2 priors on the 2024 schedule | `run_priors.py` | [05 · Poisson prior checks](notebooks/05_bayesian_poisson.ipynb) |

### Fit M2 on 2024

I run MCMC separately so I can rebuild the other tables without refitting.
After preparing the data, run `uv run python scripts/run_poisson.py`.
Open [06 · Poisson fit](notebooks/06_poisson_fit.ipynb) to review diagnostics,
replicated seasons and team ratings from `outputs/fit_2024/`. This fit uses
2024 only. It doesn't measure how well M2 predicts future matches.

### Validate M2 on 2025

After the pipeline, run `uv run python scripts/validate_poisson.py`. This
refits M2 on 97 dates. If interrupted, rerun the command to reuse completed
dates in `outputs/poisson_2025/cache/`. The 2024 fit is optional.

Open [07 · Walk-forward validation](notebooks/07_poisson_validation.ipynb)
to check the daily fits, compare M2 with Elo and review low scores and
rating gaps. Match forecasts are in `outputs/predictions/poisson_2025.csv`.

### Test recency on 2025

Run `uv run python scripts/validate_recency.py` after M2. It reuses the
saved M2 forecasts and fits three half-lives on the same 97 dates. Rerun
to resume. Review [08 · Recency](notebooks/08_recency.ipynb) for the
comparison and Sporting KC's pre-match ratings.

### Test historical non-penalty xG on 2025

Run `uv run python scripts/validate_npxg.py` after M2. It reuses the saved
M2 forecasts and resumes completed M4 dates. M4 uses four chains with
1,500 tuning steps and 1,500 retained draws each at a target acceptance
of 0.95. Open [09 · Non-penalty xG](notebooks/09_npxg.ipynb)
to compare forecasts, coefficients and Sporting KC ratings.

### Screen additional team stats

The pipeline also builds [10 · Feature screen](notebooks/10_feature_screen.ipynb).
Run `uv run python scripts/run_eda.py` to refresh just the exploratory tables.
I use the first 17 matches to predict scoring over the last 17 and check
whether any one stat adds enough to justify another walk-forward test.

### Explore starting lineups

After M4, run `uv run python scripts/explore_lineups.py` and open
[11 · Starting lineups](notebooks/11_lineups.ipynb). I check how stable
player OBV is and whether changes in the starting XI help explain M4's
2025 forecast errors. The script saves tables in `outputs/lineups_2025/`.

### Validate confirmed lineups on 2025

After M4, run `uv run python scripts/validate_lineups.py` and open
[12 · Personnel](notebooks/12_personnel.ipynb). M5 uses the same sampling
settings as M4. Rerun to resume completed dates. The comparison and
lineup revisions are in `outputs/personnel_2025/`.

### Evaluate the selected model on 2026

Run `uv run python scripts/validate_2026.py` and open
[13 · Final validation](notebooks/13_validation_2026.ipynb). This reads
the raw matches, team stats, lineups and player stats. It starts with 2024–25 and
updates after each date in 2026. I compare M4 with league frequencies,
Elo and M2 on the same fixtures. I also compare M5 with M4 once both
starting lineups are known. Rerun to resume. All results and cached
fits stay in `outputs/validation_2026/`, separate from development.

If any fits are flagged, run `uv run python scripts/validate_2026.py --review`.
This refits only those model dates with longer chains and higher target
acceptance. The original files stay in place. Notebook 13 shows the
comparison and uses the revised tables in `validation_2026/review/` when available.

### Rate the league after the last regular-season match

After the 2025 M4 and M5 runs and 2026 validation, run
`uv run python scripts/fit_ratings.py` and open
[14 · Team ratings](notebooks/14_ratings.ipynb). This fits M4 and M5 once
each on all 1,513 matches. `outputs/ratings/` holds the ratings, attack
and defense estimates, posterior draws and diagnostics. The historical
charts use saved pre-match forecasts, including revised 2026 fits when
available.

### Compare with the betting market (optional)

Save [Football-Data's USA CSV](https://www.football-data.co.uk/new/USA.csv)
as `data/raw/market/USA.csv`. After fitting the ratings, run
`uv run python scripts/compare_market.py` and open
[15 · Benchmarks](notebooks/15_benchmarks.ipynb). The notebook saves
three plots in `outputs/figures/benchmarks/`. Odds only enter this comparison.

### Investigate Sporting KC's defense

Run `uv run python scripts/explore_defense.py` and open
[16 · Defense](notebooks/16_defense.ipynb). This reads the raw StatsBomb
tables directly. It compares shot volume, chance quality, phases of play
and post-shot outcomes across 2024–26. The match list in
`outputs/defense/sporting_kc.csv` gives staff a starting point for video review.

Then run `uv run python scripts/explore_skc.py` and open
[17 · What changed in 2026?](notebooks/17_skc.ipynb). I compare the
schedule, opening formations, starters and attacking output across the
two halves of Sporting KC's season.

## Checks

Run `uv run pytest` and `uv run ruff check .` for tests and linting.
With the same inputs, `uv run python scripts/run_pipeline.py --check`
compares a fresh build with the saved pipeline dataset, tables and forecasts before
replacing them.
