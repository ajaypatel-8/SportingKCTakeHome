// Share the first club with the league overview. Keep the second club when possible.
const first = el("first"), second = el("second");
for (const picker of [first, second]) {
  for (const option of el("club").options) picker.add(option.cloneNode(true));
}
second.value = "14862"; // St. Louis City

function probability(p) {
  if (p < .001) return "<0.1%";
  if (p > .999) return ">99.9%";
  return (100 * p).toFixed(1) + "%";
}

function compareHistory(a, b) {
  const key = el("pair-key");
  key.replaceChildren();
  const series = [a,b].map(c => {
    const label = document.createElement("span");
    label.textContent = c.team_name;
    key.append(label);
    const days = c.dates.map(day => Date.parse(day) / 86400000);
    days.push(Date.parse(c.through) / 86400000 + 1);
    return {days, values:[...c.history, c.strength]};
  });
  const start = Math.min(...series.map(s => s.days[0]));
  const end = series[0].days.at(-1);
  const values = [0, ...series.flatMap(s => s.values)];
  const min = Math.floor((Math.min(...values) - .03) * 5) / 5;
  const max = Math.ceil((Math.max(...values) + .03) * 5) / 5;
  const x = day => 54 + 820 * (day - start) / (end - start);
  const y = value => 12 + 146 * (max - value) / (max - min);
  const ticks = [0, .2, .4, .6, .8, 1].map(t => Math.round(start + t * (end - 1 - start)));
  const grid = [min, 0, max];
  const middle = (min + max) / 2;
  if (Math.abs(y(middle) - y(0)) > 20) grid.push(middle);
  el("pair-trend").innerHTML = `<svg viewBox="0 0 910 190" role="img" aria-label="Club ratings over time">
    ${grid.map(n => `
      <line class="${n === 0 ? "mean" : ""}" x1="54" x2="874" y1="${y(n)}" y2="${y(n)}"/>
      <text x="46" y="${y(n)+4}" text-anchor="end">${signed(n)}</text>`).join("")}
    ${ticks.map(day => `<text x="${x(day)}" y="181" text-anchor="middle">${shortDate(
      new Date(day * 86400000).toISOString().slice(0,10))}</text>`).join("")}
    ${series.map(({days,values},i) => `
      <polyline fill="none" stroke-width="2.5" class="series-${i}"
        points="${days.map((day,j) => x(day) + "," + y(values[j])).join(" ")}"/>`).join("")}
    </svg>`;
  // Only report saved estimates. The clubs can play on different days.
  const svg = el("pair-trend").firstElementChild;
  const dates = [...new Set(series.flatMap(s => s.days))].sort((a,b) => a-b);
  dates.forEach((day,i) => {
    const left = i ? x((dates[i-1]+day)/2) : 48;
    const right = day === end ? 883 : x((day+dates[i+1])/2);
    const zone = document.createElementNS(svg.namespaceURI, "rect");
    zone.setAttribute("x", left);
    zone.setAttribute("width", right-left);
    zone.setAttribute("height", 162);
    zone.setAttribute("fill", "transparent");
    const title = document.createElementNS(svg.namespaceURI, "title");
    const closing = day === end;
    const date = new Date((closing ? end-1 : day)*86400000).toISOString().slice(0,10);
    const lines = [shortDate(date) + (closing ? " · Final rating" : " · Pre-match")];
    series.forEach((s,j) => {
      const index = s.days.indexOf(day);
      if (index >= 0) lines.push([a,b][j].team_name + "  " + signed(s.values[index]) + " goals per match");
    });
    title.textContent = lines.join("\n");
    zone.append(title);
    svg.append(zone);
  });
}

function updatePair() {
  const a = focusClub;
  first.value = a.team_id;
  if (+second.value === a.team_id) second.value = clubs.find(c => c !== a).team_id;
  for (const opt of second.options) opt.disabled = +opt.value === a.team_id;
  const b = clubs.find(c => c.team_id === +second.value);
  if (location.hash === "#simulator") return simulate(a,b);
  const gaps = a.comparisons[b.team_id];
  const names = el("names").querySelectorAll("strong");
  clubLabel(names[0], a);
  clubLabel(names[1], b);
  const metrics = [
    ["Rating", "strength", "rank"], ["Scored", "goals_for", "attack_rank"],
    ["Conceded", "goals_against", "defense_rank"]
  ];
  el("metrics").innerHTML = metrics.map(([label,field,rank]) => `
    <div class="pair-row"><span>${label}</span>
      ${[a,b].map(c => `<div><b>${field === "strength" ? signed(c[field]) : c[field].toFixed(2)}</b>
        <small>#${c[rank]}</small></div>`).join("")}
    </div>`).join("");
  el("verdict").firstElementChild.textContent = probability(gaps[0][3]);
  el("verdict").lastElementChild.textContent = "chance that " + a.team_name +
    " is stronger than " + b.team_name + " overall.";
  el("directions").firstElementChild.textContent = "← Favors " + b.team_name;
  el("directions").lastElementChild.textContent = "Favors " + a.team_name + " →";
  const bound = Math.ceil(10 * Math.max(...gaps.flatMap(g => [Math.abs(g[1]),Math.abs(g[2])]))) / 10;
  const pos = n => 50 + 50 * n / bound;
  el("gaps").innerHTML = gaps.map(([mean,lo,hi,p],i) => `
    <div class="gap-row" title="Probability the first club is stronger here: ${probability(p)}">
      <span>${["Overall","Attack","Defense"][i]}</span>
      <div class="gap-track" aria-hidden="true">
        <span class="bar" style="left:${pos(lo)}%;width:${pos(hi)-pos(lo)}%">
          <i style="left:${100*(mean-lo)/(hi-lo)}%"></i>
        </span>
      </div>
      <div><b>${signed(mean)}</b><small>${signed(lo)} to ${signed(hi)}</small></div>
    </div>`).join("");
  compareHistory(a,b);
}

first.onchange = () => {
  if (first.value === second.value) {
    second.value = focusClub.team_id;
    reverseVenue();
  }
  selectClub(clubs.find(c => c.team_id === +first.value));
  updatePair();
};
second.onchange = updatePair;
el("swap").onclick = () => {
  const next = clubs.find(c => c.team_id === +second.value);
  second.value = focusClub.team_id;
  selectClub(next);
  reverseVenue();
  updatePair();
};
