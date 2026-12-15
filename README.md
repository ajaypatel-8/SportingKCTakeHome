# MLS team strength

Estimate attack and defense against league-average opposition at a neutral venue.
Report strength in goals per match and evaluate forecasts on future MLS matches.

[Literature review](docs/research/literature_review.md) · [Decision log](docs/decisions/decision_log.md)

## Environment

From the repository root, create or update the environment with uv.

```sh
uv sync --locked
```

Open the repository in VS Code with the Python and Jupyter extensions installed.
Open or create an `.ipynb` file in `notebooks/`, choose **Select Kernel**, then
choose the Python environment at `.venv/bin/python`. The project includes `ipykernel`.

The lockfile pins the Python 3.12 environment's dependencies.
Use `uv add` to change dependencies and commit both
`pyproject.toml` and `uv.lock`.

## Local data

Keep the supplied 2024–2026 CSVs unchanged. Git excludes data and generated outputs.

| Directory | Files |
| --- | --- |
| `data/raw/statsbomb/` | `sb_matches.csv`, `sb_lineups.csv`, `sb_team_match.csv`, `sb_team_season.csv`, `sb_player_match.csv`, `sb_player_season.csv` |
| `data/raw/skillcorner/` | `sk_players.csv`, `sk_player_physical_season.csv` |
| `docs/assignment/` | Optional local copy of the task PDF |

Access files from any notebook or script using the editable package.

```python
from team_strength import paths

matches = paths.STATSBOMB / "sb_matches.csv"
```

## Workflow

Start with [01 · Data audit](notebooks/01_data_audit.ipynb). Run the cells in order
and review the counts before exporting. The last cell writes `data_inventory.csv`,
`missingness_summary.csv` and `integrity_checks.csv` under `outputs/tables/`.
The audit uses all seasons for integrity checks only. Reserve 2026 for final evaluation.

Follow with [01b · Missing values](notebooks/01b_missing_values.ipynb) and
[02 · Exploratory analysis](notebooks/02_exploratory_analysis.ipynb). Run 02 in order
with a fresh kernel. Expect 1,003 fixtures and 2,006 team observations from 2024–25.
Sections 4–6 compare early and late performance, recent form and the offseason
transition. The final cell saves `data/processed/team_matches_2024_2025.parquet`,
14 tables in `outputs/tables/eda/` and seven charts in `outputs/figures/eda/`. These are
post-match observations. Use only earlier dates for prediction features.

- Number notebooks in `notebooks/` in reading order. Clear outputs before committing.
- Put reusable data, feature, model, evaluation and visualization code in
  `src/team_strength/`. Use snake_case names and run entry points with
  `uv run python scripts/<name>.py` as they are added.
- Write intermediate and analysis-ready Parquet files to `data/interim/` and
  `data/processed/` respectively.
- Save figures, tables, models, predictions and diagnostics in their matching
  `outputs/` subdirectories. Keep final submission materials in `presentation/`.
- Use `uv run ruff check .` for linting and `uv run pytest` for tests.
