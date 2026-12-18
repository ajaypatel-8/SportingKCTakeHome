# MLS team strength

I chose Option 3 of the take-home assessment. I wanted to estimate each
MLS team's underlying strength and see how well those ratings could
predict future match results.

I started with a league baseline, then tested Elo and a series of
Bayesian models. I landed on a hierarchical Bayesian model because I
wanted to see how much uncertainty there was in each team's rating and
let teams with only a few matches draw on what we learned about the
rest of the league. OpenAI's Codex tool was used to accelerate development and execute my ideas here.

Here are some links to relevant documents from my work:

[Read the four-slide presentation (PDF)](presentation/MLS%20Team%20Strength.pdf) · [Editable PowerPoint with speaker notes](presentation/MLS%20Team%20Strength.pptx)

[Model decisions and limitations](docs/decisions.md) · [Research](docs/research.md) · [Club workflow](docs/club_workflow.md) · [Reproduce the results](#reproduce-the-results)

## How good is Sporting KC?

I rate a team by how many goals I'd expect it to score minus how many I'd
expect it to concede against an average MLS opponent on neutral ground.
That gives every team the same opponent and venue for comparison.

After the last regular-season match on November 8, 2026, I had Sporting KC
**30th in MLS at −0.66 goals per match** (90% credible interval −0.91 to −0.43).
Against that average opponent on neutral ground, I'd expect Sporting KC
to score 1.37 goals and concede 2.03 per match. Their attack ranked 23rd
and their defense ranked 30th.

Sporting KC's last eight away games stood out to me. They allowed 1.95
non-penalty expected goals (npxG) per game. Those opponents averaged
1.44 npxG at home against everyone else that season.
[Here's what I'd review with the staff](docs/club_workflow.md).

## How well did the ratings predict results?

I started with 2024, chose the model based on 2025 results and ran it on all 510
regular-season matches in 2026. I kept the model specification fixed and
updated estimates using only earlier match dates. I then scored the probabilities
of a home win, draw and away win. Lower log loss indicates better
probabilistic forecasts from a model.

| Forecast | 2026 log loss |
| --- | ---: |
| League frequencies (M0) | 1.06568 |
| Elo-Davidson (M1) | 1.04946 |
| Bayesian Poisson with goals only (M2) | 1.05509 |
| **Add historical non-penalty expected goals (M4)** | **1.04763** |
| Add the starting lineups (M5) | 1.04257 |
| Closing betting market | 1.01796 |

I dropped M3 because giving recent games more weight hurt 2025 forecasts
at all three decay rates I tested. I chose M4 for team ratings because it
was competitive with Elo and separates attack from defense. It underestimated
draws in 2026, predicting 117 across the season when there were 130.

**Did stronger teams perform better?** I sorted matches by the home team's
pre-match rating minus the away team's and split them into five groups of
102. The home team's average goal difference rose with each group, from
−0.23 goals per match when the visitors had the biggest rating advantage
to +0.96 when the home team did.

I also checked how closely the predicted margins matched the results.
M4 projected home margins of −0.23 and +0.93 goals per match in the two
outer groups, which was a positive sanity check. In the middle group, it projected +0.34 and we saw +0.56.

I'd use M5 as a matchday update once both teams announce their starting
lineups. I assumed the recorded starters were known before kickoff.

Closing odds gave better forecasts and may reflect later information.
The season-long rankings I estimated from those odds agreed closely with
M4's end-of-season rankings (Spearman correlation 0.92). Both ranked
Sporting KC last.

## Dashboard

I built this dashboard to bring the results of this work together and make
them accessible to others across the club. It's not perfect by any means,
but it's an example of what an internal analytics tool at Sporting KC could
look like and how different departments might use this initial model.

![MLS ratings with 90% credible intervals. Sporting KC ranks 30th at −0.66 goals per match.](docs/images/league_overview.png)

[Download the dashboard (ZIP, 2.5 MB)](https://github.com/ajaypatel-8/SportingKCTakeHome/raw/refs/heads/main/presentation/SportingKC.zip)

Unzip the file and open `SportingKC.html` in a browser. It works offline.
Try comparing Sporting KC and St. Louis City, then switch to Match Simulator
to see how playing at home changes the forecast.

The public version leaves out match replays, match-level trends and the
video review table to keep the supplied match data private.

## Reproduce the results

You'll need Python 3.12, uv and the original data pack to rebuild the
results and full dashboard. Put the six supplied `sb_*.csv` files in
`data/raw/statsbomb/` and the two `sk_*.csv` files in `data/raw/skillcorner/`.
The audit checks all eight files. The models use StatsBomb data.

From the repo root, run the following in order. The first script prepares
the development data, league baseline, Elo and prior checks. The daily
Bayesian fits take the most time. Rerun an interrupted validation command
to reuse completed dates.

```bash
uv sync --locked
uv run python scripts/run_pipeline.py
uv run python scripts/validation/validate_poisson.py
uv run python scripts/validation/validate_npxg.py
uv run python scripts/validation/validate_lineups.py
uv run python scripts/validation/validate_2026.py
uv run python scripts/validation/validate_2026.py --review
uv run python scripts/analysis/fit_ratings.py
uv run python scripts/analysis/explore_defense.py
uv run python scripts/analysis/explore_skc.py
```

**A quick note for Mac users.** I ran into a compiler error fitting the
Bayesian models because my Xcode Command Line Tools and the default macOS
SDK were out of sync it seemed. I had SDK 26.5 installed, so I ran the following in the same terminal before retrying the fit. Not sure if this is a consistent issue but wanted to note.

```bash
export SDKROOT=/Library/Developer/CommandLineTools/SDKs/MacOSX26.5.sdk
```

The review step refits flagged dates with stricter sampling settings.
The scripts and notebooks use the reviewed forecasts when they cover
the flagged dates from the current run. Otherwise, they use the original
forecasts in `outputs/validation_2026/`. The final ratings in `outputs/ratings/` use
all 1,513 matches. I never use those end-of-season ratings to score earlier games.

**Optional market comparison.** Save [Football-Data's USA CSV](https://www.football-data.co.uk/new/USA.csv)
as `data/raw/market/USA.csv` and run `uv run python scripts/analysis/compare_market.py`.
I used closing odds only as a benchmark. 

**Full dashboard.** Run `uv run python scripts/build_dashboard.py` and open
`outputs/SportingKC.html` in a browser to access the full dashboard. Run the market comparison first
to include market ranks, points and closing odds scores in the html.

The full version adds 2026 match replays to Match Simulator. Team Analysis
also includes match trends and video review filters. Replays use the original
pre-match forecasts. The opponent benchmarks in Team Analysis use the
full season for retrospective review.

**Public dashboard.** The HTML generated above contains match records.
I [packaged the public preview separately](docs/dashboard.md) for the README download.

### Where to look

The Python code in [src/team_strength](src/team_strength/) handles data
preparation, modeling and analysis. The [scripts](scripts/) are grouped by
task. Start with `run_pipeline.py` to prepare the data and run the baselines.

I numbered the [notebooks](notebooks/) in the order I worked through the project.
They read saved results. Open them in VS Code with the project's `.venv` kernel.

| Question | Notebook |
| --- | --- |
| What's in the data? | [01–02](notebooks/01_data/) |
| What do the baselines and priors look like? | [03–05](notebooks/02_baselines_and_priors/) |
| What did I try in development? | [06–12](notebooks/03_development/) |
| Did the ratings predict future results? | [13 · Validation](notebooks/04_validation_and_ratings/13_validation_2026.ipynb) |
| How do teams compare? | [14 · Ratings](notebooks/04_validation_and_ratings/14_ratings.ipynb) and [15 · Market](notebooks/04_validation_and_ratings/15_benchmarks.ipynb) |
| What changed for Sporting KC? | [16 · Defense](notebooks/05_club_analysis/16_defense.ipynb) and [17 · Season review](notebooks/05_club_analysis/17_skc.ipynb) |

Three additional experiments are independent of the final ratings and were rather things I had tested out of curiosity and exploration.
After the main run, generate their results with

```bash
uv run python scripts/development/run_poisson.py      # 06 · 2024 posterior checks
uv run python scripts/validation/validate_recency.py  # 08 · M3, three time-decay settings
uv run python scripts/development/explore_lineups.py  # 11 · Starting XI analysis
```

### Checks

```bash
uv run pytest
uv run ruff check .
uv run python scripts/run_pipeline.py --check
```

The last command compares a fresh development build with the saved team
matches, tables and baseline forecasts. It doesn't rerun the daily Bayesian fits.
