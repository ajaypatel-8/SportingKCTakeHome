# MLS team strength

How many goals would a team score and concede against an average MLS opponent
at a neutral venue? We use the expected margin to compare clubs and evaluate
the model through forecasts of future matches. Sporting Kansas City is the case study.

[Decision log](docs/decisions/decision_log.md) · [Literature review](docs/research/literature_review.md) · [Club workflow and dashboard concept](docs/club_workflow.md)

The analysis covers data quality, performance trends, league frequencies and Elo. The planned
model will estimate team strength with uncertainty and test whether confirmed
starting lineups improve forecasts beyond the team rating.

## Reproduce the analysis

1. Run `uv sync --locked` from the repository root.
2. Place the six supplied `sb_*.csv` files in `data/raw/statsbomb/` and the two
   `sk_*.csv` files in `data/raw/skillcorner/`.
3. Run `uv run python scripts/run_pipeline.py` to build the development dataset,
   audit reports, EDA tables and 2025 predictions. The scripts call functions
   in `src/team_strength/`. No notebook execution is required for these outputs.
4. To investigate results or save figures, open any notebook in VS Code,
   select `.venv/bin/python` and run it from top to bottom.

To verify a previous run with the same inputs, use
`uv run python scripts/run_pipeline.py --check`. It builds in a temporary
directory and compares the processed Parquet file, both prediction files
and existing CSVs under `outputs/tables/`. It updates local results only
after all comparisons pass. Use the ordinary command for a first run.

### Run a single stage

Run `uv run python scripts/<filename>` from the repository root.

| Script | Reads | Produces |
| --- | --- | --- |
| `run_audit.py` | All eight source files | Structural checks and missing-value reports |
| `prepare_data.py` | StatsBomb matches and team matches | 2024–25 team matches in `data/processed/` |
| `run_eda.py` | Prepared team matches | Scoring, club and bootstrap tables |
| `run_baseline.py` | Prepared team matches | M0 forecasts, daily cutoffs and scores |
| `run_elo.py` | Prepared team matches and M0 forecasts | 16 settings, rankings and forecasts for K = 20, 75% retention |

### Review results

| Notebook | What it covers |
| --- | --- |
| [01 · Data audit](notebooks/01_data_audit.ipynb) | Fixture coverage, score reconciliation, lineups and player IDs |
| [01b · Missing values](notebooks/01b_missing_values.ipynb) | Undefined rates and missing player On-Ball Value |
| [02 · Exploratory analysis](notebooks/02_exploratory_analysis.ipynb) | Scoring, home advantage, Sporting KC and performance across matches and seasons |
| [03 · Baseline validation](notebooks/03_baseline_validation.ipynb) | Daily 2025 forecasts using league outcome frequencies from prior dates |
| [04 · Elo](notebooks/04_elo.ipynb) | Compare 16 Elo-Davidson settings, calibration, club ratings and points ranks |

The audit checks all three seasons. Exploratory analysis covers 1,003 regular-season
matches in 2024–25. We reserve 2026 for final forecast evaluation.

Scripts write tables to `outputs/tables/` and forecasts to `outputs/predictions/`.
Notebooks 02 and 04 save plots to `outputs/figures/`. Data and generated files
stay local. Clear notebook outputs before committing.

Run `uv run pytest` for tests and `uv run ruff check .` for linting.
