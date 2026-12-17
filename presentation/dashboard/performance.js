const evaluation = JSON.parse(el("performance-data").textContent);
const modelLabels = {
  M0: "M0 · League frequencies",
  M1: "M1 · Elo",
  M2: "M2 · Goals only",
  M4: "M4 · Goals + historical npxG",
  M5: "M5 · With lineups",
  "Closing market": "Closing odds"
};
for (const score of evaluation.scores) {
  const row = el("scores").insertRow();
  if (score.model === "M4") row.className = "featured";
  if (score.model === "Closing market") el("market-note").hidden = false;
  row.insertCell().textContent = modelLabels[score.model];
  row.insertCell().textContent = score.log_loss.toFixed(4);
  row.insertCell().textContent = score.brier.toFixed(4);
}
el("draw-note").textContent = "M4 underestimated draws across the season. We expected " +
  evaluation.draws[0] + " and saw " + evaluation.draws[1] + ".";

function showCalibration() {
  const picker = el("outcome");
  const bins = evaluation.calibration.filter(bin => bin.outcome === picker.value);
  const largest = bins.reduce((a,b) => a.matches >= b.matches ? a : b);
  const pct = n => (100*n).toFixed(1) + "%";
  el("calibration").innerHTML = bins.map(bin => {
    const low = Math.round(bin.lower_bound*100);
    return `<tr class="${bin === largest ? "featured" : ""}">
      <td>${low}–${low+10}%</td><td>${bin.matches}</td>
      <td>${pct(bin.forecast)}</td><td>${pct(bin.observed)}</td></tr>`;
  }).join("");
  el("calibration-note").textContent = "In the largest group (" + largest.matches +
    " matches), the average forecast was " + pct(largest.forecast) +
    " and the observed rate was " + pct(largest.observed) + ".";
}
el("outcome").onchange = showCalibration;
showCalibration();

const margins = evaluation.margins;
const marginValues = margins.flatMap(g => [g.predicted, g.observed]);
const leftSpan = -Math.min(-.25, ...marginValues);
const rightSpan = Math.max(.25, ...marginValues);
const marginScale = 100 / (leftSpan + rightSpan);
el("margin-chart").innerHTML = `
  <div class="margin-row"><strong>Avg. rating gap</strong><strong>Home margin</strong>
    <b>Predicted</b><b>Actual</b></div>
  ` + margins.map(g => `
  <div class="margin-row">
    <span>${signed(g.gap)}</span>
    <div aria-hidden="true">
      <i style="left:${(leftSpan+Math.min(0,g.observed))*marginScale}%;width:${Math.abs(g.observed)*marginScale}%"></i>
      <span style="left:${(leftSpan+g.predicted)*marginScale}%"></span>
    </div>
    <b>${signed(g.predicted)}</b>
    <b>${signed(g.observed)}</b>
  </div>`).join("");
el("margin-chart").style.setProperty("--zero", leftSpan*marginScale + "%");
el("margin-note").textContent = "Across " + margins[0].matches + " matches per group, the average home margin rose from " +
  signed(margins[0].observed) + " to " + signed(margins.at(-1).observed) + " goals per match.";
