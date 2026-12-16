# What should inform an MLS team rating?

Estimate attack and defense on a common schedule, then test whether historical
chances and confirmed starters improve forecasts for Sporting KC and its opponents.

## Estimating strength

[Szczecinski & Djebbi (2020)](https://doi.org/10.1515/jqas-2019-0102)
extend Elo with a draw parameter. A team's expected score combines its win
probability with half its draw probability. Several outcome distributions
can give the same score. The Davidson model supplies all three probabilities
for log loss and allows draws to become less likely as the rating gap grows.

[Baio & Blangiardo (2010)](https://doi.org/10.1080/02664760802684177) estimate
attack and defense hierarchically. Teams with little evidence borrow information
from the league. That helps with expansion teams, but can pull unusually strong
or weak teams too close to average. Check whether simulated seasons reproduce
the spread in team goal differences.

[Dixon & Coles (1997)](https://doi.org/10.1111/1467-9876.00065) adjust the
probabilities of 0–0, 1–0, 0–1 and 1–1 results and give recent matches more
weight. Check those four scorelines against the initial Poisson forecasts
before adding a correction.

[Ridall, Titman & Pettitt (2025)](https://doi.org/10.1093/jrsssc/qlae075)
update attacking and defensive strength as matches arrive. Their Premier League
results motivate comparing a dynamic model with a simpler model that discounts
older matches. A five-game losing streak alone tells us little about how quickly
to revise a rating.

## Do chances and personnel improve forecasts?

[Mead, O’Hare & McMenemy (2023)](https://doi.org/10.1371/journal.pone.0282295)
found that expected goals (xG) often predicted future performance better than
goals or shots. Their classifiers never selected a draw as the most likely
result. For MLS, evaluate the probabilities assigned to all three outcomes
when adding historical non-penalty xG created and conceded.

[Arntzen & Hvattum (2021)](https://www.statmod.org/smij/Vol21/Iss5/Arntzen/Abstract.html)
found that combining team Elo and starter ratings improved forecasts over either
alone. Their [player ratings](https://www.statmod.org/smij/Vol21/Iss5/Arntzen/Supplement.pdf)
used goal differences during periods with unchanged personnel, adjusting for
teammates and opponents.

[Górecki, Grzelak & Dyczkowski (2026)](https://doi.org/10.1016/j.eswa.2026.131862)
compare measures including xG and OBV in a Bayesian team strength model for
the Polish league. For MLS, separate the value of historical team performance
from the extra information available when the starting lineups arrive.

Our personnel candidate is the difference between the confirmed starters and the
team’s usual selections, rated using prior matches. [StatsBomb’s On-Ball Value](https://blogarchive.statsbomb.com/news/introducing-on-ball-value-obv/)
measures actions on the ball and misses contributions such as off-ball runs.
Whether this measure adds predictive value in MLS remains open. A forecast
change under an alternative lineup cannot establish the causal effect of a swap.
