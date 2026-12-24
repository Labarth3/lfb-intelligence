/* London Fire Brigade response times: live report.
 *
 * Every figure on the page is computed here, in the browser, from the tables
 * that the warehouse job refreshes every week (data/gold/*.csv). Nothing is
 * typed by hand except the historical results of the notebooks, which are
 * labelled as such in the page.
 *
 * The pure functions at the top are also used by the tests (tests/site.test.mjs).
 */

const RAW = "https://raw.githubusercontent.com/Labarth3/lfb-intelligence/main/data/gold/";
const TARGET_FIRST_S = 360;     // LFB standard: first engine within an average of 6 minutes
const TARGET_SECOND_S = 480;    // second engine within an average of 8 minutes
const TARGET_10MIN_PCT = 90;    // first engine within 10 minutes on at least 90% of occasions
const INNER_LONDON = new Set([  // ONS definition
  "Camden", "City of London", "Greenwich", "Hackney", "Hammersmith and Fulham", "Islington",
  "Kensington and Chelsea", "Lambeth", "Lewisham", "Southwark", "Tower Hamlets",
  "Wandsworth", "Westminster"]);

/* ── Pure helpers ─────────────────────────────────────────────────────────── */

/** RFC 4180 CSV parser (quoted fields, commas and new lines inside quotes). */
export function parseCSV(text) {
  const rows = [];
  let row = [], field = "", inQuotes = false;
  for (let i = 0; i < text.length; i++) {
    const c = text[i];
    if (inQuotes) {
      if (c === '"' && text[i + 1] === '"') { field += '"'; i++; }
      else if (c === '"') inQuotes = false;
      else field += c;
    } else if (c === '"') inQuotes = true;
    else if (c === ",") { row.push(field); field = ""; }
    else if (c === "\n" || c === "\r") {
      if (c === "\r" && text[i + 1] === "\n") i++;
      row.push(field); rows.push(row); row = []; field = "";
    } else field += c;
  }
  if (field !== "" || row.length) { row.push(field); rows.push(row); }
  const header = rows.shift();
  return rows.filter(r => r.length === header.length).map(r => {
    const o = {};
    header.forEach((h, j) => {
      const v = r[j];
      o[h] = v === "" ? null : (/^-?\d+(\.\d+)?$/.test(v) ? Number(v) : v);
    });
    return o;
  });
}

/** 337.8 -> "5:38" (rounded to the second). */
export function mmss(seconds) {
  if (seconds == null || Number.isNaN(seconds)) return "–";
  const s = Math.round(seconds);
  return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
}

export function signedSeconds(delta) {
  const s = Math.round(delta);
  return s === 0 ? "no change" : `${s > 0 ? "+" : "−"}${Math.abs(s)} s`;
}

/** Weighted mean of a column, using another column as the weight. */
export function wmean(rows, col, weightCol) {
  let num = 0, den = 0;
  for (const r of rows) {
    if (r[col] == null || r[weightCol] == null) continue;
    num += r[col] * r[weightCol];
    den += r[weightCol];
  }
  return den ? num / den : null;
}

export function ordinal(n) {
  const teen = n % 100 >= 11 && n % 100 <= 13;
  const suffix = teen ? "th" : ({ 1: "st", 2: "nd", 3: "rd" }[n % 10] || "th");
  return `${n}${suffix}`;
}

export function sum(rows, col) {
  return rows.reduce((a, r) => a + (r[col] || 0), 0);
}

/** "2026-10" minus n months. */
export function shiftMonth(ym, n) {
  const [y, m] = ym.split("-").map(Number);
  const d = new Date(Date.UTC(y, m - 1 - n, 1));
  return `${d.getUTCFullYear()}-${String(d.getUTCMonth() + 1).padStart(2, "0")}`;
}

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August",
                "September", "October", "November", "December"];
export function monthName(ym) {
  const [y, m] = ym.split("-").map(Number);
  return `${MONTHS[m - 1]} ${y}`;
}

/** Summary of the London-wide table over a list of months. */
export function londonSummary(rows) {
  return {
    months: rows.length,
    incidents: sum(rows, "incidents"),
    first_s: wmean(rows, "first_pump_mean_s", "incidents_with_first_pump"),
    second_s: wmean(rows, "second_pump_mean_s", "incidents_with_second_pump"),
    pct6: wmean(rows, "pct_within_6min", "incidents_with_first_pump"),
    pct10: wmean(rows, "pct_within_10min", "incidents_with_first_pump"),
    turnout_s: wmean(rows, "first_pump_turnout_mean_s", "first_pump_mobilisations"),
    travel_s: wmean(rows, "first_pump_travel_mean_s", "first_pump_mobilisations"),
    false_alarm_pct: 100 * sum(rows, "false_alarms") / sum(rows, "incidents"),
    false_alarm_cost: sum(rows, "false_alarm_notional_cost_gbp"),
  };
}

/** Summary of one borough over a list of monthly rows (exact: totals / counts). */
export function boroughSummary(rows) {
  const n = sum(rows, "incidents_with_first_pump");
  return {
    incidents: sum(rows, "incidents"),
    first_s: n ? sum(rows, "first_pump_total_s") / n : null,
    pct6: wmean(rows, "pct_within_6min", "incidents_with_first_pump"),
    pct10: wmean(rows, "pct_within_10min", "incidents_with_first_pump"),
    fires: sum(rows, "fires"),
    false_alarm_pct: 100 * sum(rows, "false_alarms") / sum(rows, "incidents"),
  };
}

/** One row per year, for the London-wide table. */
export function byYear(rows) {
  const years = new Map();
  for (const r of rows) {
    const y = r.year_month.slice(0, 4);
    if (!years.has(y)) years.set(y, []);
    years.get(y).push(r);
  }
  return [...years.entries()].map(([year, rs]) => ({ year, ...londonSummary(rs) }));
}

/* ── Page ─────────────────────────────────────────────────────────────────── */

async function loadTable(name) {
  for (const base of ["data/", RAW]) {
    try {
      const r = await fetch(base + name + ".csv", { cache: "no-cache" });
      if (r.ok) return parseCSV(await r.text());
    } catch (e) { /* try the next source */ }
  }
  throw new Error(`Could not load ${name}.csv`);
}

const $ = (sel, root = document) => root.querySelector(sel);
function el(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (k === "class") node.className = v;
    else if (k === "text") node.textContent = v;
    else node.setAttribute(k, v);
  }
  for (const c of children) node.append(c);
  return node;
}
function setText(id, text) { const n = document.getElementById(id); if (n) n.textContent = text; }
const fmt = new Intl.NumberFormat("en-GB");
const pct = (v, d = 1) => (v == null ? "–" : `${v.toFixed(d)}%`);

const COLORS = { accent: "#e85d04", ink: "#edf2f7", muted: "#8ea2b8", grid: "rgba(30,45,69,0.9)", blue: "#3b82f6", sand: "#5a7189", amber: "#f48c06" };

function lineChart(canvas, labels, datasets, opts = {}) {
  // eslint-disable-next-line no-undef
  Chart.defaults.font.family = "'IBM Plex Mono', ui-monospace, monospace";
  // eslint-disable-next-line no-undef
  Chart.defaults.font.size = 11;
  // eslint-disable-next-line no-undef
  return new Chart(canvas, {
    type: opts.type || "line",
    data: { labels, datasets },
    options: {
      responsive: true, maintainAspectRatio: false, animation: false,
      interaction: { mode: "index", intersect: false },
      plugins: {
        legend: { display: datasets.length > 1, labels: { boxWidth: 12, color: COLORS.ink } },
        tooltip: { callbacks: { label: opts.tooltip || (c => `${c.dataset.label}: ${c.formattedValue}`) } },
      },
      scales: {
        x: { stacked: !!opts.stacked, grid: { display: false }, ticks: { color: COLORS.muted, maxRotation: 0, autoSkip: true } },
        y: { stacked: !!opts.stacked, grid: { color: COLORS.grid }, ticks: { color: COLORS.muted, callback: opts.yTick },
             suggestedMin: opts.yMin, suggestedMax: opts.yMax, beginAtZero: !!opts.beginAtZero },
      },
    },
  });
}

function renderHeadline(london) {
  const latest = london[london.length - 1].year_month;
  const months = london.map(r => r.year_month);
  const last12 = london.filter(r => r.year_month > shiftMonth(latest, 12));
  const prev12 = london.filter(r => r.year_month > shiftMonth(latest, 24) && r.year_month <= shiftMonth(latest, 12));
  const now = londonSummary(last12), before = londonSummary(prev12);
  const period = `${monthName(shiftMonth(latest, 11))} – ${monthName(latest)}`;

  document.querySelectorAll("[data-latest]").forEach(n => { n.textContent = monthName(latest); });
  document.querySelectorAll("[data-period]").forEach(n => { n.textContent = period; });
  setText("first-from", monthName(months[0]));
  setText("meta-incidents", fmt.format(sum(london, "incidents")));

  setText("kpi-first", mmss(now.first_s));
  setText("kpi-first-note", `${signedSeconds(now.first_s - before.first_s)} on the previous 12 months`);
  setText("kpi-second", mmss(now.second_s));
  setText("kpi-second-note", `${signedSeconds(now.second_s - before.second_s)} on the previous 12 months`);
  setText("kpi-10", pct(now.pct10));
  setText("kpi-10-note", `${(now.pct10 - before.pct10 >= 0 ? "+" : "−")}${Math.abs(now.pct10 - before.pct10).toFixed(1)} points on the previous 12 months`);
  setText("kpi-6", pct(now.pct6));
  setText("kpi-6-note", `${(now.pct6 - before.pct6 >= 0 ? "+" : "−")}${Math.abs(now.pct6 - before.pct6).toFixed(1)} points on the previous 12 months`);
  setText("kpi-incidents", fmt.format(now.incidents));
  setText("kpi-incidents-note", `${((now.incidents / before.incidents - 1) * 100 >= 0 ? "+" : "−")}${Math.abs((now.incidents / before.incidents - 1) * 100).toFixed(1)}% on the previous 12 months`);
  setText("kpi-fa", pct(now.false_alarm_pct));
  setText("kpi-fa-note", `notional cost £${(now.false_alarm_cost / 1e6).toFixed(1)} million`);

  const met = [now.first_s <= TARGET_FIRST_S, now.second_s <= TARGET_SECOND_S, now.pct10 >= TARGET_10MIN_PCT];
  ["kpi-first-status", "kpi-second-status", "kpi-10-status"].forEach((id, i) => {
    const n = document.getElementById(id);
    n.textContent = met[i] ? "standard met" : "standard missed";
    n.className = "status " + (met[i] ? "ok" : "bad");
  });
  return { latest, last12, prev12, now, before };
}

function renderTrend(london, latest) {
  const years = byYear(london);
  const partial = !latest.endsWith("-12");
  const labels = years.map(y => (partial && y.year === latest.slice(0, 4)) ? `${y.year}*` : y.year);
  setText("trend-partial", partial ? `* ${latest.slice(0, 4)}: January to ${MONTHS[Number(latest.slice(5)) - 1]} only.` : "");

  lineChart($("#chart-trend"), labels, [
    { label: "First engine, yearly average", data: years.map(y => +(y.first_s / 60).toFixed(3)),
      borderColor: COLORS.accent, backgroundColor: COLORS.accent, borderWidth: 2.5, pointRadius: 3, tension: 0.2 },
    { label: "LFB standard (6:00 average)", data: years.map(() => 6), borderColor: COLORS.ink,
      borderDash: [5, 4], borderWidth: 1.2, pointRadius: 0 },
  ], { yMin: 4.5, yMax: 6.2, yTick: v => mmss(v * 60), tooltip: c => `${c.dataset.label}: ${mmss(c.raw * 60)}` });

  // Where the time goes: leaving the station vs driving (from 2011: see the notebook)
  const split = years.filter(y => Number(y.year) >= 2011);
  lineChart($("#chart-split"), split.map(y => (partial && y.year === latest.slice(0, 4)) ? `${y.year}*` : y.year), [
    { label: "Leaving the station", data: split.map(y => +y.turnout_s.toFixed(1)), backgroundColor: COLORS.sand, stack: "a" },
    { label: "Driving to the scene", data: split.map(y => +y.travel_s.toFixed(1)), backgroundColor: COLORS.accent, stack: "a" },
  ], { type: "bar", stacked: true, beginAtZero: true, yTick: v => `${v} s`, tooltip: c => `${c.dataset.label}: ${Math.round(c.raw)} s` });

  // Sentences computed from the data
  const y2020 = years.find(y => y.year === "2020");
  const lastFull = [...years].reverse().find(y => !(partial && y.year === latest.slice(0, 4)));
  const current = years[years.length - 1];
  const slowest = years.reduce((a, b) => (b.first_s > a.first_s ? b : a));
  // Headline: only say "slower every year since 2020" while it is true.
  const since2020 = years.filter(y => Number(y.year) >= 2020);
  const rising = since2020.length > 1 && since2020.every((y, i) => i === 0 || y.first_s > since2020[i - 1].first_s);
  const london6 = years.every(y => y.first_s <= TARGET_FIRST_S);
  setText("trend-title", rising
    ? `${london6 ? "Still within the standard, but slower" : "Slower"} every year since 2020`
    : "Response times since 2009");
  if (y2020 && lastFull) {
    setText("trend-text",
      `The first engine took ${mmss(y2020.first_s)} on average in 2020, ${mmss(lastFull.first_s)} in ${lastFull.year}` +
      (partial ? ` and ${mmss(current.first_s)} so far in ${current.year}` : "") +
      `. The slowest year in the data is ${slowest.year}${partial && slowest.year === current.year ? " (so far)" : ""}.`);
    setText("rec-trend", rising
      ? `London's average has risen every year since 2020: ${mmss(y2020.first_s)} in 2020, ${mmss(lastFull.first_s)} in ${lastFull.year}` +
        (partial ? `, ${mmss(current.first_s)} so far in ${current.year}.` : ".")
      : `London's average was ${mmss(y2020.first_s)} in 2020 and ${mmss(lastFull.first_s)} in ${lastFull.year}.`);
    setText("split-text",
      `Between 2020 and ${lastFull.year}, driving time grew by ${Math.round(lastFull.travel_s - y2020.travel_s)} seconds ` +
      `and the time to leave the station by ${Math.round(lastFull.turnout_s - y2020.turnout_s)} seconds. ` +
      `Driving is ${Math.round(100 * lastFull.travel_s / (lastFull.travel_s + lastFull.turnout_s))}% of the first engine's time.`);
  }
  return years;
}

function renderValidation(years) {
  // Averages published by the LFB in its "Fire Facts: incident response times" reports.
  const published = { 2010: "5:25", 2015: "5:33", 2016: "5:24", 2017: "5:13", 2018: "5:14",
                      2019: "5:13", 2020: "5:01", 2021: "5:10", 2022: "5:17" };
  const body = $("#validation tbody");
  for (const [year, value] of Object.entries(published)) {
    const ours = years.find(y => y.year === year);
    if (!ours) continue;
    body.append(el("tr", {}, el("td", { text: year }), el("td", { text: value }), el("td", { text: mmss(ours.first_s) })));
  }
}

let boroughChart = null;

function renderBoroughs(boroughRows, reports, latest) {
  const haveReports = reports.length > 0;   // false if the reports file could not be loaded
  const from12 = shiftMonth(latest, 12), from24 = shiftMonth(latest, 24), from36 = shiftMonth(latest, 36);
  const names = [...new Set(boroughRows.map(r => r.borough_name))].sort();
  const rowsOf = name => boroughRows.filter(r => r.borough_name === name);
  const reportsOf = name => reports.filter(r => r.borough === name);
  const inLast12 = r => r.published_date > `${from12}-31` && r.published_date <= `${latest}-31`;

  const table = names.map(name => {
    const rs = rowsOf(name);
    const now = boroughSummary(rs.filter(r => r.year_month > from12));
    const before = boroughSummary(rs.filter(r => r.year_month > from24 && r.year_month <= from12));
    // incidents_per_1000_residents is per month: the sum over 12 months is the yearly rate.
    const per1000 = sum(rs.filter(r => r.year_month > from12), "incidents_per_1000_residents");
    return { name, ...now, change: now.first_s - before.first_s,
             per1000: per1000 || null,
             reports: haveReports ? reportsOf(name).filter(inLast12).length : null };
  });
  const ranked = [...table].sort((a, b) => a.first_s - b.first_s);
  ranked.forEach((r, i) => { r.rank = i + 1; });

  const over6 = ranked.filter(r => r.first_s > TARGET_FIRST_S);
  setText("borough-over6", over6.length === 0
    ? "Every borough has an average under 6 minutes over the last 12 months."
    : `${over6.length} of the 33 boroughs have their own average above 6 minutes over the last 12 months: ` +
      `${over6.map(r => `${r.name} (${mmss(r.first_s)})`).join(", ")}.` +
      (over6.every(r => !INNER_LONDON.has(r.name)) ? " All of them are in Outer London." : ""));
  setText("teaser-boroughs", over6.length
    ? `${over6.length} of the 33 boroughs average above 6 minutes over the last 12 months. The slowest: ${over6[over6.length - 1].name} (${mmss(over6[over6.length - 1].first_s)}).`
    : "Every borough averages within 6 minutes over the last 12 months.");
  if (over6.length) {
    setText("rec-outer", `Driving is about three quarters of the first engine's time. Over the last 12 months, ${over6.length} boroughs have an average above 6 minutes` +
      `${over6.every(r => !INNER_LONDON.has(r.name)) ? ", all in Outer London" : ""}. The slowest are ` +
      `${[...over6].reverse().slice(0, 3).map(r => `${r.name} (${mmss(r.first_s)})`).join(", ")}.`);
  }
  const faTop = [...ranked].sort((a, b) => b.false_alarm_pct - a.false_alarm_pct).slice(0, 3);
  const faAll = boroughSummary(boroughRows.filter(r => r.year_month > from12));
  setText("rec-fa", `False alarms were ${pct(faAll.false_alarm_pct)} of all incidents over the last 12 months. ` +
    `The highest shares are in ${faTop.map(r => `${r.name} (${pct(r.false_alarm_pct, 0)})`).join(", ")}.`);
  const inner = boroughSummary(boroughRows.filter(r => r.year_month > from12 && INNER_LONDON.has(r.borough_name)));
  const outer = boroughSummary(boroughRows.filter(r => r.year_month > from12 && !INNER_LONDON.has(r.borough_name)));
  setText("inner-outer", `Inner London ${mmss(inner.first_s)}, Outer London ${mmss(outer.first_s)}: a gap of ${Math.round(outer.first_s - inner.first_s)} seconds.`);

  // Table
  const tbody = $("#boroughs tbody");
  const draw = (key, desc) => {
    tbody.textContent = "";
    [...ranked].sort((a, b) => (desc ? -1 : 1) * ((a[key] > b[key]) - (a[key] < b[key]))).forEach(r => {
      const tr = el("tr", { tabindex: "0", "data-name": r.name },
        el("td", { text: r.name }),
        el("td", { class: "num" + (r.first_s > TARGET_FIRST_S ? " over" : ""), text: mmss(r.first_s) }),
        el("td", { class: "num " + (r.change > 0 ? "worse" : "better"), text: signedSeconds(r.change) }),
        el("td", { class: "num", text: pct(r.pct10) }),
        el("td", { class: "num", text: r.per1000 ? r.per1000.toFixed(0) : "–" }),
        el("td", { class: "num", text: pct(r.false_alarm_pct, 0) }),
        el("td", { class: "num", text: r.reports == null ? "–" : String(r.reports) }));
      tr.addEventListener("click", () => showBorough(r.name));
      tr.addEventListener("keydown", e => { if (e.key === "Enter") showBorough(r.name); });
      tbody.append(tr);
    });
  };
  document.querySelectorAll("#boroughs th[data-sort]").forEach(th => {
    th.addEventListener("click", () => {
      const desc = th.dataset.dir !== "desc";
      document.querySelectorAll("#boroughs th[data-sort]").forEach(o => { delete o.dataset.dir; });
      th.dataset.dir = desc ? "desc" : "asc";
      draw(th.dataset.sort, desc);
    });
  });
  draw("first_s", true);

  const select = $("#borough-select");
  names.forEach(n => select.append(el("option", { value: n, text: n })));
  select.addEventListener("change", () => showBorough(select.value));

  onBoroughRoute = arg => {
    const match = names.find(n => n.toLowerCase() === arg.toLowerCase());
    if (match) showBorough(match);
  };

  function showBorough(name) {
    select.value = name;
    if (location.hash.startsWith("#boroughs")) history.replaceState(null, "", `#boroughs/${encodeURIComponent(name)}`);
    const r = ranked.find(x => x.name === name);
    const rs = rowsOf(name).filter(x => x.year_month > from36);
    const londonByMonth = new Map();
    for (const x of boroughRows.filter(b => b.year_month > from36)) {
      if (!londonByMonth.has(x.year_month)) londonByMonth.set(x.year_month, []);
      londonByMonth.get(x.year_month).push(x);
    }
    const months = rs.map(x => x.year_month);
    if (boroughChart) boroughChart.destroy();
    boroughChart = lineChart($("#chart-borough"), months.map(m => `${MONTHS[Number(m.slice(5)) - 1].slice(0, 3)} ${m.slice(2, 4)}`), [
      { label: name, data: rs.map(x => +(x.first_pump_mean_s / 60).toFixed(3)), borderColor: COLORS.accent,
        backgroundColor: COLORS.accent, borderWidth: 2, pointRadius: 2, tension: 0.2 },
      { label: "London", data: months.map(m => +(boroughSummary(londonByMonth.get(m)).first_s / 60).toFixed(3)),
        borderColor: COLORS.blue, borderWidth: 1.5, pointRadius: 0, tension: 0.2 },
      { label: "6:00", data: months.map(() => 6), borderColor: COLORS.ink, borderDash: [5, 4], borderWidth: 1, pointRadius: 0 },
    ], { yMin: 4, yMax: 7, yTick: v => mmss(v * 60), tooltip: c => `${c.dataset.label}: ${mmss(c.raw * 60)}` });

    setText("b-name", name);
    setText("b-area", INNER_LONDON.has(name) ? "Inner London" : "Outer London");
    setText("b-first", mmss(r.first_s));
    setText("b-rank", `${ordinal(r.rank)} fastest of ${ranked.length}`);
    setText("b-change", signedSeconds(r.change));
    setText("b-10", pct(r.pct10));
    setText("b-incidents", fmt.format(r.incidents));
    setText("b-fa", pct(r.false_alarm_pct, 0));

    // What the LFB reported in this borough
    const own = reportsOf(name);
    const recent = own.filter(inLast12);
    const last12rows = rs.filter(x => x.year_month > from12);
    const slowestMonth = last12rows.reduce((a, b) => (b.first_pump_mean_s > a.first_pump_mean_s ? b : a), last12rows[0]);
    const facts = $("#b-facts");
    facts.textContent = "";
    if (slowestMonth) {
      const that = own.filter(x => x.published_date.slice(0, 7) === slowestMonth.year_month);
      const biggest = [...that].sort((a, b) => (b.fire_engines || 0) - (a.fire_engines || 0))[0];
      facts.append(el("li", { text:
        `Slowest month of the last 12: ${monthName(slowestMonth.year_month)} (${mmss(slowestMonth.first_pump_mean_s)} on average, ${slowestMonth.incidents} incidents). ` +
        (!haveReports ? ""
          : that.length === 0 ? `The LFB published no incident report for ${name} that month.`
          : that.length === 1 ? `The LFB published one incident report for ${name} that month: “${that[0].title}”` +
              (that[0].fire_engines ? ` (${that[0].fire_engines} fire engines).` : ".")
          : `The LFB published ${that.length} incident reports for ${name} that month` +
              (biggest && biggest.fire_engines ? `, the largest with ${biggest.fire_engines} fire engines: “${biggest.title}”.` : ".")) }));
    }
    const byType = {};
    recent.forEach(x => { byType[x.incident_type] = (byType[x.incident_type] || 0) + 1; });
    const types = Object.entries(byType).sort((a, b) => b[1] - a[1]).slice(0, 3);
    if (recent.length) {
      facts.append(el("li", { text: `${recent.length} incident report${recent.length > 1 ? "s" : ""} published by the LFB for ${name} in the last 12 months` +
        (types.length ? `, mostly: ${types.map(([t, n]) => `${t.toLowerCase()} (${n})`).join(", ")}.` : ".") }));
    }
    facts.append(el("li", { text: `${fmt.format(r.fires)} fires and ${pct(r.false_alarm_pct, 0)} false alarms among the ${fmt.format(r.incidents)} incidents of the last 12 months.` }));

    const list = $("#b-reports");
    list.textContent = "";
    const shown = [...recent].sort((a, b) => (b.fire_engines || 0) - (a.fire_engines || 0) || (b.published_date > a.published_date ? 1 : -1)).slice(0, 6);
    if (!haveReports) list.append(el("li", { class: "muted", text: "The incident reports could not be loaded. Please reload the page." }));
    else if (!shown.length) list.append(el("li", { class: "muted", text: "No incident report published for this borough in the last 12 months." }));
    shown.forEach(x => {
      const a = el("a", { href: x.url, target: "_blank", rel: "noopener", text: x.title });
      list.append(el("li", {}, a, el("span", { class: "muted", text:
        ` · ${x.published_date.split("-").reverse().join("/")}` + (x.fire_engines ? ` · ${x.fire_engines} fire engines` : "") })));
    });
    $("#borough-profile").hidden = false;
  }

  const slowest = ranked[ranked.length - 1].name;
  showBorough(slowest);
  return ranked;
}

function renderReportsSummary(reports) {
  const dated = reports.filter(r => /^\d{4}-\d{2}-\d{2}$/.test(r.published_date));
  const first = dated.reduce((a, r) => (r.published_date < a ? r.published_date : a), "9999");
  const firstYear = Number(first.slice(0, 4));
  const since2021 = dated.filter(r => r.published_date >= "2021-01-01");
  setText("reports-count", fmt.format(since2021.length));
  setText("reports-first", firstYear < 2021 ? "2021" : String(firstYear));
}


// ---------- Sections (one page, one section shown at a time) ----------
export const ROUTES = ["home", "trend", "boroughs", "insights", "recommendations", "maps", "method"];
const LEGACY = { now: "home", "boroughs-section": "boroughs", findings: "insights", about: "method", "": "home" };

/** "#boroughs/Havering" -> { view: "boroughs", arg: "Havering" }; unknown -> home. */
export function parseRoute(hash) {
  const raw = decodeURIComponent(String(hash || "").replace(/^#\/?/, ""));
  const [head, ...rest] = raw.split("/");
  const view = ROUTES.includes(head) ? head : (LEGACY[head] ?? "home");
  return { view, arg: rest.join("/") || null };
}

let onBoroughRoute = null;

function setupRouter() {
  const views = [...document.querySelectorAll(".view")];
  if (!views.length) return;
  document.body.classList.add("routed");
  const links = [...document.querySelectorAll("[data-route]")];
  const menu = document.getElementById("nav-links");
  const toggle = document.querySelector(".nav-toggle");
  toggle?.addEventListener("click", () => {
    const open = menu.classList.toggle("open");
    toggle.setAttribute("aria-expanded", String(open));
  });

  // "Previous / next" links at the end of each section.
  views.forEach((v, i) => {
    const pager = document.createElement("div");
    pager.className = "pager"; pager.setAttribute("role", "navigation"); pager.setAttribute("aria-label", "Previous and next section");
    const link = (to, cls, label) => {
      const a = document.createElement("a");
      a.href = `#${to.dataset.view}`; a.className = cls;
      const small = document.createElement("small"); small.textContent = label;
      const span = document.createElement("span"); span.textContent = to.dataset.title;
      a.append(small, span); return a;
    };
    if (i > 0) pager.append(link(views[i - 1], "prev", "← Previous"));
    if (i < views.length - 1) pager.append(link(views[i + 1], "next", "Next →"));
    v.append(pager);
  });

  const show = (scroll) => {
    const { view, arg } = parseRoute(location.hash);
    views.forEach(v => v.classList.toggle("active", v.dataset.view === view));
    links.forEach(a => a.classList.toggle("active", a.dataset.route === view));
    if (menu) { menu.classList.remove("open"); toggle?.setAttribute("aria-expanded", "false"); }
    const active = views.find(v => v.dataset.view === view);
    document.title = `${view === "home" ? "When Every Second Counts" : active.dataset.title} · London Fire Brigade response times`;
    if (view === "boroughs" && arg && onBoroughRoute) onBoroughRoute(arg);
    // Map previews are heavy: load them only once their section is opened.
    active.querySelectorAll("iframe[data-src]").forEach(f => { f.src = f.dataset.src; f.removeAttribute("data-src"); });
    if (scroll) window.scrollTo({ top: 0, behavior: "instant" });
    // Charts drawn while their section was hidden need their size again.
    requestAnimationFrame(() => Object.values(window.Chart?.instances || {}).forEach(c => c.resize()));
  };
  window.addEventListener("hashchange", () => show(true));
  show(false);
  return show;
}

function revealOnScroll() {
  const items = document.querySelectorAll(".animate-on-scroll");
  if (!("IntersectionObserver" in window)) return;
  document.documentElement.classList.add("js-reveal");
  const io = new IntersectionObserver(entries => entries.forEach(e => {
    if (e.isIntersecting) { e.target.classList.add("visible"); io.unobserve(e.target); }
  }), { threshold: 0.1 });
  items.forEach(n => io.observe(n));
}

let rerouteAfterData = null;

async function main() {
  rerouteAfterData = setupRouter();
  revealOnScroll();
  try {
    const [london, boroughs, reports] = await Promise.all([
      loadTable("monthly_london"), loadTable("monthly_borough"),
      loadTable("incident_reports").catch(() => []),
    ]);
    const { latest } = renderHeadline(london);
    const years = renderTrend(london, latest);
    renderValidation(years);
    renderReportsSummary(reports);
    renderBoroughs(boroughs, reports, latest);
    setText("teaser-trend", document.getElementById("trend-text")?.textContent || "");
    document.body.classList.add("ready");
    if (rerouteAfterData && parseRoute(location.hash).arg) rerouteAfterData(false);
  } catch (e) {
    console.error(e);
    setText("load-error", "The data could not be loaded. Please reload the page.");
  }
}

if (typeof document !== "undefined") main();
