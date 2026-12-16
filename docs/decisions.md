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

One season at 0.20 still had a team score 30. I'll check extreme scores
again after fitting to the 493 regular-season matches in 2024.

### What would I test next?

1. **Attack and defense.** Home margins averaged +0.32 and +0.28 in 2024 and
   2025, but club-specific home effects showed little persistence. Fit with
   MCMC and check low scores, draws and the spread between strong and weak
   clubs. Elo's draw forecasts ranged only from 19.8% to 24.7%.
2. **Recent form and chances.** Test one change at a time. In the
   [exploratory analysis](../notebooks/02_exploratory_analysis.ipynb), 17
   matches of goal difference tracked the next five better than the latest
   five did. Goals and non-penalty xG traded places across seasons. Check
   whether each addition improves forecasts and whether larger rating gaps
   predict larger future margins after accounting for venue.
3. **Lineups.** Compare the original forecast with a revision after both
   starting lineups are known. Use prior player data only. Fall back to the
   team forecast for incomplete lineups and report coverage. Keep hypothetical
   swaps separate from the forecasts I score.
