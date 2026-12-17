# MLS team strength

**How good is Sporting KC right now?** In 2025, their goal difference went from
−0.29 per match over the first 17 games to −1.12 over the last 17. Their
non-penalty expected goal difference barely moved. How much did the team
actually change?

I rate each club by its expected goal difference against an average MLS
team at a neutral site. Across 510 development matches in 2025, adding
historical non-penalty xG to the Bayesian Poisson model lowered log loss
from 1.04841 to 1.04432. Elo scored 1.04947. The Poisson model estimates
attack and defense separately and puts uncertainty around each rating.
I kept that model (M4) for team ratings and match forecasts. Adding the
starting lineups (M5) barely changed log loss, so I use M5 to explore
how much a lineup change could move a forecast.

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

## Checks

Run `uv run pytest` and `uv run ruff check .` for tests and linting.
With the same inputs, `uv run python scripts/run_pipeline.py --check`
compares a fresh build with the saved pipeline dataset, tables and forecasts before
replacing them.
