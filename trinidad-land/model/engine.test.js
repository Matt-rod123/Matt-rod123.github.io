// node engine.test.js : checks the forecast engine against known answers and a simulation.
const fs = require('fs'), path = require('path'), assert = require('assert');
const site = [path.join(__dirname, '../site'), path.join(__dirname, '..')].find(d => fs.existsSync(d + '/engine.js'));
const E = require(site + '/engine.js'), M = JSON.parse(fs.readFileSync(site + '/data/meta.json'));
const L = fs.readFileSync(site + '/data/cells.csv', 'utf8').trim().split('\n'), h = L[0].split(',');
const cells = L.slice(1).map(r => { const v = r.split(','), o = {}; h.forEach((k, i) => o[k] = +v[i]); o.ax = [o.x0, o.x1, o.x2, o.x3]; o.ap /= 100; return o; });
E.expose(cells, M.catalysts);
const C = M.catalysts, A = { ...M.defaults, on: C.map(k => k.on !== false), p: C.map(k => k.p), yr: C.map(k => k.yr) };
let n = 0; const ok = (name, f) => { f(); n++; console.log('ok  ' + name); };

ok('no missing or infinite values in the grid', () => cells.forEach(c => h.forEach(k => assert(Number.isFinite(c[k]), k))));
ok('normal probabilities', () => { [[0, .5], [1.2816, .9], [-1.96, .025], [2.5758, .995]].forEach(([z, p]) => assert(Math.abs(E.cdf(z) - p) < 2e-4)); });
ok('project effects build steadily from none to full', () => [0, .5, 3, 8].forEach(y => { let q = 0; for (let t = 0; t <= 60; t += .25) { const v = E.phase(t, y); assert(v >= q - 1e-9 && v <= 1); q = v; } assert(q > .99); }));
ok('drivers add up to the forecast', () => cells.filter((c, i) => i % 97 === 0).forEach(c => [5, 10, 15].forEach(t => { const g = E.growth(c, t, A), s = Object.values(g.parts).reduce((a, b) => a + b, 0); assert(Math.abs(s - g.mu) < 1e-9); })));
ok('money bases agree', () => { const c = cells[500], a = E.forecast(c, 10, A, 'nom'), b = E.forecast(c, 10, A, 'real'), u = E.forecast(c, 10, A, 'usd'); assert(Math.abs((1 + a.p50) / (1 + b.p50) - Math.exp(10 * A.infl)) < 1e-9); assert(Math.abs((1 + a.p50) / (1 + u.p50) - Math.exp(10 * A.fx)) < 1e-9); });
ok('ranges are ordered and widen with time', () => cells.filter((c, i) => i % 97 === 0).forEach(c => { let w = 0; [5, 10, 15].forEach(t => { const f = E.forecast(c, t, A, 'nom'); assert(f.p10 < f.p50 && f.p50 < f.p90 && f.sd > w); w = f.sd; }); }));
ok('approval gain rises with lot value and is only a cost when refused', () => { const c = { ...cells[500], v: 100, raw: 20, ap: .5 }; let q = -9; for (let v = 40; v < 500; v += 20) { const u = E.unlock({ ...c, v }, M.unlock, A).up; assert(u >= q); q = u; } assert(Math.abs(E.unlock({ ...c, ap: 0 }, M.unlock, A).exp + M.unlock.cost) < 1e-9); });
ok('chances that are zero or switched off change nothing', () => { const c = cells.find(c => c.ex.length > 2), z = { ...A, p: A.p.map(() => 0) }, o = { ...A, on: A.on.map(() => false) }; assert.strictEqual(E.growth(c, 10, z).parts.cat, 0); assert.strictEqual(E.growth(c, 10, o).parts.cat, 0); });

ok('formula ranges match a simulation with projects that either happen or do not', () => {
  let seed = 7; const R = () => { seed = (seed + 0x6D2B79F5) | 0; let t = Math.imul(seed ^ (seed >>> 15), 1 | seed); t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t; return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
  const N = () => Math.sqrt(-2 * Math.log(R() + 1e-12)) * Math.cos(2 * Math.PI * R()); let worst = 0;
  const pick = [cells.reduce((a, b) => b.ex.length > a.ex.length ? b : a), cells.reduce((a, b) => { const s = c => c.ex.reduce((x, [i, e]) => x + Math.abs(e) * A.p[i] * (1 - A.p[i]), 0); return s(b) > s(a) ? b : a; }), cells[800], cells[6000]];
  for (const c of pick) for (const t of [5, 10, 15]) {
    const g = E.growth(c, t, A), f = E.forecast(c, t, A, 'nom'), p = g.parts, loc = p.dev + p.sca + p.risk + p.gap, vN = A.sN ** 2 * (1 - Math.exp(-t / A.tauN)) + (t * A.sDrift) ** 2, S = 40000, x = new Float64Array(S);
    for (let k = 0; k < S; k++) { let y = p.nat + Math.sqrt(vN) * N() + loc * (1 + A.kLoc * N()) + Math.sqrt(t) * A.sI * N(); for (const [i, e] of c.ex) if (A.on[i] && R() < A.p[i]) { const m = A.wCat * e * E.phase(t, A.yr[i]); y += m * (1 + .5 * N()); } x[k] = y; }
    x.sort(); [[.1, f.p10], [.5, f.p50], [.9, f.p90]].forEach(([q, v]) => worst = Math.max(worst, Math.abs(x[Math.floor(q * S)] - Math.log(1 + v))));
  }
  console.log('    largest gap at the 10th, 50th or 90th percentile: ' + (worst * 100).toFixed(1) + ' log points'); assert(worst < .03);
});
console.log(n + ' checks passed');
