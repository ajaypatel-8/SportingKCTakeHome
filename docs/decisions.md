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

### What would I test next?

1. **2025 validation.** Keep M2 unchanged for daily walk-forward forecasts.
   Compare with Elo on the same 510 matches and see if the low-score
   pattern persists before adjusting the model.
2. **Recent form and chances.** Test one change at a time. In the
   [exploratory analysis](../notebooks/02_exploratory_analysis.ipynb), 17
   matches of goal difference tracked the next five better than the latest
   five did. Goals and non-penalty xG traded places across seasons.
3. **Lineups.** Compare the original forecast with a revision after both
   starting lineups are known. Use prior player data only. Fall back to the
   team forecast for incomplete lineups and report coverage. Keep hypothetical
   swaps separate from the forecasts I score.
