# Research notes

## How should the rating work?

- [Szczecinski & Djebbi (2020)](https://doi.org/10.1515/jqas-2019-0102)
  explain why Elo's expected score leaves the draw probability unresolved.
  I used Elo-Davidson to forecast all three outcomes.
- [Baio & Blangiardo (2010)](https://doi.org/10.1080/02664760802684177)
  estimate attack and defense hierarchically. Borrowing information from
  the league helps with new clubs. I'd check how much it pulls the strongest
  and weakest teams toward average.
- [Dixon & Coles (1997)](https://doi.org/10.1111/1467-9876.00065) adjust
  four low scorelines. I checked those scores. Most of the 2026 draw
  shortfall came from 2–2 or higher, outside that adjustment.
- [Ridall, Titman & Pettitt (2025)](https://doi.org/10.1093/jrsssc/qlae075)
  let attack and defense evolve over time. That's worth testing next.
  Simply giving older matches less weight hurt all three M3 forecasts in 2025.

## What might results miss?

[Mead, O’Hare & McMenemy (2023)](https://doi.org/10.1371/journal.pone.0282295)
found that expected goals often predicted future performance better than
goals or shots. Adding historical non-penalty xG to scores, opponents
and venues improved log loss in both 2025 and 2026.

[Arntzen & Hvattum (2021)](https://www.statmod.org/smij/Vol21/Iss5/Arntzen/Abstract.html)
improved forecasts by combining team and starter ratings. Their
[player ratings](https://www.statmod.org/smij/Vol21/Iss5/Arntzen/Supplement.pdf)
use goal differences while the same players are on the field.

[Górecki, Grzelak & Dyczkowski (2026)](https://doi.org/10.1016/j.eswa.2026.131862)
compare xG and On-Ball Value (OBV) in a Bayesian team model. I used past
OBV to compare the starting XI with each club's usual starters.
[StatsBomb's OBV](https://blogarchive.statsbomb.com/news/introducing-on-ball-value-obv/)
misses off-ball runs, so it only captures part of a player's contribution.
