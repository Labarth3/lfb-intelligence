// Tests for the calculations of the live report (docs/app.js). Run: node --test tests/site.test.mjs
import { test } from "node:test";
import assert from "node:assert/strict";
import { readFileSync } from "node:fs";
import { parseCSV, mmss, wmean, shiftMonth, ordinal, londonSummary, boroughSummary, byYear, parseRoute } from "../docs/app.js";

test("CSV with quotes, commas and new lines", () => {
  const rows = parseCSV('a,b,c\n1,"x, ""y""",2.5\n2,"line\nbreak",\n');
  assert.equal(rows.length, 2);
  assert.equal(rows[0].b, 'x, "y"');
  assert.equal(rows[0].c, 2.5);
  assert.equal(rows[1].b, "line\nbreak");
  assert.equal(rows[1].c, null);
});

test("minutes and seconds", () => {
  assert.equal(mmss(337.76), "5:38");
  assert.equal(mmss(359.6), "6:00");
  assert.equal(mmss(301.1), "5:01");
});

test("months and ordinals", () => {
  assert.equal(shiftMonth("2026-10", 12), "2025-10");
  assert.equal(shiftMonth("2026-01", 1), "2025-12");
  assert.deepEqual([1, 2, 3, 4, 11, 12, 13, 21, 22, 33].map(ordinal),
    ["1st", "2nd", "3rd", "4th", "11th", "12th", "13th", "21st", "22nd", "33rd"]);
});

test("weighted means combine months exactly", () => {
  const rows = [{ v: 300, n: 100 }, { v: 400, n: 300 }];
  assert.equal(wmean(rows, "v", "n"), 375);
});

test("yearly figures from the real gold table match a direct calculation", () => {
  const london = parseCSV(readFileSync(new URL("../data/gold/monthly_london.csv", import.meta.url), "utf8"));
  const y2022 = byYear(london).find(y => y.year === "2022");
  // LFB Fire Facts 2022: 5 min 17 s; this analysis is within one second.
  assert.ok(Math.abs(y2022.first_s - 317) <= 1, `2022 average ${y2022.first_s}`);
  const s = londonSummary(london.filter(r => r.year_month.startsWith("2022")));
  assert.equal(s.months, 12);
  assert.ok(s.pct10 > 90 && s.pct10 < 100);
});

test("borough figures use totals, not averages of averages", () => {
  const rows = [
    { incidents: 10, incidents_with_first_pump: 10, first_pump_total_s: 3000, pct_within_6min: 80, pct_within_10min: 100, fires: 2, false_alarms: 5 },
    { incidents: 30, incidents_with_first_pump: 30, first_pump_total_s: 12000, pct_within_6min: 40, pct_within_10min: 90, fires: 6, false_alarms: 15 },
  ];
  const s = boroughSummary(rows);
  assert.equal(s.first_s, 375);
  assert.equal(s.pct6, 50);
  assert.equal(s.false_alarm_pct, 50);
});

test("parseRoute maps hashes to sections", () => {
  assert.deepEqual(parseRoute(""), { view: "home", arg: null });
  assert.deepEqual(parseRoute("#trend"), { view: "trend", arg: null });
  assert.deepEqual(parseRoute("#boroughs/Barking%20and%20Dagenham"), { view: "boroughs", arg: "Barking and Dagenham" });
  assert.deepEqual(parseRoute("#findings"), { view: "insights", arg: null });
  assert.deepEqual(parseRoute("#nonsense"), { view: "home", arg: null });
});
