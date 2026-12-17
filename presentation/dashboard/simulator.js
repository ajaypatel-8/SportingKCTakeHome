const scenarios = JSON.parse(el("matchups").textContent);
const originals = JSON.parse(el("history-data").textContent);
const reverse = {home:"away", away:"home", neutral:"neutral"};
let venue = "neutral";

function reverseVenue() {
  venue = reverse[venue];
}
for (const button of el("venues").children) {
  button.onclick = () => {
    venue = button.dataset.venue;
    updatePair();
  };
}

function fixture(a,b,site) {
  const direct = scenarios[a.team_id + "-" + b.team_id];
  if (direct) return direct[site];
  const saved = scenarios[b.team_id + "-" + a.team_id][reverse[site]];
  return {
    goals: [...saved.goals].reverse(),
    outcomes: [...saved.outcomes].reverse(),
    grid: saved.grid.map((_,i) => saved.grid.map(row => row[i]))
  };
}

function scoreGrid(a,b,grid) {
  const bins = [0,1,2,3,4,"5+"];
  const peak = Math.max(...grid.flat());
  const scores = [];
  el("score-grid").innerHTML = `<table>
    <caption>Rows · ${a.team_name} &nbsp; / &nbsp; Columns · ${b.team_name}</caption>
    <thead><tr><th>Goals</th>${bins.map(n => `<th scope="col">${n}</th>`).join("")}</tr></thead>
    <tbody>${grid.map((row,i) => `<tr><th scope="row">${bins[i]}</th>
      ${row.map((p,j) => {
        if (i < 5 && j < 5) scores.push({p,score:i+"–"+j});
        const shade = p/peak;
        return `<td style="background:rgba(0,47,101,${.035 + .965*shade});color:${shade > .58 ? "white" : "var(--ink)"}"
          title="${a.team_name} ${bins[i]} – ${bins[j]} ${b.team_name}">${probability(p)}</td>`;
      }).join("")}</tr>`).join("")}</tbody></table>`;
  scores.sort((x,y) => y.p-x.p);
  el("top-scores").textContent = "Most likely scores (0–4 goals each), " + a.team_name + " first · " +
    scores.slice(0,3).map(s => s.score + " (" + probability(s.p) + ")").join("  ·  ");
}

function replay(a,b) {
  const games = originals.filter(g =>
    (g.home_team_id === a.team_id && g.away_team_id === b.team_id) ||
    (g.home_team_id === b.team_id && g.away_team_id === a.team_id));
  if (!games.length) {
    el("replays").textContent = "These clubs did not meet in the 2026 regular season.";
    return;
  }
  el("replays").innerHTML = games.map(g => {
    const [home,away] = a.team_id === g.home_team_id ? [a,b] : [b,a];
    const rows = [["Before lineups · M4", "p_", "_m4"]];
    if (!g.fallback) rows.push(["Usual lineups · M5","usual_p_",""], ["Recorded starters · M5","p_","_m5"]);
    return `<div class="replay"><table>
      <caption>${shortDate(g.match_date)} · ${home.team_name} ${g.goals_for}–${g.goals_against} ${away.team_name}</caption>
      <thead><tr><th>Forecast</th><th>${home.team_name} win</th><th>Draw</th><th>${away.team_name} win</th></tr></thead>
      <tbody>${rows.map(([label,prefix,suffix]) => `<tr><th scope="row">${label}</th>
        ${["home","draw","away"].map(side => `<td>${probability(g[prefix+side+suffix])}</td>`).join("")}</tr>`).join("")}
      </tbody></table>${g.fallback ? "<p>Insufficient lineup data. M4 was used.</p>" : ""}</div>`;
  }).join("");
}

function simulate(a,b) {
  const buttons = el("venues").children;
  buttons[0].textContent = a.team_name + " home";
  buttons[2].textContent = b.team_name + " home";
  for (const button of buttons) button.setAttribute("aria-pressed",button.dataset.venue === venue);
  const {goals,outcomes,grid} = fixture(a,b,venue);
  const [win,draw,loss] = outcomes;
  const metrics = [
    ["Projected goals", ...goals.map(g => g.toFixed(2))],
    ["Expected points", (3*win+draw).toFixed(2), (3*loss+draw).toFixed(2)]
  ];
  el("forecast").innerHTML = `<div class="outcomes">
    ${[a.team_name+" win","Draw",b.team_name+" win"].map((name,i) =>
      `<div><b>${probability(outcomes[i])}</b>${name}</div>`).join("")}
    </div><div class="prob-bar" aria-hidden="true">
      ${outcomes.map(p => `<span style="width:${100*p}%"></span>`).join("")}
    </div><div class="pair-row"><span></span><strong></strong><strong></strong></div>
    ${metrics.map(([name,l,r]) => `<div class="pair-row"><span>${name}</span><b>${l}</b><b>${r}</b></div>`).join("")}`;
  const names = el("forecast").querySelectorAll("strong");
  clubLabel(names[0],a);
  clubLabel(names[1],b);
  const swing = 100*(fixture(a,b,"home").outcomes[0] - fixture(a,b,"away").outcomes[0]);
  el("venue-impact").textContent = a.team_name + " gains " + swing.toFixed(1) +
    " percentage points in win probability at home compared with playing away.";
  el("strength-context").textContent = "For comparison, the probability that " + a.team_name +
    " is the stronger club is " + probability(a.comparisons[b.team_id][0][3]) + ".";
  scoreGrid(a,b,grid);
  replay(a,b);
}
