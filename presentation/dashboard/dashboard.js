const el = id => document.getElementById(id);
const clubs = JSON.parse(el("data").textContent);
const market = "market_rank" in clubs[0];
let focusClub = clubs.find(c => c.team_id === 637) || clubs[0];
const signed = n => (Math.abs(n) < .005 ? "0.00" : (n > 0 ? "+" : "−") + Math.abs(n).toFixed(2));
function changeLabel(value) {
  const label = signed(value);
  if (label === "0.00") return label;
  return `<span class="${value > 0 ? "gain" : "decline"}">${label}</span>`;
}
const interval = c => signed(c.p05) + " to " + signed(c.p95);
const shortDate = day => new Date(day + "T00:00:00").toLocaleDateString("en-US",
  {month:"short", day:"numeric"});
function clubLabel(target, c) {
  const crest = new Image();
  crest.src = c.crest;
  crest.alt = "";
  target.replaceChildren(crest, c.team_name);
}
const date = clubs[0].through;
el("date").dateTime = date;
el("date").textContent = new Date(date + "T00:00:00").toLocaleDateString("en-US",
  {month:"short", day:"numeric", year:"numeric"});
el("benchmark").hidden = !market;
el("sources").textContent = "M4 · StatsBomb" + (market ? " / Football-Data.co.uk" : "");
for (const c of [...clubs].sort((a,b) => a.team_name.localeCompare(b.team_name))) {
  el("club").add(new Option(c.team_name, c.team_id));
}
el("club").onchange = e => selectClub(clubs.find(c => c.team_id === +e.target.value));

const columns = [
  ["rank","#","League rank by estimated strength. Rank 1 is strongest."],
  ["team_name","Club","Select a club in the table to see its profile."],
  ["strength","Rating","Expected goal difference per match against an average MLS club on neutral ground. The line shows the 90% credible interval."],
  ["change","Change","Final rating minus the rating before the club’s 18th match on the date shown. Positive means improvement."],
  ["goals_for","Attack","Projected goals scored per match against an average MLS club on neutral ground. Higher is better."],
  ["goals_against","Defense","Projected goals conceded per match against an average MLS club on neutral ground. Lower is better."]
];
if (market) columns.push(
  ["market_rank","Market #","Strength rank estimated from closing betting odds across the full regular season. Rank 1 is strongest."],
  ["points","Pts","Actual regular-season points. A win earns three points and a draw earns one."]
);
let sortKey = "strength", direction = -1;
const extent = Math.max(...clubs.flatMap(c => [Math.abs(c.p05), Math.abs(c.p95)]));
const limit = Math.max(1, Math.ceil(extent * 2) / 2);
const position = n => 50 + 50 * n / limit;

function buildRow(c) {
  const row = document.createElement("tr");
  const width = position(c.p95) - position(c.p05);
  const dot = 100 * (position(c.strength) - position(c.p05)) / width;
  row.innerHTML = `<td>${c.rank}</td><td><button></button></td>
    <td title="90% credible interval: ${interval(c)} goals per match"><div class="rating-cell">
      <span class="track"><span class="bar" style="left:${position(c.p05)}%;width:${width}%">
        <i style="left:${dot}%"></i></span></span>${signed(c.strength)}</div></td>
    <td><time>${shortDate(c.dates[17])}</time>${changeLabel(c.change)}</td><td>${c.goals_for.toFixed(2)}</td>
    <td>${c.goals_against.toFixed(2)}</td>` +
    (market ? `<td>${c.market_rank}</td><td>${c.points}</td>` : "");
  clubLabel(row.querySelector("button"), c);
  row.onclick = () => selectClub(c);
  return row;
}
const rows = new Map(clubs.map(c => [c, buildRow(c)]));
function sortTable() {
  for (const [i,[key,label]] of columns.entries()) {
    const th = el("columns").children[i];
    th.removeAttribute("aria-sort");
    const button = th.querySelector("button");
    button.textContent = label;
    if (key === sortKey) {
      th.setAttribute("aria-sort", direction === 1 ? "ascending" : "descending");
      button.textContent += direction === 1 ? " ↑" : " ↓";
    }
  }
  const ordered = [...clubs].sort((a,b) => direction * (sortKey === "team_name"
    ? a.team_name.localeCompare(b.team_name) : a[sortKey] - b[sortKey]));
  el("rows").replaceChildren(...ordered.map(c => rows.get(c)));
  el("rows").closest(".scroll").scrollTop = 0;
}
for (const [key,,description] of columns) {
  const button = document.createElement("button");
  button.setAttribute("aria-description", description);
  button.onclick = () => {
    direction = sortKey === key ? -direction :
      (["strength","change","goals_for","points"].includes(key) ? -1 : 1);
    sortKey = key;
    sortTable();
  };
  const th = document.createElement("th");
  th.title = description;
  if (key === "strength") {
    const header = document.createElement("div");
    header.className = "rating-cell";
    const scale = document.createElement("span");
    scale.className = "scale";
    scale.setAttribute("aria-hidden", "true");
    for (const n of [-limit, -limit/2, 0, limit/2, limit]) {
      const tick = document.createElement("span");
      tick.style.left = position(n) + "%";
      tick.textContent = n === 0 ? "0" : (n > 0 ? "+" : "−") + Math.abs(n).toFixed(limit % 1 ? 2 : 1);
      scale.append(tick);
    }
    header.append(scale, button);
    th.append(header);
  } else {
    th.append(button);
  }
  el("columns").append(th);
}

function trend(c) {
  const values = [...c.history, c.strength];
  const low = Math.floor((Math.min(...values) - .03) * 5) / 5;
  const high = Math.ceil((Math.max(...values) + .03) * 5) / 5;
  const y = n => 10 + 94 * (high - n) / (high - low);
  const days = [...c.dates, c.through];
  // Place the closing update at day's end, after any pre-match estimate on the same date.
  const times = days.map(day => Date.parse(day) / 86400000);
  times[times.length - 1] += 1;
  const xs = times.map(t => 47 + 340 * (t - times[0]) / (times.at(-1) - times[0]));
  const points = values.map((v,i) => xs[i] + "," + y(v)).join(" ");
  el("trend").innerHTML = `<svg viewBox="0 0 410 132" role="img"
    aria-label="Rating started at ${signed(values[0])} and finished at ${signed(c.strength)}">
    ${[low,(low+high)/2,high].map(n => `
      <line x1="47" x2="387" y1="${y(n)}" y2="${y(n)}"/>
      <text x="40" y="${y(n)+4}" text-anchor="end">${signed(n)}</text>`).join("")}
    <line class="mean" x1="${xs[17]}" x2="${xs[17]}" y1="10" y2="104"/>
    <polyline points="${points}" fill="none" stroke="#002f65" stroke-width="2.5"/>
    <circle cx="387" cy="${y(c.strength)}" r="4" fill="#056593" style="cursor:default"/>
    <text x="47" y="125">${shortDate(days[0])}</text>
    <text x="${xs[17]}" y="125" text-anchor="middle">${shortDate(days[17])}</text>
    <text x="387" y="125" text-anchor="end">${shortDate(c.through)}</text>
    ${values.map((v,i) => {
      const left = i ? (xs[i-1] + xs[i])/2 : 42;
      const right = i === values.length-1 ? 395 : (xs[i] + xs[i+1])/2;
      const label = i === values.length-1 ? "closing" : "pre-match";
      return `<rect x="${left}" width="${right-left}" height="110" fill="transparent">
        <title>${shortDate(days[i])} · ${label} · ${signed(v)} goals per match</title></rect>`;
    }).join("")}</svg>`;
}

function describe(c) {
  el("readout").textContent = c.team_name + " · " + c.goals_for.toFixed(2) +
    " scored / " + c.goals_against.toFixed(2) + " conceded";
}

function scatter() {
  // Both axes use the same goal scale. Fewer conceded is higher on the page.
  const x = n => 56 + (n - 1) * 250;
  const y = n => 14 + (n - 1.2) * 235;
  const mean = key => clubs.reduce((s,c) => s + c[key], 0) / clubs.length;
  const mx = x(mean("goals_for")), my = y(mean("goals_against"));
  el("plot").innerHTML = `<svg viewBox="0 0 410 288" role="img"
    aria-label="Projected goals scored and conceded for every club. Select a club from the table for details.">
    ${[1.2,1.4,1.6,1.8,2].map(n => `
      <line x1="56" x2="381" y1="${y(n)}" y2="${y(n)}"/>
      <text x="49" y="${y(n)+4}" text-anchor="end">${n.toFixed(1)}</text>`).join("")}
    ${[1,1.2,1.4,1.6,1.8,2,2.2].map(n => `
      <text x="${x(n)}" y="247" text-anchor="middle">${n.toFixed(1)}</text>`).join("")}
    <line class="mean" x1="56" x2="381" y1="${my}" y2="${my}"/>
    <line class="mean" x1="${mx}" x2="${mx}" y1="14" y2="226"/>
    <text transform="translate(14 120) rotate(-90)" text-anchor="middle">Fewer conceded →</text>
    <text x="218" y="274" text-anchor="middle">More scored →</text></svg>`;
  const svg = el("plot").firstChild;
  for (const c of [...clubs.filter(c => c !== focusClub), focusClub]) {
    const point = document.createElementNS(svg.namespaceURI,"circle");
    const active = c === focusClub;
    point.setAttribute("cx",x(c.goals_for));
    point.setAttribute("cy",y(c.goals_against));
    point.setAttribute("r",active ? 8 : 5.5);
    point.setAttribute("fill",active ? "#002f65" : "#91b0d5");
    point.setAttribute("stroke","white");
    point.onmouseenter = () => describe(c);
    point.onmouseleave = () => describe(focusClub);
    point.onclick = () => selectClub(c);
    svg.append(point);
  }
  describe(focusClub);
}

function selectClub(c) {
  focusClub = c;
  el("club").value = c.team_id;
  for (const [club,row] of rows) {
    row.classList.toggle("selected", club === c);
    row.querySelector("button").setAttribute("aria-pressed", club === c);
  }
  el("profile").innerHTML = `<h2></h2>
    <p>Ranked #${c.rank} of ${clubs.length} · 90% rank range ${c.rank_p05}–${c.rank_p95}</p>
    <p class="units">Projected goals per match vs. an average MLS club</p>
    <div class="stats">
      <div>Rating (GD)<b>${signed(c.strength)}</b>${changeLabel(c.change)} since ${shortDate(c.dates[17])}</div>
      <div>Scored<b>${c.goals_for.toFixed(2)}</b>Attack #${c.attack_rank}</div>
      <div>Conceded<b>${c.goals_against.toFixed(2)}</b>Defense #${c.defense_rank}</div>
    </div><p>90% credible interval &nbsp; ${interval(c)} goals per match</p>`;
  clubLabel(el("profile").querySelector("h2"), c);
  trend(c);
  scatter();
}
sortTable();
selectClub(focusClub);

// Fragment links work offline and keep the browser's Back and Forward buttons useful.
const links = [...document.querySelectorAll("nav a")];
function showPage() {
  const active = links.find(link => link.hash === location.hash) || links[0];
  const name = active.hash.slice(1);
  for (const link of links) link.removeAttribute("aria-current");
  active.setAttribute("aria-current", "page");
  for (const page of document.querySelectorAll("[data-page]")) {
    page.hidden = page.dataset.page !== name;
  }
  el("preview").hidden = name !== "performance";
  if (name === "analysis") showAnalysis();
  if (name === "comparison" || name === "simulator") {
    el("second-label").textContent = name === "simulator" ? "Opponent" : "Compare with";
    document.querySelector(`[data-page="${name}"] .intro`).append(el("pair-controls"));
    updatePair();
  }
  document.title = active.textContent + " · Sporting Kansas City";
  active.scrollIntoView({block:"nearest", inline:"nearest"});
}
window.addEventListener("hashchange", showPage);
