const profiles = JSON.parse(el("profiles").textContent);
const analysisClub = el("analysis-club");
for (const option of el("club").options) analysisClub.add(option.cloneNode(true));
analysisClub.onchange = () => {
  selectClub(clubs.find(c => c.team_id === +analysisClub.value));
  showAnalysis();
};
el("period").onchange = showAnalysis;

const profileMetrics = [
  ["npxg_for", "npxG created"],
  ["np_shots", "Shots taken"],
  ["quality_for", "npxG per shot taken", 3],
  ["npxg_against", "npxG conceded"],
  ["shots", "Shots faced"],
  ["quality", "npxG per shot faced", 3],
  ["transition", "Transition xG conceded"],
  ["set_piece", "Set-piece xG conceded"],
  ["gsaa", "Goals saved above expected"]
];

function showAnalysis() {
  const club = focusClub;
  analysisClub.value = club.team_id;
  const period = el("period").value;
  const row = profiles.find(p => p.team_id === club.team_id && p.period === period);
  clubLabel(el("analysis-name"), club);
  el("analysis-rating").textContent = "Season-end rating " + signed(club.strength) +
    " goals per match · Overall #" + club.rank + " · Attack #" + club.attack_rank +
    " · Defense #" + club.defense_rank;
  el("sample-info").textContent = row.matches + " matches per club · Per match unless shown per shot";
  el("profile-rows").innerHTML = profileMetrics.map(([key,label,places=2]) => {
    const pct = row[key+"_pct"];
    const format = value => key === "gsaa" ? signed(value) : value.toFixed(places);
    return `<tr><th scope="row">${label}</th>
      <td>${format(row[key])}</td><td>${format(row["mls_"+key])}</td>
      <td><div class="pct"><span><i style="left:${pct}%"></i></span>${Math.round(pct)}</div></td>
    </tr>`;
  }).join("");
  const parts = [
    ["Shot volume",row.attack_volume,row.volume],
    ["Chance quality",row.attack_quality_gap,row.quality_gap],
    ["Total gap",row.attack_gap,row.gap]
  ];
  const scale = 47 / Math.max(.1, ...parts.flatMap(([,a,d]) => [Math.abs(a), Math.abs(d)]));
  function component(value,better) {
    const color = Math.abs(value)<.005 ? "" : better ? "gain" : "decline";
    return `<span class="split-axis"><i style="left:${50+Math.min(0,value)*scale}%;width:${Math.abs(value)*scale}%"></i></span>
      <b class="${color}">${signed(value)}</b>`;
  }
  el("breakdown").innerHTML = `<div><span></span><strong>Created</strong><strong>Conceded</strong></div>` +
    parts.map(([label,a,d]) => `<div><span>${label}</span>${component(a,a>0)}${component(d,d<0)}</div>`).join("");
  el("stopping").innerHTML = `
    <span>PSxG faced<b>${(row.psxg*row.matches).toFixed(1)}</b></span>
    <span>Goals allowed<b>${Math.round(row.np_goals*row.matches)}</b></span>
    <span>Goals saved above expected<b>${signed(row.gsaa*row.matches)}</b></span>`;
  el("kc-review").hidden = club.team_id !== 637;
  prepareReview(club, period);
}

const reviewData = JSON.parse(el("review-data").textContent);
const byId = new Map(clubs.map(c => [c.team_id, c]));
const metricPicker = el("trend-metric");
const reviewPeriod = el("review-period"), reviewVenue = el("review-venue"), shape = el("review-shape");
let seasonGames = [];

function inPeriod(g, period) {
  return period === "Full season" || (period === "First 17" ? g.game <= 17 : g.game > 17);
}

function mean(games, key) {
  return games.reduce((total,g) => total + g[key], 0) / games.length;
}

function prepareReview(club, period) {
  seasonGames = reviewData.filter(g => g.team_id === club.team_id);
  shape.replaceChildren(new Option("All formations",""));
  for (const name of [...new Set(seasonGames.map(g => g.formation))].sort()) shape.add(new Option(name,name));
  reviewPeriod.value = period;
  reviewVenue.value = "";
  setVideo(false);
  seasonTrend();
  renderGames();
}

function seasonTrend() {
  const period = el("period").value;
  const games = seasonGames.filter(g => inPeriod(g,period));
  const key = metricPicker.value, rating = key === "rating";
  const metric = metricPicker.selectedOptions[0].textContent;
  const baseline = rating ? 0 : mean(reviewData.filter(g => inPeriod(g,period)),key);
  const fmt = n => ["goal_diff","npxg_diff","rating"].includes(key) ? signed(n) : n.toFixed(2);
  const lineKey = rating ? key : key+"_5";
  const values = games.flatMap(g => [g[key],g[lineKey]]).filter(v => v !== null);
  const lo = Math.min(...values,baseline,0), hi = Math.max(...values,baseline,0);
  const pad = Math.max(.04,(hi-lo)*.07);
  const x = i => 60 + 880*i/(games.length-1);
  const y = n => 12 + 164*(hi+pad-n)/(hi-lo+2*pad);
  const line = games.map((g,i) => g[lineKey] === null ? "" : x(i)+","+y(g[lineKey])).join(" ");
  el("trend-sample").textContent = period + " · " + metric + (rating ? " (goals per match)" : " per match") + " · " +
    (rating ? "Estimated before kickoff" : "Trailing averages include the current game and four preceding games.");
  el("trend-legend").innerHTML = (rating ? "" : "<span>● Match</span>") +
    `<span>━ ${rating ? "Pre-match rating" : "Five-match average"}</span><span>┄ ${rating ? "Average opponent" : "MLS average"} ${fmt(baseline)}</span>`;
  el("season-chart").innerHTML = `<svg viewBox="0 0 990 210" role="group" aria-label="${metric} by match">
    ${[lo,(lo+hi)/2,hi].map(v => `
      <line x1="60" x2="940" y1="${y(v)}" y2="${y(v)}"/>
      <text x="49" y="${y(v)+4}" text-anchor="end">${fmt(v)}</text>`).join("")}
    <line class="mean" x1="60" x2="940" y1="${y(baseline)}" y2="${y(baseline)}"/>
    <polyline points="${line}" fill="none" stroke="var(--ink)" stroke-width="2.5"/>
    ${games.map((g,i) => {
      const prev = seasonGames[g.game-2];
      const changed = prev && prev.formation !== g.formation && ![g.formation,prev.formation].includes("Unknown");
      const pos = `translate(${x(i)} ${y(g[key])})`;
      const tick = i % (games.length===34 ? 5 : 4) === 0 || i===games.length-1;
      return `<g transform="${pos}">
        ${changed ? '<path d="M0 -6L6 0L0 6L-6 0Z" fill="#227f89"/>' : '<circle r="3.8" fill="#7399bd"/>'}
        </g>${tick ? `<text x="${x(i)}" y="201" text-anchor="middle">${shortDate(g.match_date)}</text>` : ""}`;
    }).join("")}
    </svg>`;
  const svg = el("season-chart").firstElementChild;
  games.forEach((g,i) => {
    const target = document.createElementNS(svg.namespaceURI,"rect");
    const width = x(1)-x(0);
    target.setAttribute("x",x(i)-width/2);
    target.setAttribute("width",width);
    target.setAttribute("height",180);
    target.setAttribute("tabindex",0);
    const info = [shortDate(g.match_date),g.side === "home" ? "Home" : "Away",
      byId.get(g.opponent_team_id).team_name, g.goals_for+"–"+g.goals_against, g.formation,
      metric+" "+fmt(g[key])];
    if (!rating && g[lineKey] !== null) info.push("Last five "+fmt(g[lineKey]));
    target.setAttribute("aria-label",info.join(", "));
    const highlight = () => {
      svg.querySelector(".active")?.classList.remove("active");
      target.classList.add("active");
      el("game-detail").textContent = info.join(" · ");
    };
    target.onpointerenter = target.onfocus = target.onclick = highlight;
    svg.append(target);
    if (i===games.length-1) highlight();
  });
}
metricPicker.onchange = seasonTrend;

function renderGames() {
  const video = el("video-games").getAttribute("aria-pressed") === "true";
  const games = seasonGames.filter(g => inPeriod(g,reviewPeriod.value) &&
    (!reviewVenue.value || reviewVenue.value===g.side) && (!shape.value || shape.value===g.formation) &&
    (!video || [14862,612].includes(g.opponent_team_id)));
  el("review-count").textContent = games.length ? games.length + (games.length===1 ? " match" : " matches") +
    " · npxG conceded per match " + mean(games,"npxg_against").toFixed(2) +
    " · Opponents’ usual " + mean(games,"usual_npxg").toFixed(2) +
    " · Transition xG conceded per match " + mean(games,"transition").toFixed(2) :
    "No matches fit these filters. Reset to show the full season.";
  const body = el("review-games");
  body.replaceChildren();
  for (const g of games) {
    const row = body.insertRow();
    row.insertCell().textContent = shortDate(g.match_date);
    const opponent = document.createElement("span");
    clubLabel(opponent,byId.get(g.opponent_team_id));
    row.insertCell().append(opponent);
    const result = (g.goal_diff>0 ? "W " : g.goal_diff<0 ? "L " : "D ") + g.goals_for+"–"+g.goals_against;
    const gap = g.npxg_against-g.usual_npxg;
    for (const value of [g.side==="home" ? "Home":"Away",g.formation,result,g.npxg_for.toFixed(2),
      g.npxg_against.toFixed(2),g.usual_npxg.toFixed(2),signed(gap),g.transition.toFixed(2)]) {
      row.insertCell().textContent = value;
    }
    if (Math.abs(gap)>=.005) row.cells[8].className = gap>0 ? "decline" : "gain";
  }
}
function setVideo(active) {
  el("video-games").setAttribute("aria-pressed",active);
  el("video-games").textContent = active ? "Show all matches" : "Show four matches";
}
function resetReview(video=false) {
  reviewPeriod.value = "Full season";
  reviewVenue.value = shape.value = "";
  setVideo(video);
  renderGames();
}
el("reset-review").onclick = () => resetReview();
el("video-games").onclick = () => resetReview(el("video-games").getAttribute("aria-pressed") !== "true");
for (const control of [reviewPeriod,reviewVenue,shape]) {
  control.onchange = () => { setVideo(false); renderGames(); };
}
