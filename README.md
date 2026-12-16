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
3. In VS Code, select `.venv/bin/python` as the notebook kernel and run each
   notebook from top to bottom.

| Notebook | What it covers |
| --- | --- |
| [01 · Data audit](notebooks/01_data_audit.ipynb) | Fixture coverage, score reconciliation, lineups and player IDs |
| [01b · Missing values](notebooks/01b_missing_values.ipynb) | Undefined rates and missing player On-Ball Value |
| [02 · Exploratory analysis](notebooks/02_exploratory_analysis.ipynb) | Scoring, home advantage, Sporting KC and performance across matches and seasons |
| [03 · Baseline validation](notebooks/03_baseline_validation.ipynb) | Daily 2025 forecasts using league outcome frequencies from prior dates |
| [04 · Elo](notebooks/04_elo.ipynb) | Compare 16 Elo-Davidson settings, calibration, club ratings and points ranks |

The audit checks all three seasons. Exploratory analysis covers 1,003 regular-season
matches in 2024–25. We reserve 2026 for final forecast evaluation.

The notebooks create `data/processed/`, `outputs/tables/`, `outputs/predictions/` and `outputs/figures/`
as needed. Data and generated files stay local. Clear notebook outputs before committing.

Run `uv run pytest` for tests and `uv run ruff check .` for linting.
