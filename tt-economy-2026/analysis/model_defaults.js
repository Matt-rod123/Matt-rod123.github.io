/* Run both models at their published settings and save the figures the article quotes.
   Usage: node model_defaults.js      writes ../data/model_defaults.json */
"use strict";
const fs = require("fs"), path = require("path");
const M = require("../js/models.js");
const RUNS = 4000, SEED = 20261222, out = {};
const how = "js/models.js, run by analysis/model_defaults.js";
const put = (k, value, unit, note) => { if (!Number.isFinite(value)) throw new Error(k); out[k] = { value, unit, how: note + " (" + how + ")", src: [] }; };

const b = M.bench(M.BENCH_DEFAULT);
put("bench_rate", b.rate, "TT$ per US$", "Price of a dollar that closes the 2025 gap without central bank sales, at the default settings");
put("bench_text", b.textbook, "TT$ per US$", "Price of a dollar that closes the 2025 gap if no part of energy companies' local bills is fixed in TT dollars");
put("bench_move", 100 * (b.r - 1), "%", "Rise in the price of a dollar needed to close the 2025 gap without central bank sales");
put("bench_text_move", 100 * (b.textbook / M.MARKET.rate - 1), "%", "Rise in the price of a dollar needed to close the 2025 gap if no part of energy companies' local bills is fixed in TT dollars");
put("bench_energy", b.energyChange, "%", "Change in dollars sold by energy companies at the price that closes the 2025 gap");
put("bench_ten", b.ten, "US$ m", "Yearly shortfall closed by a 10% rise in the price of a dollar");
put("bench_ten_text", b.tenText, "US$ m", "Yearly shortfall closed by a 10% rise in the price of a dollar if no part of energy companies' local bills is fixed in TT dollars");
put("bench_debt", b.extDebt, "TT$ bn", "Rise in the TT$ value of the government's external debt at the price that closes the 2025 gap");
put("bench_gap", b.gap0 / 1000, "US$ bn", "Shortfall at today's price");
const none = M.bench({ epsD: 0.8, epsS: 0.3, fixed: M.BENCH_DEFAULT.fixed, queue: 1000 });
put("bench_queue_rate", none.rate, "TT$ per US$", "Clearing price if US$1bn a year of demand is going unmet");

out.bench_alternatives = [["buyers cut back by 0.5% for each 1%", { epsD: .5 }], ["buyers cut back by 1.2% for each 1%", { epsD: 1.2 }], ["no local bills fixed in TT dollars, the textbook case", { fixed: 0 }],
  ["60% of local bills fixed in TT dollars", { fixed: .6 }], ["other sellers bring in 0.1% more for each 1%", { epsS: .1 }], ["other sellers bring in 0.6% more for each 1%", { epsS: .6 }],
  ["US$1bn a year of demand going unmet", { queue: 1000 }]].map(([t, o]) => [M.bench(Object.assign({}, M.BENCH_DEFAULT, o)).rate, t]);

const S = {
  hold: {}, all: { delay: 0, delivered: 1 }, move: { move: 0.25 }, power: { power: 0.3 }, noborrow: { borrow: 0 }
};
const names = { hold: "everything held, 60% of promised gas a year late", all: "every announced project on time and in full", move: "a 25% rise in the price of a dollar in mid-2027",
  power: "30% of the gas burned for power saved by 2030 and exported", noborrow: "no net foreign borrowing" };
for (const k in S) {
  const p = Object.assign({}, M.RACE_DEFAULT, S[k]), r = M.race(p, RUNS, SEED), c = M.path(p);
  put("sim_" + k + "_risk", r.risk, "%", "Share of " + RUNS + " simulated paths in which reserves fall below three months of imports before the end of 2031: " + names[k]);
  put("sim_" + k + "_res", r.res[20][2] / 1000, "US$ bn", "Median simulated reserves, end-2031: " + names[k]);
  put("sim_" + k + "_gas29", r.gas[12][2], "mmcf/d", "Median simulated gas output, end-2029: " + names[k]);
  put("sim_" + k + "_res29", r.res[12][2] / 1000, "US$ bn", "Median simulated reserves, end-2029: " + names[k]);
  if (k === "all") {
    const imf = [4811, 4347, 4188, 3887, 3613, 3363], ours = [0, 4, 8, 12, 16, 20].map(i => c.res[i]);
    put("sim_vs_imf", Math.max(...ours.map((x, i) => Math.abs(x - imf[i]))), "US$ m", "Largest gap in any year, 2026 to 2031, between the central path with every project delivered on time and the IMF's May 2026 projection");
  }
  if (k === "hold") put("sim_hold_central", c.res[20] / 1000, "US$ bn", "Central path without random shocks, end-2031");
}
/* one setting changed at a time, for the figure that tests the main numbers */
const alt = [["old fields decline by 5% a year", { decline: .05 }], ["old fields decline by 11% a year", { decline: .11 }], ["projects on time", { delay: 0 }], ["projects two years late", { delay: 2 }],
  ["40% of promised gas arrives", { delivered: .4 }], ["80% of promised gas arrives", { delivered: .8 }], ["every project on time and in full", { delay: 0, delivered: 1 }],
  ["Brent settles at US$60", { brent: 60 }], ["Brent settles at US$85", { brent: 85 }], ["Brent stays at US$91", { brent: M.RACE.spot }],
  ["net borrowing of US$300m a year", { borrow: 300 }], ["net borrowing of US$800m a year", { borrow: 800 }], ["line drawn at 2.5 months of imports", { months: 2.5 }], ["line drawn at 3.5 months of imports", { months: 3.5 }],
  /* Moody's leaves out gold and special drawing rights: US$4.0bn, or five months, in October 2026, against gross reserves of US$5.4bn */
  ["three months on Moody's narrower count of reserves", { months: (3 * 4000 / 5 + 5400 - 4000) / M.RACE.monthImports }]];
out.alternatives = alt.map(([t, o]) => [M.race(Object.assign({}, M.RACE_DEFAULT, o), RUNS, SEED).risk, t]);
const risk = t => out.alternatives.find(a => a[1] === t)[0], held = "Share of 4000 simulated paths in which reserves fall below three months of imports before the end of 2031, everything held and new gas late: ";
put("sim_brent60_risk", risk("Brent settles at US$60"), "%", held + "Brent settles at US$60");
put("sim_brent91_risk", risk("Brent stays at US$91"), "%", held + "Brent stays where it settled on 21 December 2026, US$91");
put("sim_moodys_risk", risk("three months on Moody's narrower count of reserves"), "%", "Share of 4000 simulated paths in which reserves without gold and special drawing rights fall below three months of imports before the end of 2031, everything held and new gas late");
put("sim_fast_risk", risk("old fields decline by 11% a year"), "%", held + "old fields decline by 11% a year");
put("sim_line", M.RACE_DEFAULT.months * M.RACE.monthImports / 1000, "US$ bn", "Three months of imports at US$868m a month");
fs.writeFileSync(path.join(__dirname, "../data/model_defaults.json"), JSON.stringify(out, null, 1) + "\n");
for (const k in out) if (out[k].how) console.log(k.padEnd(20), +out[k].value.toFixed(3), out[k].unit);
