/* The two models behind the interactive figures. No page code in here, so the same file
   runs in the browser (window.Models) and in Node (analysis/model_defaults.js). */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.Models = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  /* ------------------------------------------------------------------ 1. the dollar market
     Annual flows in US$ m, 2025.
       demand(r) = (sales + queue) * r^-epsD
       supply(r) = purchases * [ energy * (fixed / r + 1 - fixed) + (1 - energy) * r^epsS ]
     r is the new TT$ price of a US dollar divided by today's price.
     "energy" is energy companies' share of the dollars sold to banks, fiscal 2025.
     "fixed" is the share of energy companies' local bills that is set in TT dollars: a
     weaker TT dollar lets them settle those bills with fewer US dollars. */
  var MARKET = { rate: 6.77, sales: 5462.6, purchases: 4030.6, cbtt: 1287.7, energy: 0.614, extDebt: 41095.5 };

  function demand(r, p) { return (MARKET.sales + p.queue) * Math.pow(r, -p.epsD); }
  function supply(r, p) {
    return MARKET.purchases * (MARKET.energy * (p.fixed / r + 1 - p.fixed) + (1 - MARKET.energy) * Math.pow(r, p.epsS));
  }
  function gap(r, p) { return demand(r, p) - supply(r, p); }

  /* Lowest r >= 1 at which the public's demand is met by the public's supply. */
  function clearing(p) {
    if (gap(1, p) <= 0) return 1;
    var prev = 1, r;
    for (r = 1.005; r <= 6; r += 0.005) {
      if (gap(r, p) <= 0) {
        var lo = prev, hi = r;
        for (var i = 0; i < 60; i++) { var m = (lo + hi) / 2; if (gap(m, p) > 0) lo = m; else hi = m; }
        return (lo + hi) / 2;
      }
      prev = r;
    }
    return null;
  }
  function bench(p) {
    var r = clearing(p), t = clearing({ epsD: p.epsD, epsS: p.epsS, queue: p.queue, fixed: 0 });
    return {
      r: r, rate: r && r * MARKET.rate, textbook: t && t * MARKET.rate,
      energyChange: r && 100 * (p.fixed / r - p.fixed),
      gap0: gap(1, p),
      /* what a 10% rise in the price of a dollar does to the yearly shortfall */
      ten: gap(1, p) - gap(1.1, p),
      tenText: gap(1, p) - gap(1.1, { epsD: p.epsD, epsS: p.epsS, queue: p.queue, fixed: 0 }),
      extDebt: r && (r - 1) * MARKET.extDebt / 1000
    };
  }

  /* ------------------------------------------------------------------ 2. gas against reserves
     Quarterly, October 2026 to December 2031, US$ m.
       yearly reserve change = my + b * (energy revenue - mx) + loans and fund withdrawals + policy + noise
     (mx, my), b, its standard error and the noise are the fiscal 2021-26 regression in data/derived.json.
     Energy revenue starts from the budget's own estimate for fiscal 2027, put on the definition that the
     regression uses, and scales one for one with gas output and with the oil price to the power kappa. */
  var RACE = {
    r0: 5287.6,                                     // net international reserves, August 2026
    mx: 2863.2, my: -982.0, b: 0.4336, seB: 0.1618, sd: 445.7, n: 6,
    g0: 2396.9,                                     // gas, January-June 2026, mmcf/d
    rev: 2716.2, deck: 77,                          // fiscal 2027 budget: oil revenue of TT$14,355m plus TT$3,979m that the
                                                    // Ministry's wider measure adds, at 6.75, and the budget's oil price
    kappa: 2.31,                                    // price elasticity of revenue per unit of gas, fiscal 2021-26
    spot: 90.6,                                     // Brent at settlement, 21 December 2026
    monthImports: 867.7,                            // US$5,293.1m / 6.1 months, August 2026
    powerGas: 256.7, mcf: 7.04, home: 0.5108,       // gas burned for power; its value as LNG; share of exports that comes home
    quarters: 21
  };
  var PROJECTS = [["Ginger", 2027.125, 335], ["Mahogany A Extended", 2027.5, 200], ["Juniper Phase 2", 2027.5, 272], ["Coconut", 2027.5, 300],
                  ["Aphrodite", 2027.5, 115], ["Mento Phase 2", 2027.5, 225], ["Manatee", 2027.875, 600]];

  function rng(seed) {
    var a = seed >>> 0;
    return function () {
      a = (a + 0x6D2B79F5) >>> 0; var t = a;
      t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61);
      return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
    };
  }
  function normal(u) { return Math.sqrt(-2 * Math.log(1 - u())) * Math.cos(2 * Math.PI * u()); }

  /* output of one project at time t: linear ramp over a year, two flat years, then field decline */
  function field(t, start, peak, decline) {
    if (t <= start) return 0;
    if (t < start + 1) return peak * (t - start);
    if (t < start + 3) return peak;
    return peak * Math.exp(-decline * (t - start - 3));
  }

  /* what a dearer dollar takes off the public's yearly shortfall, from model 1 */
  function dearer(p) {
    if (!(p.move > 0)) return 0;
    var q = { epsD: p.buyers, epsS: BENCH_DEFAULT.epsS, fixed: BENCH_DEFAULT.fixed, queue: 0 };
    return gap(1, q) - gap(1 + p.move, q);
  }

  /* p: decline (per year), delay (years), delivered (0-1), brent (US$ a barrel once today's price has faded),
        borrow (loans and fund withdrawals, US$ m a year), move (rise in the price of a dollar, 0-1),
        buyers (% by which the public buys fewer dollars for each 1% on the price), power (share of power gas saved),
        level (true: oil swings leave average revenue unchanged, although taxes rise faster than prices) */
  function path(p, u) {
    var gas = [], res = [], money = [], R = RACE.r0, z = 0, v = 0, noisy = !!u, K = RACE.kappa;
    var dec = noisy ? Math.max(0.01, p.decline + 0.015 * normal(u)) : p.decline;
    var got = PROJECTS.map(function (q) {
      var share = noisy ? Math.min(1.2, Math.max(0, p.delivered + 0.2 * normal(u))) : p.delivered;
      var late = noisy ? p.delay * -Math.log(1 - u()) : p.delay;            // exponential delays with the chosen mean
      return [q[1] + late, q[2] * share];
    });
    var slope = noisy ? RACE.b + RACE.seB * normal(u) : RACE.b;
    var base = RACE.my + (noisy ? RACE.sd / Math.sqrt(RACE.n) * normal(u) : 0);
    var relief = dearer(p);
    for (var k = 1; k <= RACE.quarters; k++) {
      var t = 2026.75 + k / 4, mid = t - 0.125, yrs = mid - 2026.75;
      var g = RACE.g0 * Math.exp(-dec * (mid - 2026.25));
      for (var j = 0; j < got.length; j++) g += field(mid, got[j][0], got[j][1], dec);
      var level = p.brent + (RACE.spot - p.brent) * Math.exp(-yrs);         // today's price fades to the chosen one
      if (noisy) { z = z * 0.88 + 0.13 * normal(u); v = v * 0.7744 + 0.0169; }   // v is the variance of z, so the average price is "level"
      var price = level * Math.exp(z - v / 2);
      var rev = RACE.rev * (g / RACE.g0) * Math.pow(price / RACE.deck, K) * (p.level ? Math.exp(-K * (K - 1) * v / 2) : 1);
      var policy = (mid > 2027.5 ? relief : 0) +
        p.power * Math.min(1, Math.max(0, (mid - 2027) / 3)) * RACE.powerGas * 0.365 * RACE.mcf * RACE.home;
      R += (base + slope * (rev - RACE.mx) + p.borrow + policy) / 4 + (noisy ? RACE.sd / 2 * normal(u) : 0);
      gas.push(g); money.push(rev); res.push(Math.max(0, R));
      if (R < 0) R = 0;
    }
    return { gas: gas, rev: money, res: res };
  }
  function quantile(sorted, q) { var i = (sorted.length - 1) * q, f = Math.floor(i); return sorted[f] + (sorted[Math.min(f + 1, sorted.length - 1)] - sorted[f]) * (i - f); }

  function race(p, runs, seed) {
    runs = runs || 2000;
    var u = rng(seed || 20261222), G = [], Q = [], by = [], n = RACE.quarters, below = 0, k, i, line = p.months * RACE.monthImports;
    for (k = 0; k < n; k++) { G.push([]); Q.push([]); by.push(0); }
    for (i = 0; i < runs; i++) {
      var s = path(p, u), hit = false;
      for (k = 0; k < n; k++) { G[k].push(s.gas[k]); Q[k].push(s.res[k]); if (s.res[k] < line) hit = true; if (hit) by[k] += 100 / runs; }
      if (hit) below++;
    }
    var band = function (M) {
      return M.map(function (v) { v.sort(function (a, b) { return a - b; }); return [0.1, 0.25, 0.5, 0.75, 0.9].map(function (q) { return quantile(v, q); }); });
    };
    var t = []; for (k = 1; k <= n; k++) t.push(2026.75 + k / 4);
    return { t: t, gas: band(G), res: band(Q), risk: 100 * below / runs, by: by, line: line };       // by: share below the line so far, quarter by quarter
  }

  var BENCH_DEFAULT = { epsD: 0.8, epsS: 0.3, fixed: 0.4, queue: 0 };
  var RACE_DEFAULT = { decline: 0.07, delay: 1, delivered: 0.6, brent: 72, borrow: 540, move: 0, buyers: 0.8, power: 0, months: 3 };
  return { MARKET: MARKET, RACE: RACE, PROJECTS: PROJECTS, BENCH_DEFAULT: BENCH_DEFAULT, RACE_DEFAULT: RACE_DEFAULT,
           demand: demand, supply: supply, gap: gap, clearing: clearing, bench: bench, dearer: dearer, path: path, race: race, rng: rng };
});
