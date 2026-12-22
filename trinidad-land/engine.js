/* Forecast engine. Runs unchanged in the browser and in Node (tests).
   All growth terms are in log points; percentages are exp(x)-1.
   cell fields: v (TT$/sq ft, serviced lot, modelled), raw (TT$/sq ft, unapproved acreage), sdv (log sd of v),
   dev, sca, risk (log points per year, centred on zero nationally, signs already applied to dev and sca;
   risk is a cost, so it is subtracted), gap (log fundamental minus log market),
   ax[] (log accessibility gain per road scheme), lon, lat, ap (approval likelihood 0-1). */
(function (root) {
  const KM = 111.32, COS = Math.cos(10.4 * Math.PI / 180);
  const km = (a, b, c, d) => Math.hypot((a - c) * KM * COS, (b - d) * KM);
  const Z = 1.2816; // 10th / 90th percentile

  // Share of a scheme's effect in the price after h years, when it opens in `yr` (years from today).
  // Prices move early (announcement and construction) and finish adjusting after opening.
  function phase(h, yr) {
    if (yr <= 0) return 1 - Math.exp(-h / 4);           // already open: only the unpriced tail is left
    const t = h / yr;
    return t < 1 ? 0.45 * t * t : 0.45 + 0.55 * (1 - Math.exp(-(h - yr) / 3));
  }
  function segKm(lon, lat, pts) {                       // distance to a point or polyline, km
    if (pts.length === 1) return km(lon, lat, pts[0][0], pts[0][1]);
    let best = 1e9;
    for (let i = 0; i < pts.length - 1; i++) {
      const [x1, y1] = pts[i], [x2, y2] = pts[i + 1];
      const ux = (x2 - x1) * KM * COS, uy = (y2 - y1) * KM, wx = (lon - x1) * KM * COS, wy = (lat - y1) * KM;
      const L = ux * ux + uy * uy, t = L ? Math.max(0, Math.min(1, (wx * ux + wy * uy) / L)) : 0;
      best = Math.min(best, Math.hypot(wx - t * ux, wy - t * uy));
    }
    return best;
  }
  // Pre-compute each cell's exposure to each catalyst: [index, full effect in log points]
  function expose(cells, cats) {
    for (const c of cells) {
      c.ex = [];
      cats.forEach((k, i) => {
        let e = 0;
        if (k.road != null) e = k.beta * (c.ax[k.road] || 0);
        else { const d = segKm(c.lon, c.lat, k.pts); if (d < 3 * k.r) e = k.eff * Math.exp(-0.5 * (d / k.r) ** 2); }
        if (Math.abs(e) > 0.002) c.ex.push([i, e]);
      });
    }
  }
  // A = assumptions {infl, real, sN, tauN, sDrift, sI, kLoc, wDev, wSca, wGap, wRisk, wCat, hlGap, tauDev, on[], p[], yr[]}
  // National uncertainty grows with the horizon and then levels off, because booms and busts partly reverse.
  function growth(c, h, A) {
    const F = A.tauDev * (1 - Math.exp(-h / A.tauDev));
    const nat = h * (A.infl + A.real);
    const dev = A.wDev * c.dev * F, sca = A.wSca * c.sca * h, risk = -A.wRisk * c.risk * h;
    const gap = A.wGap * c.gap * (1 - Math.pow(2, -h / A.hlGap));
    let cat = 0, vc = 0; const items = [];
    for (const [i, e] of c.ex) {
      if (!A.on[i]) continue;
      const m = A.wCat * e * phase(h, A.yr[i]), p = A.p[i];
      cat += p * m; vc += p * (1 - p) * m * m + p * p * (0.5 * m) ** 2;   // may not happen; size itself +/-50%
      items.push([i, p * m]);
    }
    const local = dev + sca + risk + gap;
    const mu = nat + local + cat;
    const vN = A.sN ** 2 * (1 - Math.exp(-h / A.tauN)) + (h * A.sDrift) ** 2;
    const vL = h * A.sI ** 2 + (A.kLoc * local) ** 2 + vc;        // local part: own drift, driver error, projects
    const sd = Math.sqrt(vN + vL);
    return { mu, sd, rel: local + cat, sdL: Math.sqrt(vL), parts: { nat, dev, sca, gap, cat, risk }, items };
  }
  const pct = x => Math.exp(x) - 1;
  const cdf = z => { const t = 1 / (1 + 0.2316419 * Math.abs(z)), d = 0.3989423 * Math.exp(-z * z / 2);
    const p = d * t * (0.3193815 + t * (-0.3565638 + t * (1.781478 + t * (-1.821256 + t * 1.330274)))); return z > 0 ? 1 - p : p; };
  // basis: 'nom' TT$, 'real' after inflation, 'usd' after assumed TT$ slide
  const defl = (h, A, basis) => basis === 'real' ? h * A.infl : basis === 'usd' ? h * A.fx : 0;
  function forecast(c, h, A, basis) {
    const g = growth(c, h, A), d = defl(h, A, basis), m = g.mu - d;
    return { p10: pct(m - Z * g.sd), p50: pct(m), p90: pct(m + Z * g.sd), beat: cdf((g.mu - h * A.infl) / g.sd), out: cdf(g.rel / g.sdL), rel: g.rel, sdL: g.sdL, mu: g.mu, sd: g.sd, parts: g.parts, items: g.items };
  }
  // Value unlocked by planning permission and servicing, kept apart from market appreciation.
  // Residual land value: what a developer can pay for raw land and still earn the required return.
  function unlock(c, U, A) {
    const t = U.years, vt = c.v * Math.exp(t * (A.infl + A.real));
    const net = U.yield * (vt * (1 - U.sell) - U.infra * (1 + U.soft));
    const rlv = net / Math.pow(1 + U.irr, t);           // TT$ per gross sq ft, once approved and serviceable
    const approved = Math.max(rlv, 0), ap = Math.min(1, c.ap * U.apMult);
    const up = approved / c.raw - 1;
    return { rlv: approved, up, ap, exp: ap * Math.max(up, 0) - (1 - ap) * U.cost };
  }
  const api = { km, segKm, phase, expose, growth, forecast, unlock, pct, cdf, Z };
  if (typeof module !== 'undefined') module.exports = api; else root.Engine = api;
})(typeof self !== 'undefined' ? self : this);
