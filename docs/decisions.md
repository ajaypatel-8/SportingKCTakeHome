# Team strength decisions

**What would I expect each club's goal difference to be against an average
MLS team on neutral ground?** That gives me a common opponent, a rating in
goals per match and a way to explain how much comes from attack and defense.

I wanted to push myself a bit and try something new with this project. Most of my professional experience so far has been frequentist and deep learning based, but I've seen and learned plenty about Bayesian frameworks. I knew fitting and checking a hierarchical Bayesian model would leave
less time to experiment with features. I thought that tradeoff would be worthwhile. I could show the staff how much uncertainty there was in each club's attack and defense, how confident I was that one team was stronger than
another, and how those uncertainties affected match forecasts. I also
liked that I could use what I'd learned across MLS to rate an expansion
team while it was still building a track record.

I chose **M4** for team ratings and **M5** for a forecast update once both
starting lineups are available. Here's how I got there.

## December 15, 2026 · Setting up the comparison

### What could I have known before kickoff?

I kept all 1,513 completed regular-season matches. I used official scores
from `sb_matches` because team totals missed opposition own goals in 136
records. The [audit](../notebooks/01_data/01_data_audit.ipynb) found no reliable
kickoff times, so every match on a date uses the same history. I assume
earlier dates' results were available by then.

- **2024** gave me 493 matches to start with.
- **2025** gave me 510 matches across 97 dates to compare models and tune settings.
- **2026** was my final forecast test. I'd already seen descriptive trends,
  including Sporting KC's xG, so I froze the specification before scoring
  forecasts and continued updating ratings daily.

I ranked forecasts by mean log loss. For match $i$, $p_i(y_i)$ is the
probability assigned to the actual outcome (home win, draw or away win).

$$
\text{Log loss} = -\frac{1}{N}\sum_{i=1}^{N}\log p_i(y_i)
$$

I also tracked the Brier score, summing squared probability errors across
all three outcomes and averaging over matches. Lower is better for both.

### What should a team model beat?

[M0](../notebooks/02_baselines_and_priors/03_baseline_validation.ipynb) used league outcome frequencies.
It came within 0.87 percentage points of each outcome's overall frequency, yet gave home
teams only a 43.9–45.4% chance of winning. Matching the overall rate tells
me little about whether teams given a 60% chance win that often.

For [M1](../notebooks/02_baselines_and_priors/04_elo.ipynb), I used Elo-Davidson to model draws
explicitly. I estimated home advantage and draw weight from 2024 and tested
16 settings in 2025. I chose $K=20$ and retained 75% of each club's gap
from average over the offseason. With only one offseason to learn from,
I wouldn't read much into the narrow win over 50% retention.

### How do I turn goals into a rating?

In [M2](../src/team_strength/models/poisson.py), I model home and away
goals as independent Poisson counts conditional on the scoring rates.
I use $H$ for the home club and $V$ for the visitors.

$$
\begin{aligned}
\log \lambda_H &= \mu + h/2 + A_H - D_V \\
\log \lambda_V &= \mu - h/2 + A_V - D_H
\end{aligned}
$$

Here $\mu$ is the neutral log scoring rate. I use one home effect $h$
because [club-specific effects](../notebooks/01_data/02_exploratory_analysis.ipynb)
showed little persistence. On neutral ground I set the venue adjustment
to zero. Stronger attack $A$ raises scoring and stronger defense $D$
reduces the opponent's scoring.

Game state can complicate that independence assumption. A team protecting
a lead may sit deeper while its opponent takes more risks. A red card can
also change both teams' scoring rates. I don't model those shifts within
a match.

Against an average opponent, both opposing effects are zero. For each
posterior draw, I calculate the expected goal difference for club $i$.

$$
S_i = \underbrace{e^{\mu+A_i}}_{\text{goals for}}
      - \underbrace{e^{\mu-D_i}}_{\text{goals against}}
$$

I report the mean of $S_i$ and its 5th and 95th percentiles. That interval
describes uncertainty about team strength. A single match is more variable.

I center attack and defense separately so each sums to zero across clubs.
Each group shares a learned spread, pulling teams with little history
toward average. My priors use standard deviations as the scale parameter.

$$
\mu \sim \mathcal{N}(\log 1.4, 0.20), \quad
h \sim \mathcal{N}(0.20, 0.15), \quad
\sigma_A,\sigma_D \overset{\mathrm{ind}}{\sim} \mathrm{HalfNormal}(0.20)
$$

I [simulated 2,000 seasons per scale](../notebooks/02_baselines_and_priors/05_bayesian_poisson.ipynb).
At 0.25, 20% of seasons included a team scoring 10+ in a match. At 0.20
that fell to 11.2%. At 0.15 the clubs looked too similar.

## December 16, 2026 · Choosing a model

### Did the model reproduce 2024?

The [2024 fit](../notebooks/03_development/06_poisson_fit.ipynb) used four NUTS chains
with 1,000 warmup steps and 1,000 retained draws each. There were no
divergences and maximum R-hat was 1.006. All ten observed statistics fell
inside their 90% posterior predictive intervals. The median simulated
season still had fewer scoreless draws than we saw (23 vs. 30).

### What improved forecasts in 2025?

I [refit M2 daily](../notebooks/03_development/07_poisson_validation.ipynb) using all
earlier dates. For San Diego's debut I drew its effects from the learned
league distributions. For each posterior draw I used the Skellam distribution
of the goal difference to calculate win, draw and loss probabilities, then
averaged those probabilities across draws.

| Model | Log loss | Brier |
| --- | ---: | ---: |
| M0 · League frequencies | 1.07346 | 0.64955 |
| M1 · Elo-Davidson | 1.04947 | 0.63121 |
| M2 · Goals only | 1.04841 | 0.63008 |
| M3 · Best decay setting (365 days) | 1.05546 | 0.63577 |
| M4 · Historical non-penalty xG | 1.04432 | 0.62734 |
| M5 · Starting lineups | 1.04410 | 0.62733 |

**M2 was close to Elo.** The paired log loss difference was −0.00106
(standard error 0.00379). I group paired errors by match date throughout.
These approximate standard errors ignore dependence across dates and model selection.

### Should older matches count less?

[M3](../notebooks/03_development/08_recency.ipynb) weighted each match's log likelihood
by $w_i = 2^{-t_i/T}$, where $t_i$ is days since the match and $T$ is the
half-life. I left weights unnormalized so an offseason would pull ratings
back toward average.

**I kept equal weights.** All three half-lives (365, 180 and 90 days)
hurt forecasts. At 90 days the spread of pre-match ratings over clubs'
last 17 games shrank from 0.233 to 0.061 goals per match. Excluding dates
with sampling flags left the ordering unchanged.

### Does chance creation add anything beyond scores?

Sporting KC's goal difference fell from −0.29 to −1.12 per match between
halves of 2025. Their non-penalty expected goal (npxG) difference barely
moved. I wanted to know how much that distinction mattered for forecasting.

[M4](../notebooks/03_development/09_npxg.ipynb) still predicts goals. For both npxG created
and conceded, I use the club's average over $n$ earlier matches, centered
on the league average. I give the league average five matches of weight.

$$
\begin{aligned}
x_i &= \frac{n}{n+5}(\bar{x}_i-\bar{x}_{\mathrm{MLS}}) \\
A_i &= a_i + \beta_A x_i^{\mathrm{for}} \\
D_i &= d_i - \beta_D x_i^{\mathrm{against}}
\end{aligned}
$$

The lowercase effects capture remaining team differences. Both coefficients
have independent normal priors with mean zero and SD 0.30. Debutants start
at zero for both features. I apply the same cutoff to every training row.
The raw averages don't adjust for schedule difficulty.

**I chose M4.** Log loss improved over M2 in both halves (overall change
−0.00409, SE 0.00177). I [screened eight more stats](../notebooks/03_development/10_feature_screen.ipynb).
Only transition xG helped predict both scoring and conceding, by less than
0.003 goals per match in RMSE. I saved it for the club analysis.

After 16 flagged dates, I raised target acceptance to 0.95 and increased
warmup and retained draws to 1,500 each per chain. Two dates still had
one divergence each. Dropping both barely changed the gain (−0.00425).

### What do the starters add?

I [rated players](../notebooks/03_development/11_lineups.ipynb) using historical On-Ball
Value per 90, shrunk toward their positional average with 900 minutes of
prior weight. I compared each XI with its previous ten complete lineups
(or fewer), rating all players at the same cutoff.

In [M5](../notebooks/03_development/12_personnel.ipynb), $L$ is the home lineup change
minus the away change. I add $\gamma L/2$ to the home log rate and subtract
it from the away log rate, with $\gamma \sim \mathcal{N}(0,0.50)$.
Missing gaps enter training as zero. I fall back to M4 for forecasts
without a gap, as on San Diego's debut.

The gain over M4 was tiny (−0.00022, SE 0.00196). I kept M5 as a separate
matchday test, assuming recorded starters were known before kickoff.

## December 17, 2026 · Final evaluation

### Did the ratings predict future results?

I started with 1,003 matches and [forecast all 510 fixtures](../notebooks/04_validation_and_ratings/13_validation_2026.ipynb)
across 89 dates without further feature or prior changes.

| Model | Log loss | Brier |
| --- | ---: | ---: |
| M0 · League frequencies | 1.06568 | 0.64367 |
| M1 · Elo-Davidson | 1.04946 | 0.63121 |
| M2 · Goals only | 1.05509 | 0.63519 |
| M4 · Historical npxG | 1.04763 | 0.62954 |
| M5 · Starting lineups | 1.04257 | 0.62596 |

- **M4 improved on M2** (−0.00747, SE 0.00233). Its edge over Elo was
  small relative to the uncertainty (−0.00184, SE 0.00485).
- **Higher-rated teams did better.** I sorted fixtures by pre-match home
  rating minus away rating. Across five equal groups, the home team's
  average goal difference rose steadily (−0.23, +0.09, +0.56, +0.80 and
  +0.96 goals per match).
- **M4 underestimated draws** (117 expected, 130 observed). Most of the
  shortfall came from draws of 2–2 or higher (40 vs. 58).
- **M5 improved on M4** (−0.00505, SE 0.00259). I'd use it once both
  lineups are known. I could also swap one starter and hold everything
  else fixed to see how the forecast changes. I'd use that as a rough
  comparison of the two players. M5 doesn't account for how well each
  fits the tactics or plays alongside the other ten starters.

I checked calibration in 10-percentage-point bins. In the 128 matches
where M4 gave the home team a 50–60% chance of winning, the average
forecast was 54.6% and the observed win rate was 53.9%. In the 40–50%
bin, those figures were 45.1% and 48.8%. I'd test whether training on
more seasons improves calibration. I'd also want more held-out matches
to assess how reliable the rarer, more extreme forecasts are.

I reran six flagged fits with 3,000 warmup steps, 3,000 draws per chain
and target acceptance 0.99. All 267 fits then passed with zero divergences
and maximum R-hat 1.0091. Excluding those dates preserved the ordering.

### How do the rankings compare with the market?

I [fit the closing ratings](../notebooks/04_validation_and_ratings/14_ratings.ipynb) on all 1,513
matches, ranking teams by mean strength and ranking them again within
each draw to measure uncertainty. Historical ratings use pre-match fits.

For an [external benchmark](../notebooks/04_validation_and_ratings/15_benchmarks.ipynb), I normalized
inverse [closing odds](https://www.football-data.co.uk/usa.php) to sum to
one. I regressed $\log(p_H/p_V)$ on a common home advantage and the difference
between club ratings. This compares the market's season average with M4's
closing snapshot. Odds never entered training or selection.

Rank correlation was 0.92, and both rankings agreed on the top and bottom
five clubs. The market forecast matches better (log loss 1.01796) and may
have had later information. For Sporting KC, M4 projected 33.5 points
across the season, the market 29.0 and the team earned 26.

I'd still want our own ratings at Sporting KC. We can trace a change
in a team's rating back to attack or defense and explain it to the staff.
We could also test whether internal player availability data improves
our forecasts before lineups come out. I'd keep using the market as an
external benchmark.

### Where would I start with Sporting KC?

**Defense.** We ranked 30th at −0.66 goals per match (90% credible interval
−0.91 to −0.43, rank range 27–30 across the middle 90% of draws). Against
an average opponent we'd score 1.37 (23rd) and concede 2.03 (30th).

We [allowed 0.50 more npxG per match](../notebooks/05_club_analysis/16_defense.ipynb) than
MLS average. Splitting the interaction equally, shot volume accounted for
0.26 and shot quality for 0.24. Our keepers faced 77.8 post-shot xG and
conceded 74 comparable goals after excluding penalties and own goals.
I'd investigate how opponents got those shots first.

[Transition xG conceded](../notebooks/05_club_analysis/17_skc.ipynb) fell from 0.77 to 0.37
between halves of 2026. The improvement began before our first 4-4-2
start and personnel changed too. I'd [review away games with the staff](club_workflow.md)
before attributing the change to tactics.

## Limitations and future work

- **Predictive performance and calibration.** Closing odds beat M4 on log
  loss, and M4's edge over Elo was quite small. M4 underestimated draws
  (117 expected, 130 observed), particularly those ending 2–2 or higher
  (40 expected, 58 observed). I'd want to check whether this gap persists
  across seasons.
- **Responsiveness.** M4 gives every match equal weight. Between halves of
  2026, Sporting KC's npxG difference improved from −1.06 to −0.40 per
  match while its average pre-match rating slipped from −0.58 to −0.67.
  The time decay I tested in M3 hurt forecasts in 2025. I'd try letting
  attack and defense evolve separately over time.
- **What drives attack and defense?** Our Sporting KC analysis breaks down
  past performances, but M4 can't tell us how much attacking ability comes
  from ball progression, chance creation or finishing. The defensive
  rating also combines chance prevention, tackling ability and goalkeeping.
  I'd work with coaches and performance analysts to identify which skills
  would be most useful to isolate and how best to measure them.
- **Individual player contributions.** M5 adjusts for both starting lineups
  together and assumes we knew the starters before kickoff. To evaluate a
  potential signing, I'd want to estimate the player's contribution, how
  many minutes he'd play and whose minutes he'd take to see the opportunity
  cost and benefits of adding that player.
- **Match context and assumptions.** M4 accounts for opponent strength
  when modeling goals, but the historical npxG averages don't. M4 also
  assumes the teams score independently given their rates. Game state,
  red cards or changes in tactics can affect both teams' chances of scoring.
- **Data and generalizability.** I had three MLS seasons and only one for
  final evaluation. I'd want more examples of past expansion teams and major
  roster changes before relying on early-season ratings. I also left
  SkillCorner data out of the model. I'd use tracking data to investigate how
  quickly teams recover defensively after losing possession and how
  compact they stay as they recover.
