# MLS team strength

I chose to answer option three from the take home assesment, building out a team strength model that allows us to model teams' underlying strength and predict results of future match outcomes. I implemented a sequence of models, testing out a baseline, ELO model, and a Bayesian framework, sticking with the Bayesian result as the final model. Attached in the repository is all of my code, exploratory notebooks, presentation assets, and hypothetical tools and tables we could run with at Sporting KC.

**How good is Sporting KC?**

I rate a team by how many goals I'd expect it to score minus how many I'd
expect it to concede against an average MLS opponent on neutral ground.
That puts every team on the same schedule and venue for comparison.

After the last regular-season match on November 8, 2026, I had Sporting KC
**30th in MLS at −0.66 goals per match** (90% credible interval −0.91 to −0.43). There attack came in at 23rd at 1.37 goals scored and the defense 30th at 2.03 goals conceded. 

The last eight away games from Sporting KC stood out to me, where they allowed 1.95 non-penalty xG per game. Those opponents had been averaging 1.44 npxG at home against everyone else. [More info here](docs/club_workflow.md).

## How well did the ratings predict results?

I started with 2024, chose the model based on 2025 results and ran it on all 510
regular-season matches in 2026. I kept the model specification fixed and
updated estimates using only earlier match dates. I also scored the probabilities
of a home win, draw and away win. Lower log loss indicates a  better model.

| Forecast | 2026 log loss |
| --- | ---: |
| League frequencies (M0) | 1.06568 |
| Elo-Davidson (M1) | 1.04946 |
| Bayesian Poisson with goals only (M2) | 1.05509 |
| **Add historical non-penalty expected goals (M4)** | **1.04763** |
| Add the starting lineups (M5) | 1.04257 |
| Closing betting market | 1.01796 |

I decided to use M4 for team ratings. It was competitive with Elo and separates
attack from defense. When I sorted matches into five groups by the
pre-match rating gap, the home team's average goal difference rose
from −0.23 to +0.96, showing that our model was on the right track. M4 still expected only 117 draws against 130 observed, something I'd like to look into with more time.

I'd use M5 as a matchday update once both teams announce their starting eleven. One assumption here is that recorded lineups were available before kickoff, which may not always be the case.
Closing odds gave better forecasts and may reflect later information that isn't explicitly available to us in the given datasets. The team rankings I estimated from those odds agreed closely with M4
(Spearman correlation 0.92). Both ranked Sporting KC last.

[Model decisions and limitations](docs/decisions.md) · [Research](docs/research.md) · [Club workflow](docs/club_workflow.md)

## Reproduce the results

Use Python 3.12 and uv. Put the six supplied `sb_*.csv` files in
`data/raw/statsbomb/` and the two `sk_*.csv` files in `data/raw/skillcorner/`.
The audit checks all eight files. The models use StatsBomb data.

From the repo root, run the following in order. The first script prepares
the development data, league baseline, Elo and prior checks. The daily
Bayesian fits take the most time. Rerun an interrupted validation command
to reuse completed dates.

```bash
uv sync --locked
uv run python scripts/run_pipeline.py
uv run python scripts/validate_poisson.py
uv run python scripts/validate_npxg.py
uv run python scripts/validate_lineups.py
uv run python scripts/validate_2026.py
uv run python scripts/validate_2026.py --review
uv run python scripts/fit_ratings.py
uv run python scripts/explore_defense.py
uv run python scripts/explore_skc.py
```

The review step refits flagged dates with stricter sampling settings.
Use `outputs/validation_2026/review/` when present, otherwise
`outputs/validation_2026/`. The final ratings in `outputs/ratings/` use
all 1,513 matches. I never use those end-of-season ratings to score earlier games.

For the market comparison, save [Football-Data's USA CSV](https://www.football-data.co.uk/new/USA.csv)
as `data/raw/market/USA.csv` and run `uv run python scripts/compare_market.py`.
Odds only enter this comparison.

### Where to look

The Python code in [src/team_strength](src/team_strength/) handles data
preparation, modeling and analysis. The [notebooks](notebooks/) read saved
results. Open them in VS Code with the project's `.venv` kernel.

| Question | Notebook |
| --- | --- |
| What's in the data? | 01–02 |
| What do the baselines and priors look like? | 03–05 |
| What did I try in development? | 06–12 |
| Did the ratings predict future results? | [13 · Validation](notebooks/13_validation_2026.ipynb) |
| How do teams compare? | [14 · Ratings](notebooks/14_ratings.ipynb) and [15 · Market](notebooks/15_benchmarks.ipynb) |
| What changed for Sporting KC? | [16 · Defense](notebooks/16_defense.ipynb) and [17 · Season review](notebooks/17_skc.ipynb) |

Three additional experiments are independent of the final ratings.
After the main run, generate their results with

```bash
uv run python scripts/run_poisson.py       # 06 · 2024 posterior checks
uv run python scripts/validate_recency.py  # 08 · M3, three time-decay settings
uv run python scripts/explore_lineups.py   # 11 · Starting XI analysis
```

### Checks

```bash
uv run pytest
uv run ruff check .
uv run python scripts/run_pipeline.py --check
```

The last command compares a fresh development build with the saved team
matches, tables and baseline forecasts. It doesn't rerun the daily Bayesian fits.
