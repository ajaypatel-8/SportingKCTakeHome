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
  four low scorelines. I'll check 0–0, 1–0, 0–1 and 1–1 after accounting
  for team strength before deciding whether MLS needs that adjustment.
- [Ridall, Titman & Pettitt (2025)](https://doi.org/10.1093/jrsssc/qlae075)
  let attack and defense evolve over time. I'd compare that approach with
  simply giving older matches less weight.

## What might results miss?

[Mead, O’Hare & McMenemy (2023)](https://doi.org/10.1371/journal.pone.0282295)
found that expected goals often predicted future performance better than
goals or shots. In MLS, I want to see what historical chance quality adds
once I know the scores, opponents and venues.

[Arntzen & Hvattum (2021)](https://www.statmod.org/smij/Vol21/Iss5/Arntzen/Abstract.html)
improved forecasts by combining team and starter ratings. Their
[player ratings](https://www.statmod.org/smij/Vol21/Iss5/Arntzen/Supplement.pdf)
use goal differences while the same players are on the field.

[Górecki, Grzelak & Dyczkowski (2026)](https://doi.org/10.1016/j.eswa.2026.131862)
compare xG and On-Ball Value (OBV) in a Bayesian team model. I'd test
whether the confirmed starters add information beyond a club's usual lineup.
[StatsBomb's OBV](https://blogarchive.statsbomb.com/news/introducing-on-ball-value-obv/)
misses off-ball runs, so it only captures part of a player's contribution.
