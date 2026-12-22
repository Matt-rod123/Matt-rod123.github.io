/* Run both models at their published settings and save the figures the article quotes.
   Usage: node model_defaults.js      writes ../data/model_defaults.json */
"use strict";
const fs = require("fs"), path = require("path");
const M = require("../js/models.js");
const RUNS = 4000, SEED = 20261222, FX = 6.75, out = {};
const how = "js/models.js, run by analysis/model_defaults.js";
const put = (k, value, unit, note) => { if (!Number.isFinite(value)) throw new Error(k); out[k] = { value, unit, how: note + " (" + how + ")", src: [] }; };
const table = name => { const [head, ...rows] = fs.readFileSync(path.join(__dirname, "../data", name), "utf8").trim().split(/\r?\n/).map(l => l.split(",")); return rows.map(r => Object.fromEntries(head.map((h, i) => [h, r[i]]))); };

/* ---------------------------------------------------------------- 1. the dollar market */
const b = M.bench(M.BENCH_DEFAULT), market = o => M.bench(Object.assign({}, M.BENCH_DEFAULT, o));
put("bench_rate", b.rate, "TT$ per US$", "Price of a dollar that closes the 2025 gap without central bank sales, at the default settings");
put("bench_text", b.textbook, "TT$ per US$", "Price of a dollar that closes the 2025 gap if no part of energy companies' local bills is fixed in TT dollars");
put("bench_gap", b.gap0 / 1000, "US$ bn", "Shortfall at today's price");
put("bench_queue_rate", market({ queue: 1000 }).rate, "TT$ per US$", "Clearing price if US$1bn a year of demand is going unmet");
put("bench_weak_rate", market({ epsD: .25 }).rate, "TT$ per US$", "Clearing price if buyers cut back by only 0.25% for each 1%, the IMF's response of imports");
out.bench_alternatives = [["buyers cut back by 0.25% for each 1%, as in the IMF's trade formula", { epsD: .25 }], ["buyers cut back by 0.5% for each 1%", { epsD: .5 }], ["buyers cut back by 1.2% for each 1%", { epsD: 1.2 }],
  ["no local bills fixed in TT dollars, the textbook case", { fixed: 0 }], ["60% of local bills fixed in TT dollars", { fixed: .6 }], ["other sellers bring in 0.1% more for each 1%", { epsS: .1 }],
  ["other sellers bring in 0.6% more for each 1%", { epsS: .6 }], ["US$1bn a year of demand going unmet", { queue: 1000 }]].map(([t, o]) => [market(o).rate, t]);

/* ---------------------------------------------------------------- 2. gas against reserves */
const S = { hold: {}, all: { delay: 0, delivered: 1 }, power: { power: 0.3 }, move: { move: 0.25 }, weak: { move: 0.25, buyers: 0.25 }, strong: { move: 0.25, buyers: 1 }, bare: { borrow: 0 } };
const names = { hold: "everything held, 60% of promised gas a year late", all: "every announced project on time and in full", power: "30% of the gas burned for power saved by 2030 and exported",
  move: "a 25% rise in the price of a dollar in mid-2027, with buyers cutting back by 0.8% for each 1%", weak: "a 25% rise in the price of a dollar in mid-2027, with buyers cutting back by only 0.25% for each 1%",
  strong: "a 25% rise in the price of a dollar in mid-2027, with buyers cutting back by 1% for each 1%", bare: "no foreign loans and no withdrawals from the fund" };
const five = r => [0, 1, 2, 3, 4].map(y => r.slice(4 * y, 4 * y + 4).reduce((a, v) => a + v) / 4);            // fiscal 2027 to 2031
for (const k in S) {
  const p = Object.assign({}, M.RACE_DEFAULT, S[k]), r = M.race(p, RUNS, SEED), c = M.path(p);
  put("sim_" + k + "_risk", r.risk, "%", "Share of " + RUNS + " simulated paths in which reserves fall below three months of imports before the end of 2031: " + names[k]);
  put("sim_" + k + "_res", r.res[20][2] / 1000, "US$ bn", "Median simulated reserves, end-2031: " + names[k]);
  if (p.move) put("gain_" + k, M.dearer(p), "US$ m a year", "Yearly fall in the gap between what the public buys and what it sells, from the dollar-market model: " + names[k].replace(" in mid-2027", ""));
  if (k === "hold" || k === "all") {
    put("sim_" + k + "_gas29", r.gas[12][2], "mmcf/d", "Median simulated gas output, end-2029: " + names[k]);
    put("sim_" + k + "_central", c.res[20] / 1000, "US$ bn", "Central path without random shocks, end-2031: " + names[k]);
    put("sim_" + k + "_rev", five(c.rev).reduce((a, v) => a + v) * FX / 1000, "TT$ bn", "Energy revenue on the central path, fiscal 2027 to 2031 added up: " + names[k]);
  }
  if (k === "hold") put("sim_hold_by28", r.by[8], "%", "Share of " + RUNS + " simulated paths in which reserves have fallen below three months of imports by the end of 2028: " + names[k]);
}
/* the same reserves equation, fed with the IMF's energy revenue instead of this model's */
const imf = Object.fromEntries(table("imf_energy_revenue.csv").map(r => [r.fiscal_year, r])), ministry = Object.fromEntries(table("fiscal.csv").filter(r => r.series === "energy_revenue").map(r => [r.fiscal_year, +r.ttm]));
const wider = [2024, 2025, 2026].reduce((a, y) => a + Number(imf[y].imf_energy_revenue_ttm) - ministry[y], 0) / 3;      // the IMF counts more as energy revenue than the Ministry
const theirs = [2027, 2028, 2029, 2030, 2031].map(y => (imf[y].imf_energy_revenue_pct_gdp / 100 * imf[y].imf_nominal_gdp_ttbn * 1000 - wider) / FX);
let R = M.RACE.r0;
for (let k = 0; k < M.RACE.quarters; k++) R += (M.RACE.my + M.RACE.b * (theirs[Math.min(4, k >> 2)] - M.RACE.mx) + M.RACE_DEFAULT.borrow) / 4;
put("imf_rev_sum", theirs.reduce((a, v) => a + v) * FX / 1000, "TT$ bn", "Energy revenue the IMF projects for fiscal 2027 to 2031, less its usual gap to the Ministry of Finance's definition, added up");
put("imf_fed_res", R / 1000, "US$ bn", "Reserves at the end of 2031 when the equation used here is given the IMF's energy revenue and US$540m a year of loans and fund withdrawals");

/* one setting changed at a time, for the figure that tests the main numbers */
const alt = [["old fields decline by 5% a year", { decline: .05 }], ["old fields decline by 11% a year", { decline: .11 }], ["projects on time", { delay: 0 }], ["projects two years late", { delay: 2 }],
  ["40% of promised gas arrives", { delivered: .4 }], ["80% of promised gas arrives", { delivered: .8 }], ["every project on time and in full", { delay: 0, delivered: 1 }],
  ["Brent settles at US$60", { brent: 60 }], ["Brent settles at US$85", { brent: 85 }], ["Brent stays at US$91", { brent: M.RACE.spot }], ["oil swings that leave average revenue unchanged", { level: true }],
  ["no foreign loans, fund withdrawals as before", { borrow: 343 }], ["loans and fund withdrawals of US$800m a year", { borrow: 800 }], ["loans and fund withdrawals of US$1bn a year", { borrow: 1000 }],
  ["line drawn at 2.5 months of imports", { months: 2.5 }], ["line drawn at 3.5 months of imports", { months: 3.5 }],
  /* Moody's leaves out gold and special drawing rights: US$4.0bn, or five months, in October 2026, against gross reserves of US$5.4bn */
  ["three months on Moody's narrower count of reserves", { months: (3 * 4000 / 5 + 5400 - 4000) / M.RACE.monthImports }]];
out.alternatives = alt.map(([t, o]) => [M.race(Object.assign({}, M.RACE_DEFAULT, o), RUNS, SEED).risk, t]);
const risk = t => out.alternatives.find(a => a[1] === t)[0], held = "Share of 4000 simulated paths in which reserves fall below three months of imports before the end of 2031, everything held and new gas late: ";
put("sim_brent60_risk", risk("Brent settles at US$60"), "%", held + "Brent settles at US$60");
put("sim_brent91_risk", risk("Brent stays at US$91"), "%", held + "Brent stays where it settled on 21 December 2026, US$91");
put("sim_level_risk", risk("oil swings that leave average revenue unchanged"), "%", held + "oil swings leave average revenue unchanged");
put("sim_moodys_risk", risk("three months on Moody's narrower count of reserves"), "%", "Share of 4000 simulated paths in which reserves without gold and special drawing rights fall below three months of imports before the end of 2031, everything held and new gas late");
put("sim_line", M.RACE_DEFAULT.months * M.RACE.monthImports / 1000, "US$ bn", "Three months of imports at US$868m a month");
fs.writeFileSync(path.join(__dirname, "../data/model_defaults.json"), JSON.stringify(out, null, 1) + "\n");
for (const k in out) if (out[k].how) console.log(k.padEnd(20), +out[k].value.toFixed(3), out[k].unit);
for (const [v, t] of out.alternatives) console.log("  risk", v.toFixed(1).padStart(5), t);
for (const [v, t] of out.bench_alternatives) console.log("  price", v ? v.toFixed(2).padStart(5) : "none", t);
