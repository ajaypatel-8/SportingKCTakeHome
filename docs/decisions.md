# Team strength decisions

## December 15, 2026

### What am I trying to measure?

For Option 3, I want to know how many goals a club would score and concede
against an average MLS opponent on neutral ground with its usual players.
A rating of +0.4 would mean I'd expect that team to outscore its opponent
by 0.4 goals per match. I'll show both components and a credible interval
for the difference.

### What counts as available information?

- **Sample.** I kept all 1,513 completed regular-season matches across the
  three seasons. I use official scores from `sb_matches`. Team totals omit
  opposition own goals in 136 team records.
- **Cutoff.** The [audit](../notebooks/01_data_audit.ipynb) found no reliable
  kickoff times. Every match on a date gets the same history. I assume
  previous dates' results are available by then.
- **Development.** I start with 493 matches in 2024 and update after each of
  the 97 match dates in 2025. Each model forecasts the same 510 fixtures.
- **Final evaluation.** I'll freeze features, priors, settings and scoring
  rules before evaluating 2026. Ratings still update daily. I've already
  reviewed descriptive 2026 data, including Sporting KC's xG trends.

### How much does knowing the teams help?

| 2025 validation | Log loss | Brier score |
| --- | ---: | ---: |
| [M0 · League frequencies](../notebooks/03_baseline_validation.ipynb) | 1.07346 | 0.64955 |
| [M1 · Elo-Davidson](../notebooks/04_elo.ipynb) | 1.04947 | 0.63121 |

I rank models by mean natural-log loss. I also sum squared probability
errors across home win, draw and away win for each match, then average
those Brier scores. Every fixture counts equally. Lower is better for both.

M0 came within 0.87 percentage points of each outcome's overall frequency.
But it gave home teams a 43.9–45.4% chance of winning. That tells me little
about whether teams given a 60% chance actually win that often.

**Elo selection.** I chose K = 20 and 75% offseason retention. All 16 settings
beat M0. This pair had the lowest log loss, but 50% retention at the same K
was only 0.00024 worse. I have one offseason to learn from, and I used these
matches for selection. The 2.24% improvement may be optimistic.

Every club starts at 1500, including expansion teams. Elo uses results alone
on a 400-point scale. I set home advantage and draw weight from 2024
non-neutral results, treating the two sides as equally rated. That ignores
schedule imbalance. Neutral fixtures get no home advantage.

### What does M2 assume?

I model each team's goals as independent Poisson counts given the teams and
venue. The log scoring rate is the league baseline plus attack minus the
opponent's defense. I add half the home effect for the hosts and subtract
half for the visitors. Both adjustments disappear on neutral ground.
I use one league home effect because club-specific effects showed little
persistence from 2024 to 2025.

I chose starting priors with the development data in mind. The neutral
log rate has a normal prior centered at log(1.4) with SD 0.2. The home
effect has a normal prior centered at 0.2 with SD 0.15. At those values,
two average teams would score about 1.55 and 1.27 goals.

Attack and defense each sum to zero across clubs. I give them independent
normal effects with separate half-normal priors on their standard deviations.
I chose **0.20** for both prior scales after [simulating 2,000 seasons per
setting](../notebooks/05_bayesian_poisson.ipynb). Moving from 0.25 to 0.20
cut the share of seasons with a team scoring 10+ in a match from 20.0% to
11.2%. At 0.15 it fell to 5.4%, but clubs looked more alike. The median
across-club standard deviation of goal difference per match was 0.39 at
0.15 and 0.45 at 0.20, compared with 0.51 in 2024.

## December 16, 2026

### What did M2 learn from 2024?

I [fit M2 to 493 matches](../notebooks/06_poisson_fit.ipynb) in 11.4 seconds.
Each of four NUTS chains had 1,000 warmup steps and 1,000 retained draws.
There were no divergences or tree depth hits. Maximum R-hat was 1.006.
Minimum effective sample sizes were 1,489 for the bulk and 2,337 for the tails.

Against an average opponent, an average team would score 1.53 goals on
neutral ground, 1.70 at home and 1.38 away. Attack and defense varied about
equally across clubs (posterior mean log-scale SDs of 0.146 and 0.145).

**Sporting KC ranked 22nd of 29** by mean strength, 17th in attack and 26th
in defense. I estimated 1.52 goals for and 1.71 against on neutral ground.
Subtracting within each draw gave a mean margin of −0.19 and a 90% credible
interval of −0.55 to +0.15. Only four clubs had intervals excluding zero,
so I'd be cautious about small differences in rank.

Sporting KC's actual margin was −0.44 and its non-penalty xG margin was
−0.40. Does the model pull weaker clubs too close to average? The median
spread in club goal differences was also a bit low (SD 0.46 vs. 0.51).
I'll check whether larger rating gaps predict larger future margins.

**Replaying 2024**, the share of seasons with a team scoring 10+ in a match
fell from 11.2% before fitting to 2.3% after. None of 4,000 replays had a
team score 20+. All ten observed statistics fell within their 90% predictive
intervals, though the median replay had fewer 0–0 draws (23 vs. 30) and
more 1–0 home wins (37 vs. 29).

### How do I forecast a match with M2?

The only pre-match inputs are the two clubs and who's at home, if anyone.
I estimate attack and defense from official scores, giving every earlier
match equal weight. Dates set the cutoff. Elo, xG and lineups don't enter M2.

I [refit each morning](../notebooks/07_poisson_validation.ipynb) using the
original priors and all earlier dates. For San Diego's debut I draw attack
and defense from the league distributions learned so far. After that its
own results contribute to the fit.

For each posterior draw I use the Skellam distribution (the difference
between two independent Poisson counts) to get home, draw and away
probabilities. Then I average those probabilities over all 4,000 draws.
This keeps uncertainty in the forecast and avoids cutting off high scores.

### Did the ratings hold up in 2025?

All 97 daily fits passed the diagnostic checks and took about 15 minutes
of fitting time combined. I scored the same 510 matches for each model.

| Model | Log loss | Brier score |
| --- | ---: | ---: |
| M0 · League frequencies | 1.07346 | 0.64955 |
| M1 · Elo-Davidson | 1.04947 | 0.63121 |
| M2 · Bayesian Poisson | 1.04841 | 0.63008 |

I'd call M2 and Elo close. The mean paired log loss difference was −0.00106
with an approximate standard error of 0.00379 when grouping by date.
That calculation ignores dependence across dates and my Elo tuning.

**The ratings separated teams.** I sorted matches by the home team's
neutral rating minus the visitors' and split them into five groups of 102.
Actual home margins rose steadily from −0.37 to +0.14, +0.37, +0.54 and +0.72.
M2 expected 119 draws and saw 128. Scoreless draws accounted for most of
the gap (25 expected, 33 observed). With 495 draw forecasts in the 20–30%
bin, I have limited evidence about calibration outside that range.

**Sporting KC** averaged a predicted margin of −0.26 in the first 17 games
and −0.27 in the last 17, including venue and opponent. Actual margins
fell from −0.29 to −1.12. Their non-penalty xG margin barely changed.

### Should older matches count less?

For [M3](../notebooks/08_recency.ipynb) I multiply each match's log
likelihood by `2 ** (-days_old / half_life)`. I compare 365, 180 and 90
days with equal weighting, keeping the M2 priors and sampler settings.
This is a generalized Bayesian update. Discounting the match affects
the team estimates, league baseline and home advantage.

I leave weights unnormalized so a break reduces the influence of past
results relative to the priors. After the 125-day offseason, a 180-day
half-life leaves the last regular-season match at 62% weight. Rescaling
weights to sum to the match count would cancel the effect of the break.

**I'm keeping M2.** Both scores got worse as I shortened the half-life
across the same 510 matches in 2025.

| Match weighting | Log loss | Brier score |
| --- | ---: | ---: |
| M2 · Equal | 1.04841 | 0.63008 |
| M3 · 365 days | 1.05546 | 0.63577 |
| M3 · 180 days | 1.06156 | 0.64057 |
| M3 · 90 days | 1.06595 | 0.64403 |

The ratings look too compressed. Over each club's last 17 games, the
standard deviation of pre-match ratings fell from 0.233 goals per match
with M2 to 0.061 with a 90-day half-life. Sporting KC's average neutral
rating moved from −0.24 under M2 to −0.05 under that same weighting.
This suggests the extra shrinkage cost us useful differences between teams.

Sampling diagnostics flagged seven of the 291 M3 fits. Dropping those
dates from all four models left 475 matches and the same log loss ranking.

### Does chance creation add anything beyond scores?

Goals and non-penalty xG traded places across seasons in the
[exploratory analysis](../notebooks/02_exploratory_analysis.ipynb).
For [M4](../notebooks/09_npxg.ipynb) I keep M2's goal target and add two
predictors to each scoring rate. How much npxG does this team create per
match, and how much does its opponent allow?

For every fixture, including training games, I use all earlier dates.
I subtract the league mean and multiply by `n / (n + 5)`, where n is the
club's prior match count. A debutant starts at zero. Five games give the
club and league equal weight. These averages don't adjust for schedule
difficulty. Each club faced 20 of 29 possible opponents in 2025.

Both coefficients have independent Normal(0, 0.3²) priors. For a single
predictor 0.5 above average, the central 90% prior range for the scoring
multiplier is 0.78–1.28. I include both effects in neutral ratings and
compare M4 with M2 on the same 510 fixtures using log loss.

**I'm taking M4 forward.** In 2025, log loss fell from 1.04841 to 1.04432
and Brier score from 0.63008 to 0.62734. The paired log loss difference
was −0.00409 (approximate SE 0.00177, grouped by date). The gain was
modest and showed up in both halves of the season. I'll check whether
it holds up in 2026.

The final pre-match fit put more weight on chance creation (0.48, 90%
credible interval 0.25 to 0.70) than chances allowed (0.33, 0.01 to 0.64),
though the intervals overlap. M4 rated Sporting KC lower even in the first
17 matches, averaging −0.32 goals per match on neutral ground vs. M2's −0.22.

**Sampling check.** The first run flagged 16 of 97 dates. I raised target
acceptance from 0.90 to 0.95 and increased tuning and retained draws from
1,000 to 1,500 each per chain. All fits passed the R-hat and ESS checks.
February 23 and September 22 each had one divergence. Forecast probabilities
changed by 0.06 percentage points on average in absolute terms. Excluding
both dates left 496 matches and a similar log loss difference (−0.00425),
so I kept all 510 matches in the comparison.

### Do any other team stats add enough to justify M4b?

**I'm sticking with M4.** I [screened eight stats](../notebooks/10_feature_screen.ipynb)
one at a time alongside goals and npxG. I fit simple regressions on 2024
to predict goals scored and conceded per match over the last 17 games
from the first 17, then checked them on 30 clubs in 2025.

Progression OBV (passes plus dribbles and carries) improved attacking RMSE
by 0.0014 goals per match but worsened defensive RMSE by 0.0023. Only
transition xG helped both, by 0.0006 in attack and 0.0024 in defense.
Those gains were too small to justify another walk-forward test on this
evidence. I didn't fit M4b. I'll look at chances conceded in transition
when I dig into Sporting KC's defense.

### Do lineup changes explain where M4 misses?

**I tested one lineup adjustment in M5.** Among outfield players with at
least 900 minutes in the same role each year, year-to-year correlations
for total OBV per 90 ranged from 0.54 to 0.69. Defensive action OBV was
close to zero across roles, so I held off on splitting attack and defense.

I [compared each starting XI](../notebooks/11_lineups.ipynb) with the club's
previous ten, using fewer when necessary. I rated both today's and past
starters using only earlier dates, shrinking OBV per 90 toward the position
average with 900 minutes of prior weight. All 1,020 lineups were complete.
San Diego's debut was the only match without a prior XI.

Across 509 matches, the home team's relative lineup advantage had a weak
correlation with actual minus expected home goal difference (0.068).
In the top fifth, home teams beat M4's forecast by 0.31 goals per match
on average. Across the other four fifths the correlation was just 0.002.
The pattern was uneven, so I used a single coefficient without a cutoff.

### Does knowing the starting XI improve forecasts?

**I'm keeping M4 for team ratings and pre-match forecasts.** I [compared
M5 with M4](../notebooks/12_personnel.ipynb) on all 510 matches in 2025,
assuming both XIs were known before kickoff. I used M4 for San Diego's
debut. Log loss fell from 1.04432 to 1.04410. The change was small relative
to its uncertainty (−0.00022, paired SE 0.00196 grouped by date). Brier
scores were nearly identical at 0.62734 and 0.62733.

M5 adds half of γ times the home minus away lineup gap to the home log
scoring rate and subtracts it from the away rate. I use a Normal prior
with mean 0 and SD 0.5 for γ. Missing gaps enter training as zero.
The last pre-match fit put γ at 0.35 (90% credible interval 0.04 to 0.66).
All 97 fits passed the sampling checks with no divergences.

**I'll keep M5 for exploring lineup scenarios.** Using the same M5 draws
with and without the lineup gap, home win probability moved by 1.68
percentage points on average in absolute terms across 509 matches.
For the largest fifth of gaps, that rose to 4.02 points. The log loss
gain over M4 in that group was too uncertain to justify a cutoff.

Against St. Louis City, Sporting KC's win probability went from 40.8%
to 47.8%. Most of the gap came from St. Louis fielding a lower-rated XI
than usual. Against San Jose, the estimate rose from 48.8% to 54.4% and
Sporting KC lost 2–1. These are forecast revisions. They don't tell us
what would have happened if a coach had started a different player.

## December 17, 2026

### What am I taking into 2026?

**I chose M4 before scoring 2026.** I'm keeping the priors, five-match
npxG shrinkage, equal match weights and sampling settings from the final
2025 run. I'll start with all 1,003 matches from 2024–25 and refit each
matchday using only earlier dates. The separate end-of-season ratings
will include the last day's results.

I'll score all 510 regular-season fixtures against M0, the selected Elo
(K = 20, 75% retention, league parameters from 2024) and M2. Elo is my
main benchmark. M2 isolates the contribution of historical npxG.
I'll report mean log loss, paired differences grouped by date,
Brier scores and calibration. I'll also check whether larger pre-match
rating gaps translate into larger goal margins by venue. No tuning on 2026.

As a secondary test, I'll compare the unchanged M5 with M4 on those same
fixtures. M5 assumes the starting XIs are available before kickoff and
uses only earlier dates to rate players. I'll use M4 if a lineup or its
history is missing. I'll also check how much the forecast moves when I
set the lineup gap to zero within the same M5 fit.

### How did the models hold up in 2026?

I [evaluated all five models](../notebooks/13_validation_2026.ipynb)
on 510 matches across 89 dates. These scores include the six refits below.

| Model | Log loss | Brier score |
| --- | ---: | ---: |
| M0 · League frequencies | 1.06568 | 0.64367 |
| M1 · Elo | 1.04946 | 0.63121 |
| M2 · Goals only | 1.05509 | 0.63519 |
| M4 · Historical npxG | 1.04763 | 0.62954 |
| M5 · Confirmed lineups | 1.04257 | 0.62596 |

M4 improved on M2 by 0.00747 in log loss (paired SE 0.00233). The gap
to Elo was small (−0.00184, SE 0.00485). Grouping matches by M4's
pre-match rating gap, actual home goal difference rose across all five
groups from −0.23 to +0.96. M4 still underestimated draws (117 vs. 130).
Most of the shortfall came from draws of 2–2 or higher (40 vs. 58).

M5 improved on M4 by 0.00505 (SE 0.00259). All 510 lineup comparisons
were available. The largest fifth of lineup gaps saw the biggest gain
(0.01410) and moved home win probabilities by 4.47 percentage points on
average in absolute terms. I'll keep M4 for team ratings and use M5
as a matchday update once the starters are known.

**Sampling check.** Four fits had divergences and two had R-hat above
1.01. I refit those six with 3,000 tuning steps and 3,000 retained draws
per chain at 0.99 target acceptance. I kept the model and cutoffs fixed.
All 267 daily fits then passed with zero divergences and a maximum R-hat
of 1.0091. Across the 44 affected fixtures, outcome probabilities moved
by 0.042 percentage points on average in absolute terms (maximum 0.174).
The model ordering held even when I excluded all six dates.

### How do I rank teams after the season?

I use all 1,513 matches for the final snapshot. Each training row still
uses the information available before that match. For today's ratings I
update each club's npxG averages through the final regular-season date.
M4 sets the ranking. I also fit M5 and set the lineup gap to zero for
the same neutral comparison.

I rank clubs by mean expected goal difference. Within each posterior draw
I rank the clubs again, then report the 5th and 95th percentiles of each
club's rank. That gives some context for small gaps in the table. The
2025–26 paths use the ratings saved before each game. Only the closing
snapshot includes the final matchday.

### Where did Sporting KC finish?

Vancouver (+0.63) and Miami (+0.59) led M4. Sporting KC ranked 30th at
−0.66 goals per match (90% credible interval −0.91 to −0.43). Their
middle 90% of ranks ran from 27th to 30th. Both final fits passed the
sampling checks. M5 also put Sporting KC last with a zero lineup gap.

**I'd start with defense.** Against an average opponent, Sporting KC
projected to score 1.37 goals (23rd) and concede 2.03 (30th). That's
0.31 more goals conceded than the next weakest defense, Montréal.
The gap is between posterior means. I'd look at shot volume and chance
quality before recommending a specific change.

Across 30 teams, M4's Spearman rank correlation was 0.76 with 2026
goal difference and 0.65 with points. The [MLS Decision Day panel](https://www.mlssoccer.com/news/power-rankings-where-does-your-team-rank-after-decision-day-2026)
put Sporting KC 29th. It also put New England 6th and LAFC 15th, versus
24th and 3rd in M4. Equal weights over three seasons may be slow to pick
up changes in form. These are descriptive checks. I judge forecasts on
the walk-forward results.

### How do I compare with the betting market?

I use [Football-Data](https://www.football-data.co.uk/usa.php) average
[closing odds](https://www.football-data.co.uk/notes.txt) for home, draw
and away. I match each 2026 regular-season fixture by home and away club,
check the score and allow a one-day date difference. I normalize inverse
odds to sum to one and score those probabilities on the same 510 matches.
The market may have information that was unavailable at our cutoff.

For a league ranking, I regress the log ratio of home to away win
probability on a common home advantage and the difference between club
ratings. This estimates how the market viewed each team across 2026.
It gives me a season average to compare with the final M4 snapshot.
I didn't use odds to train or choose the model.

**The rankings agreed more than the match forecasts.** In the
[benchmark comparison](../notebooks/15_benchmarks.ipynb), M4 and the
market had a rank correlation of 0.92 and picked the same five clubs
at each end of the table. Both put Sporting KC last. For 28 of 30 clubs,
the market rank fell within M4's 90% rank interval. Some intervals were
wide, and the two rankings cover different time periods.

The closing market beat both models on log loss (1.01796 vs. 1.04763
for M4 and 1.04257 for M5) and Brier score (0.60874 vs. 0.62954 and
0.62596). Even with Sporting KC ranked last, our forecasts were optimistic.
Summing three times the win probability plus the draw probability over
their 34 games gave 33.5 expected points for M4, 33.8 for M5 and 29.0
for the market. Sporting KC finished with 26.

### How do I break down Sporting KC's defense?

I compare each club with MLS on the actual schedule. To split the gap in
non-penalty xG conceded, I multiply the difference in shots by the average
of the two xG-per-shot rates. I multiply the difference in quality by the
average of the two shot counts. This shares the interaction equally.

I compare open play, set pieces, transitions and corners separately.
The provider totals don't consistently add to non-penalty xG. I also
check that post-shot xG faced minus goals saved above average matches
official goals conceded after removing penalties and own goals. That
residual alone can't tell me how much responsibility lies with the keeper.

In 2026 Sporting KC [conceded 0.50 more non-penalty xG per game](../notebooks/16_defense.ipynb)
than the MLS average. Shot volume accounted for 0.26 and shot quality for
0.24. In 2024 they ranked third for fewest shots conceded. By 2026 they
ranked 27th. The keepers faced 77.8 post-shot xG and conceded 74 comparable
goals. I'd investigate how opponents got those shots before drawing
conclusions about the keepers.

### What changed during 2026?

Sporting KC's [non-penalty xG difference](../notebooks/17_skc.ipynb)
improved from −1.06 to −0.40 per game between the first and last 17.
At home, npxG conceded fell from 2.21 to 1.49. Away, it barely changed
(1.91 to 1.95). The away improvement came from creating more (0.64 to 1.42).

Transition xG conceded fell from 0.77 to 0.37. I compared each opponent
with its other 2026 games at home or away, excluding meetings with Sporting
KC. The gap above that baseline narrowed from 0.38 to 0.03. Nine of ten
repeat opponents generated less transition xG in the later meeting.

**The recovery started early.** After looking at the timeline, I checked
how much the opening eight games mattered. Sporting KC allowed 1.13
transition xG per game in those eight and 0.46 in games 9–17. The first
4-4-2 start was game 12. They used it 3 times in the first half and 15
in the second. Several regular starters changed too. I can't isolate the
effect of the formation from these matches.
