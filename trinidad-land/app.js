/* Page logic: loads data, runs the shared engine, draws the map, panels and charts. */
(async () => {
  const $ = s => document.querySelector(s), $$ = s => [...document.querySelectorAll(s)];
  const E = self.Engine, esc = s => String(s ?? '').replace(/[&<>"']/g, m => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[m]));
  const sgn = (x, d = 0) => (x >= 0 ? '+' : '\u2212') + Math.abs(x * 100).toFixed(d) + '%', pc = (x, d = 0) => (x < 0 ? '\u2212' : '') + Math.abs(x * 100).toFixed(d) + '%';
  const money = x => x >= 1e6 ? 'TT$' + (x / 1e6).toFixed(x >= 1e7 ? 1 : 2) + 'M' : 'TT$' + Math.round(x / 1000) + 'k', psf = x => 'TT$' + (x < 10 ? x.toFixed(1) : Math.round(x));
  const load = $('#load');
  async function get(u, note) {                         // stream with visible progress
    const r = await fetch(u); if (!r.ok) throw new Error(u + ' ' + r.status);
    if (!r.body) return r.text();
    const rd = r.body.getReader(), ch = []; let n = 0;
    for (;;) { const { done, value } = await rd.read(); if (done) break; ch.push(value); n += value.length; if (note) load.textContent = `Loading ${note}: ${(n / 1048576).toFixed(1)} MB`; }
    return new TextDecoder().decode(await new Blob(ch).arrayBuffer());
  }
  const csv = t => { const L = t.trim().split('\n'), h = L[0].split(','); return L.slice(1).map(r => { const v = r.split(','), o = {}; h.forEach((k, i) => o[k] = v[i] === '' ? null : +v[i]); return o; }); };
  let M, cells, comps, BT;
  try {
    const [a, b, c, t] = await Promise.all([get('data/meta.json'), get('data/cells.csv', 'model grid'), get('data/evidence.json'), get('data/backtest.json')]);
    M = JSON.parse(a); cells = csv(b); comps = JSON.parse(c); BT = JSON.parse(t);
  } catch (e) { load.textContent = 'The model data did not load. Reload the page to try again.'; throw e; }
  const areas = M.areas, cats = M.catalysts;
  for (const c of cells) { c.ax = [c.x0, c.x1, c.x2, c.x3]; c.ap = c.ap / 100; c.inv = 1; c.base = { gap: c.gap, v: c.v, raw: c.raw, sdv: c.sdv, cf: c.cf }; }
  E.expose(cells, cats);

  /* state */
  const store = { get(k, d) { try { return JSON.parse(localStorage.getItem('ttland1.' + k)) ?? d; } catch { return d; } }, set(k, v) { try { localStorage.setItem('ttland1.' + k, JSON.stringify(v)); } catch { } } };
  const D = M.defaults, h0 = self.claude?.hot, fresh = () => ({ ...D, on: cats.map(k => k.on !== false), p: cats.map(k => k.p), yr: cats.map(k => k.yr) });
  let A = Object.assign(fresh(), store.get('assume', {})), U = Object.assign({ ...M.unlock }, store.get('unlock', {}));
  if (A.on.length !== cats.length) A = fresh();
  let S = { layer: 'app', h: 10, basis: 'nom', td: true, sel: null, mine: store.get('comps', []) };

  /* user comps nudge the local value surface: distance-weighted, in log space */
  function applyMine() {
    for (const c of cells) {
      Object.assign(c, c.base); let w = 0, s = 0;
      for (const o of S.mine) { const d = E.km(c.lon, c.lat, o.lon, o.lat); if (d > 9) continue; const k = Math.exp(-0.5 * (d / 2.5) ** 2); const m = o.cls === 'raw' ? c.base.raw : c.base.v; w += k; s += k * Math.log(o.psf / m); }
      if (w > 0.01) { const sh = w / (w + 0.6), r = s / w * sh; c.v *= Math.exp(r); c.raw *= Math.exp(r); c.gap -= r; c.sdv *= Math.sqrt(1 - 0.5 * sh); c.cf = Math.min(100, c.cf + 30 * sh); }
    }
  }
  function compute() {
    for (const c of cells) { const f = E.forecast(c, S.h, A, S.basis); f.bond = E.cdf((f.mu - S.h * Math.log(1 + A.bond)) / f.sd); c.f = f; c.u = E.unlock(c, U, A); }
    const G = areas.map(() => []); for (const c of cells) if (c.inv) G[c.a].push(c);
    areas.forEach((a, i) => {
      const g = G[i]; if (!g.length) { a.ok = false; return; } a.ok = true; a.cells = g;
      const W = g.map(c => c.w), T = W.reduce((x, y) => x + y, 0), av = k => g.reduce((s, c, j) => s + W[j] * k(c), 0) / T;
      a.v = Math.exp(av(c => Math.log(c.v))); a.raw = Math.exp(av(c => Math.log(c.raw))); a.gap = av(c => c.gap); a.cf = av(c => c.cf); a.fl = av(c => c.fl) / 100; a.unl = av(c => c.u.exp); a.ap = av(c => c.u.ap); a.up = av(c => c.u.up); a.sdv = av(c => c.sdv);
      const mu = av(c => c.f.mu), sd = av(c => c.f.sd), rel = av(c => c.f.rel), sdL = av(c => c.f.sdL), d = S.basis === 'real' ? S.h * A.infl : S.basis === 'usd' ? S.h * A.fx : 0;
      a.p50 = E.pct(mu - d); a.p10 = E.pct(mu - d - E.Z * sd); a.p90 = E.pct(mu - d + E.Z * sd); a.beat = E.cdf((mu - S.h * A.infl) / sd); a.bond = E.cdf((mu - S.h * Math.log(1 + A.bond)) / sd); a.out = E.cdf(rel / sdL);
      a.parts = {}; for (const k of ['nat', 'dev', 'sca', 'gap', 'cat', 'risk']) a.parts[k] = av(c => c.f.parts[k]);
      const it = {}; g.forEach((c, j) => c.f.items.forEach(([k, m]) => it[k] = (it[k] || 0) + m * W[j] / T)); a.items = Object.entries(it).sort((x, y) => Math.abs(y[1]) - Math.abs(x[1]));
      a.rep = g.reduce((b, c) => E.km(c.lon, c.lat, a.lon, a.lat) < E.km(b.lon, b.lat, a.lon, a.lat) ? c : b);
    });
  }

  /* colour */
  const hex = s => [1, 3, 5].map(i => parseInt(s.slice(i, i + 2), 16));
  const ramp = (stops, t) => { t = Math.max(0, Math.min(1, t)) * (stops.length - 1); const i = Math.min(stops.length - 2, Math.floor(t)), f = t - i; return stops[i].map((v, k) => Math.round(v + (stops[i + 1][k] - v) * f)); };
  const HEAT = ['#5a2a2c', '#96343a', '#d8463f', '#ff7a5c', '#ffb99a', '#fff0e2'].map(hex), DIV = ['#ff7a66', '#a8504a', '#57605e', '#2f8f86', '#7ff0dc'].map(hex);
  const q = (arr, p) => { const s = [...arr].sort((a, b) => a - b); return s[Math.floor(p * (s.length - 1))]; };
  const LAYERS = {
    app: { name: 'Expected appreciation', get: c => c.f.p50, st: HEAT, unit: x => sgn(x), t: () => `Appreciation over ${S.h} years, ${({ nom: 'in TT$', real: 'after inflation', usd: 'in US$' })[S.basis]}`, d: 'Median forecast from market forces alone. No planning gain is included.' },
    val: { name: 'Value today', get: c => Math.log(c.v), st: HEAT, unit: x => psf(Math.exp(x)), t: () => 'Serviced lot value, TT$ per sq ft', d: 'Modelled from dated evidence, not a valuation of any parcel.' },
    gap: { name: 'Undervalued land', get: c => c.gap, st: DIV, div: true, unit: x => x > 0 ? 'cheap ' + pc(E.pct(x)) : x < 0 ? 'dear ' + pc(-E.pct(x)) : 'fair', t: () => 'Price against fundamentals', d: 'Teal: recent price evidence sits below what access and services would support. Coral: above. Dark: no signal.' },
    unl: { name: 'Approval upside', get: c => c.u.exp, st: HEAT, unit: x => sgn(x), t: () => 'Expected uplift from approval, on raw acreage', d: 'Chance of approval multiplied by the gain. Separate from, and not added to, appreciation. Cells with almost no open, gentle land are flat.' },
    sat: { name: 'Building growth seen by satellite', get: c => c.og / 100, st: HEAT, unit: x => sgn(x, 1), t: () => 'Observed yearly growth in building count, 2016 to 2023', d: 'Observed: Google Open Buildings Temporal.' },
    cf: { name: 'Confidence', get: c => c.cf, st: HEAT, unit: x => Math.round(x) + '/100', t: () => 'How much price evidence sits nearby', d: 'Low scores mean the value is inferred from similar places.' }
  };
  let dom = [0, 1];
  const dimmed = () => $('#t_dim').checked && S.layer !== 'cf' && S.layer !== 'sat';
  const none = c => S.layer === 'unl' && (c.op < 5 || !areas[c.a].open);      // no raw land left to approve
  const dim = c => none(c) ? 1 : dimmed() ? Math.max(0, Math.min(1, (40 - c.cf) / 15)) : 0;   // 0 = shown in full, 1 = little price evidence
  const DIM = [84, 108, 102];
  function domain() { const L = LAYERS[S.layer], v = cells.filter(c => dim(c) < 1).map(L.get); if (L.div) { const m = Math.max(0.12, q(v.map(Math.abs), .97)); dom = [-m, m]; } else dom = [q(v, .03), q(v, .985)]; if (dom[1] - dom[0] < 1e-6) dom[1] = dom[0] + 1e-3; }
  const norm = c => (LAYERS[S.layer].get(c) - dom[0]) / (dom[1] - dom[0]);

  /* map */
  const { Deck, ColumnLayer, BitmapLayer, PathLayer, ScatterplotLayer, TextLayer, FlyToInterpolator } = deck;
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches, box = $('#deck'), tip = $('#tip');
  const wide = () => innerWidth > 900;
  const home = () => { const w = box.clientWidth, side = wide() ? 740 : 0; return { longitude: wide() ? -61.39 : -61.4, latitude: wide() ? 10.41 : 10.43, zoom: Math.log2(Math.max(330, w - side) / 330) + 7.95 + (wide() ? 0.06 : -0.14), pitch: S.td ? 46 : 0, bearing: S.td ? -14 : 0, maxZoom: 14, minZoom: 7.5 }; };
  const roads = M.roads, inv = cells.filter(c => c.inv);
  let ver = 0, view = home();
  function hov(o) {
    if (!o || !o.object) { tip.hidden = true; return; } let h = '';
    if (o.layer.id === 'hex') { const c = o.object; h = `<b>${esc(areas[c.a].name)}</b>${esc(LAYERS[S.layer].name)}: ${LAYERS[S.layer].unit(LAYERS[S.layer].get(c))}<br>Lot value about ${psf(c.v)} per sq ft`; }
    else if (o.layer.id === 'ev') { const e = o.object; h = `<b>${esc(e.place)}, ${esc(e.date)}</b>${psf(e.psf)} per sq ft, ${esc(e.basis)}`; }
    else if (o.layer.id === 'cat') { const k = cats[o.object.i]; h = `<b>${esc(k.name)}</b>${esc(k.status)}. ${Math.round(A.p[o.object.i] * 100)}% chance used in the model`; }
    else return; tip.innerHTML = h; tip.hidden = false; const W = box.clientWidth, top = box.offsetTop; tip.style.left = Math.min(o.x + 14, W - 280) + 'px'; tip.style.top = (top + Math.max(8, o.y - 20)) + 'px';
  }
  function layers() {
    const L = LAYERS[S.layer];
    return [
      new BitmapLayer({ id: 'relief', bounds: M.relief, image: 'data/relief.webp' }),
      new ColumnLayer({ id: 'hex', data: inv, diskResolution: 6, radius: 286, angle: 0, extruded: S.td, pickable: true, autoHighlight: true, highlightColor: [255, 255, 255, 120],
        getPosition: c => [c.lon, c.lat], getElevation: c => S.td ? 60 + (1 - .85 * dim(c)) * Math.max(0, Math.min(1.15, L.div ? Math.abs(norm(c) - .5) * 2 : norm(c))) ** 1.5 * 5200 : 0,
        getFillColor: c => { const m = dim(c) * .85, k = ramp(L.st, norm(c)).map((x, i) => Math.round(x + (DIM[i] - x) * m)); return [...k, S.td ? 235 : 205]; }, material: { ambient: .62, diffuse: .55, shininess: 12, specularColor: [40, 30, 30] },
        updateTriggers: { getElevation: ver, getFillColor: ver }, transitions: still ? {} : { getElevation: 450, getFillColor: 450 }, onClick: o => { if (o.object) { pick(o.object.a, o.object); if (!wide()) hov(o); } return true; } }),
      new PathLayer({ id: 'road', data: roads, getPath: d => d.p, getColor: d => d.c ? [255, 255, 255, 230] : [225, 240, 232, 90], getWidth: d => d.c ? 170 : 90, widthMinPixels: 1, getDashArray: [4, 3], parameters: { depthTest: false } }),
      $('#t_cat').checked && new ScatterplotLayer({ id: 'cat', data: cats.map((k, i) => ({ i, pos: k.pts[Math.floor(k.pts.length / 2)] })).filter(d => A.on[d.i] && cats[d.i].road == null), getPosition: d => [...d.pos, 900], getRadius: 7, radiusUnits: 'pixels', getFillColor: d => cats[d.i].eff < 0 ? [10, 20, 20, 240] : [255, 255, 255, 245], stroked: true, getLineColor: d => cats[d.i].eff < 0 ? [255, 255, 255, 255] : [6, 42, 43, 255], lineWidthMinPixels: 2, pickable: true, billboard: true, updateTriggers: { data: ver }, parameters: { depthTest: false }, onClick: o => { const d = cats[o.object.i].pts[0]; pick(nearest(d)); return true; } }),
      $('#t_ev').checked && new ScatterplotLayer({ id: 'ev', data: comps, getPosition: d => [d.lon, d.lat, 700], getRadius: 5, radiusUnits: 'pixels', getFillColor: [127, 240, 220, 235], stroked: true, getLineColor: [6, 42, 43], lineWidthMinPixels: 1.5, pickable: true, billboard: true, parameters: { depthTest: false } }),
      S.sel && new ScatterplotLayer({ id: 'sel', data: [S.cell || S.sel.rep], getPosition: c => [c.lon, c.lat, 0], getRadius: 1500, stroked: true, filled: false, getLineColor: [255, 255, 255, 255], lineWidthMinPixels: 2.5, parameters: { depthTest: false } }),
      new TextLayer({ id: 'txt', data: M.labels, getPosition: d => [d.lon, d.lat, S.td ? 2600 : 0], getText: d => d.n, getSize: d => d.s, getColor: [255, 255, 255, 255], fontFamily: 'Archivo, Arial, sans-serif', fontWeight: 650, outlineWidth: 5, outlineColor: [4, 30, 31, 235], fontSettings: { sdf: true, radius: 14 }, characterSet: 'auto', parameters: { depthTest: false } })
    ].filter(Boolean);
  }
  let map;
  try {
    map = new Deck({ parent: box, initialViewState: view, controller: { scrollZoom: { speed: .012, smooth: true }, touchRotate: true, inertia: true }, layers: [], getCursor: ({ isHovering }) => isHovering ? 'pointer' : 'grab', onHover: hov, onClick: o => { }, onViewStateChange: ({ viewState }) => { view = viewState; } });
  } catch (e) { load.textContent = 'This browser cannot draw the 3D map. The rankings and thesis below still work.'; }
  const draw = () => { ver++; map && map.setProps({ layers: layers() }); };
  const fly = v => { if (map) map.setProps({ initialViewState: { ...view, ...v, transitionDuration: still ? 0 : 900, transitionInterpolator: still ? undefined : new FlyToInterpolator() } }); };
  const nearest = ([x, y]) => areas.reduce((b, a, i) => a.ok && E.km(a.lon, a.lat, x, y) < b[1] ? [i, E.km(a.lon, a.lat, x, y)] : b, [0, 1e9])[0];

  /* legend */
  function legend() {
    const L = LAYERS[S.layer]; $('#lg').innerHTML = `<b>${esc(L.t())}</b><div class="bar" style="background:linear-gradient(90deg,${L.st.map(c => `rgb(${c})`).join()})"></div><div class="tick num"><span>${L.unit(dom[0])}</span><span>${L.unit((dom[0] + dom[1]) / 2)}</span><span>${L.unit(dom[1])}</span></div><p>${esc(L.d)}${dimmed() ? ' Flat grey-green: too little price evidence nearby to rank with confidence.' : ''}</p>${$('#t_cat').checked ? '<p>White dots are projects that lift nearby value. Dark dots lower it. White lines are planned highways.</p>' : ''}`;
  }

  /* detail card */
  const PART = { nat: 'National market', dev: 'New building nearby', sca: 'Scarce buildable land', gap: 'Catch-up to fair value', cat: 'Projects', risk: 'Flood, coast and crime' };
  function fan(at, w) {
    const h = 178, L = 54, R = 54, T = 12, B = 24, hs = [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12, 13, 14, 15], f = hs.map(t => t ? at(t) : { p10: 0, p50: 0, p90: 0 });
    const y1 = Math.max(...f.map(k => k.p90)) * 1.04, y0 = Math.min(0, ...f.map(k => k.p10)) * 1.06, X = t => L + t / 15 * (w - L - R), Y = v => T + (y1 - v) / (y1 - y0) * (h - T - B);
    const P = k => f.map((d, i) => `${X(i).toFixed(1)},${Y(d[k]).toFixed(1)}`), st = y1 > 3 ? 1 : y1 > 1.4 ? .5 : .25; let g = '';
    for (let v = 0; v < y1; v += st) g += `<line x1="${L}" x2="${w - R}" y1="${Y(v)}" y2="${Y(v)}" stroke="#ffffff22"/><text x="${L - 6}" y="${Y(v) + 4}" text-anchor="end">${v ? sgn(v) : '0%'}</text>`;
    const e = f[15];
    return `<svg viewBox="0 0 ${w} ${h}" class="chart" role="img" aria-label="Forecast range over 15 years"><g style="--mut:#a9c4bd">${g}</g><polygon points="${P('p90').join(' ')} ${P('p10').reverse().join(' ')}" fill="#ff7a66" opacity=".22"/><polyline points="${P('p50').join(' ')}" fill="none" stroke="#ff7a66" stroke-width="2.5"/>${[5, 10, 15].map(t => `<text x="${X(t)}" y="${h - 6}" text-anchor="middle" style="fill:#a9c4bd">${M.year + t}</text><circle cx="${X(t)}" cy="${Y(f[t].p50)}" r="${t === S.h ? 6 : 4}" fill="#ff7a66" stroke="#062a2b" stroke-width="2"/>`).join('')}<text x="${w - R + 6}" y="${Y(e.p90) + 5}" style="fill:#a9c4bd">${sgn(e.p90)}</text><text x="${w - R + 6}" y="${Y(e.p50) + 5}" style="fill:#fff;font-weight:650">${sgn(e.p50)}</text><text x="${w - R + 6}" y="${Y(e.p10) + 5}" style="fill:#a9c4bd">${sgn(e.p10)}</text></svg>`;
  }
  function areaAt(a, t) {                               // same weighted average as the headline, at any horizon
    let m = 0, s = 0, T = 0; for (const c of a.cells) { const g = E.growth(c, t, A); m += c.w * g.mu; s += c.w * g.sd; T += c.w; }
    m = m / T - (S.basis === 'real' ? t * A.infl : S.basis === 'usd' ? t * A.fx : 0); s /= T; return { p10: E.pct(m - E.Z * s), p50: E.pct(m), p90: E.pct(m + E.Z * s) };
  }
  function card() {
    const a = S.sel; if (!a) return; const c = S.cell || a.rep, f = S.cell ? c.f : a, parts = f.parts, mx = Math.max(...Object.values(parts).map(Math.abs), .05);
    const near = comps.map(e => [e, E.km(e.lon, e.lat, c.lon, c.lat)]).filter(e => e[1] < 9).sort((x, y) => x[1] - y[1]).slice(0, 5);
    const v = S.cell ? c.v : a.v, raw = S.cell ? c.raw : a.raw, cf = S.cell ? c.cf : a.cf, sdv = S.cell ? c.sdv : a.sdv, u = S.cell ? c.u : { ap: a.ap, up: a.up, exp: a.unl }, it = (S.cell ? c.f.items.slice().sort((x, y) => Math.abs(y[1]) - Math.abs(x[1])) : a.items).slice(0, 3);
    const bn = { nom: 'in TT$', real: 'after inflation', usd: 'in US$' }[S.basis];
    $('#card').innerHTML = `<h2>${esc(a.name)}</h2><p class="sub">${esc(M.regions[a.r])}. ${S.cell ? 'Selected 500 m cell' : 'Average of buildable cells'}</p>
<div class="big num"><div><b>${sgn(f.p50)}</b><span>${S.h}-year appreciation, ${bn}</span></div><div><b>${psf(v)}</b><span>per sq ft today, serviced lot<br>(${psf(v * Math.exp(-E.Z * sdv))} to ${psf(v * Math.exp(E.Z * sdv))})</span></div></div>
<p class="sub num">Range ${sgn(f.p10)} to ${sgn(f.p90)}. Chance of beating inflation ${pc(f.beat)}, the average Trinidad area ${pc(f.out)}, a ${pc(A.bond, 1)} government bond ${pc(f.bond)}.</p>
${fan(S.cell ? t => E.forecast(c, t, A, S.basis) : t => areaAt(a, t), $('#card').clientWidth - 42)}
<h3>What drives the ${S.h}-year forecast</h3><div class="drv num">${Object.entries(PART).map(([k, n]) => { const x = parts[k], w = Math.abs(x) / mx * 50; return `<span>${n}</span><i><u style="${x < 0 ? `right:50%;width:${w}%;background:#7ff0dc` : `left:50%;width:${Math.max(w, .8)}%;background:#ff7a66`}"></u></i><span>${sgn(E.pct(x), Math.abs(x) < .1 ? 1 : 0)}</span>`; }).join('')}</div>
${it.length ? `<h3>Projects in this forecast</h3><ul>${it.map(([k, m]) => `<li>${esc(cats[k].name)}: ${sgn(E.pct(m), 1)} at ${Math.round(A.p[k] * 100)}% chance</li>`).join('')}</ul>` : ''}
<h3>If you buy raw land and win approval</h3><ul class="num"><li>${a.open >= 100 ? `Open, gentle land in ${esc(a.name)}: about ${a.open.toLocaleString('en')} acres by satellite` : `Little raw land is left in ${esc(a.name)}, so these figures are mostly theoretical`}</li><li>Raw acreage today: about ${psf(raw)} per sq ft (${money(raw * 43560)} an acre)</li><li>Value once approved: ${sgn(u.up)}. Chance of approval used: ${pc(u.ap)}</li><li>Expected gain after failed attempts: ${sgn(u.exp)}</li></ul>
<h3>Price evidence within 9 km</h3>${near.length ? `<ul class="num">${near.map(([e, d]) => `<li><a href="${esc(e.url)}" target="_blank" rel="noopener">${esc(e.place)}, ${esc(e.date)}</a>: ${psf(e.psf)} per sq ft, ${esc(e.basis)}, ${esc(e.cls)}, ${d.toFixed(1)} km</li>`).join('')}</ul>` : '<p class="sub">None found. The value here is inferred from similar places.</p>'}
<p style="margin:14px 0 0"><span class="tag o">Observed: evidence, satellite, roads</span><span class="tag m">Modelled: value, forecast</span><span class="tag a">Assumed: chances, build cost</span></p><p class="sub" style="margin:4px 0 0">Confidence ${Math.round(cf)}/100${(S.cell ? c.fl / 100 : a.fl) > .45 ? '. Low-lying ground near a river: get a drainage report.' : '.'}</p>`;
  }
  function pick(i, cell) { S.sel = areas[i]; S.cell = cell || null; card(); draw(); charts(); if (!cell) fly({ longitude: S.sel.lon + (wide() ? .02 : 0), latitude: S.sel.lat, zoom: 11 }); }

  /* ranking */
  function rank() {
    const reg = $('#r_reg').value, mc = +$('#r_cf').value, by = $('#r_by').value, bud = +$('#r_bud').value || 1e12;
    const key = { p50: a => a.p50, p10: a => a.p10, out: a => a.out, gap: a => a.gap, unl: a => a.unl }[by];
    const R = areas.filter(a => a.ok && a.cf >= mc && (reg === '' || a.r === +reg) && a.v * 5000 <= bud && (by !== 'unl' || a.open >= 100)).sort((a, b) => key(b) - key(a)); $('#r_n').textContent = `${R.length} of ${areas.length} areas`;
    const T = R.slice(0, S.all ? 999 : 20), hi = Math.max(...T.map(a => a.p90), .1), lo = Math.min(0, ...T.map(a => a.p10)), X = v => ((v - lo) / (hi - lo) * 100).toFixed(1) + '%';
    const drv = a => { const e = Object.entries(a.parts).filter(k => k[0] !== 'nat').sort((x, y) => y[1] - x[1])[0]; return e[1] <= .01 ? 'National market only' : e[0] === 'cat' && a.items[0] ? cats[a.items[0][0]].short : PART[e[0]]; };
    $('#rank tbody').innerHTML = T.map((a, i) => `<tr data-i="${areas.indexOf(a)}"><td class="num">${i + 1}</td><td><button type="button">${esc(a.name)}</button></td><td class="r num">${psf(a.v)}</td><td class="r num"><b>${sgn(a.p50)}</b></td><td class="hs" style="width:26%"><div class="rng"><s style="left:${X(0)}"></s><i style="left:${X(a.p10)};width:${((a.p90 - a.p10) / (hi - lo) * 100).toFixed(1)}%"></i><u style="left:${X(a.p50)}"></u></div></td><td class="r num hs">${pc(a.out)}</td><td class="r num hs">${pc(a.bond)}</td><td class="r num">${a.open >= 100 ? sgn(a.unl) : 'Little raw land'}</td><td class="r num hs">${Math.round(a.cf)}</td><td class="hs">${esc(drv(a))}</td></tr>`).join('') || '<tr><td colspan="10">No area meets these filters. Raise the budget or accept less price evidence.</td></tr>';
    $('#r_all').textContent = S.all ? 'Show the top 20' : `Show all ${R.length}`; $('#r_h').textContent = `${S.h} years`; $('#r_b').textContent = pc(A.bond, 1); S.rows = R;
  }

  /* assumptions */
  const SL = [['infl', 'Inflation', 0, .08, .0025, 1, 'per year'], ['real', 'Land growth above inflation', -.03, .05, .0025, 1, 'per year, national'], ['fx', 'TT$ slide against US$', 0, .08, .0025, 1, 'per year'], ['wCat', 'Weight on projects', 0, 2, .05, 0], ['wSca', 'Weight on scarce land', 0, 3, .05, 0], ['wDev', 'Weight on new building nearby', 0, 3, .05, 0], ['wGap', 'Weight on catch-up to fair value', 0, 2, .05, 0], ['wRisk', 'Weight on flood, coast and crime', 0, 3, .05, 0], ['sN', 'Size of booms and busts', .2, 1, .05, 0, 'national swing, log scale. 0.65 matches 1971 to 2017'], ['bond', 'Government bond to compare against', .02, .12, .0025, 1, '15-year yield, September 2026: 6.8%']];
  const UL = [['infra', 'Roads, drains, water and power', 10, 120, 1, 2, 'TT$ per saleable sq ft'], ['yield', 'Land left to sell', .4, .8, .01, 1, 'after roads and open space'], ['years', 'Years to approval and service', 1, 8, .5, 3], ['irr', 'Developer return required', .06, .3, .01, 1, 'per year'], ['apMult', 'Approval odds multiplier', 0, 1.6, .05, 0]];
  const shw = (v, k) => k === 1 ? pc(v, v < .1 || v % .01 > 1e-9 ? 2 : 0).replace(/\.00%/, '%').replace(/0%$/, m => '0%') : k === 2 ? 'TT$' + v : k === 3 ? v + ' yr' : v.toFixed(2);
  const sl = (pre, o, [k, n, a, b, s, m, h]) => `<div class="sl"><label for="${pre}${k}">${n}<output class="num" id="${pre}${k}_o">${shw(o[k], m)}</output></label><input type="range" id="${pre}${k}" min="${a}" max="${b}" step="${s}" value="${o[k]}">${h ? `<small>${h}</small>` : ''}</div>`;
  function assume() {
    $('#as').innerHTML = `<h3>Scenario</h3><div class="seg" id="scn">${Object.entries(M.scenarios).map(([k, s]) => `<button type="button" data-k="${k}" aria-pressed="${A.scn === k}">${esc(s.name)}</button>`).join('')}</div><p class="note" style="color:var(--mutDeep);font-size:13px" id="scn_d">${esc(M.scenarios[A.scn]?.d || 'Custom settings')}</p>${SL.map(x => sl('a_', A, x)).join('')}<h3>Approval economics</h3>${UL.map(x => sl('u_', U, x)).join('')}<h3>Projects and their odds</h3><p style="font-size:13px;color:var(--mutDeep);margin:0 0 6px">My judgement from the project record. Change any you disagree with.</p>${cats.map((k, i) => `<div class="cat"><input type="checkbox" id="c${i}" data-i="${i}" ${A.on[i] ? 'checked' : ''}><label for="c${i}">${esc(k.name)}</label><span class="num"><input type="number" aria-label="Chance for ${esc(k.name)}, percent" id="p${i}" data-i="${i}" min="0" max="100" step="5" value="${Math.round(A.p[i] * 100)}"> %</span></div>`).join('')}<p style="margin:16px 0 0"><button class="btn q" id="rst" type="button">Reset to defaults</button></p>`;
  }
  let tmr; const save = () => { store.set('assume', A); store.set('unlock', U); };
  function refresh(full) { cancelAnimationFrame(tmr); tmr = requestAnimationFrame(() => { compute(); domain(); legend(); draw(); card(); rank(); charts(); if (full) assume(); save(); }); }
  $('#as').addEventListener('input', e => {
    const t = e.target, id = t.id;
    if (id.startsWith('a_') || id.startsWith('u_')) { const k = id.slice(2), o = id[0] === 'a' ? A : U, d = (id[0] === 'a' ? SL : UL).find(x => x[0] === k); o[k] = +t.value; $('#' + id + '_o').textContent = shw(o[k], d[5]); if (id[0] === 'a') { A.scn = ''; $$('#scn button').forEach(b => b.setAttribute('aria-pressed', false)); $('#scn_d').textContent = 'Custom settings'; } }
    else if (id[0] === 'c') A.on[+t.dataset.i] = t.checked; else if (id[0] === 'p') A.p[+t.dataset.i] = Math.max(0, Math.min(100, +t.value || 0)) / 100; refresh();
  });
  $('#as').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; if (b.id === 'rst') { A = fresh(); U = { ...M.unlock }; refresh(true); } else if (b.dataset.k) { const s = M.scenarios[b.dataset.k]; A = { ...fresh(), ...s.a, scn: b.dataset.k }; if (s.pm) A.p = cats.map(k => Math.min(.98, k.p * (s.pm[k.cat] ?? s.pm.all ?? 1))); refresh(true); } });

  /* own comps */
  function mine() { $('#mine').innerHTML = S.mine.length ? S.mine.map((o, i) => `<div class="cat"><span></span><span>${esc(o.name)}: ${psf(o.psf)} per sq ft</span><button class="btn q" style="min-height:34px;padding:0 10px" data-i="${i}" type="button">Remove</button></div>`).join('') : '<p style="font-size:14px;color:var(--mutDeep)">None added yet. Saved only in this browser.</p>'; }
  $('#cf').addEventListener('submit', e => { e.preventDefault(); const a = areas[+$('#m_a').value], p = +$('#m_p').value, s = +$('#m_s').value; if (!(p > 0 && s > 0)) { $('#m_e').textContent = 'Enter a price and a size above zero.'; return; } $('#m_e').textContent = ''; S.mine.push({ name: a.name, lon: a.lon, lat: a.lat, psf: p / s, cls: $('#m_c').value }); store.set('comps', S.mine); applyMine(); mine(); $('#cf').reset(); refresh(); });
  $('#mine').addEventListener('click', e => { const b = e.target.closest('button'); if (b) { S.mine.splice(+b.dataset.i, 1); store.set('comps', S.mine); applyMine(); mine(); refresh(); } });

  /* wiring */
  $('#lay').innerHTML = Object.entries(LAYERS).map(([k, l]) => `<label><input type="radio" name="lay" id="l_${k}" value="${k}" ${k === S.layer ? 'checked' : ''}>${l.name}</label>`).join('');
  $('#lay').addEventListener('change', e => { S.layer = e.target.value; domain(); legend(); draw(); });
  const press = (el, b) => el.querySelectorAll('button').forEach(x => x.setAttribute('aria-pressed', x === b));
  $$('.hz').forEach(el => el.addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; S.h = +b.dataset.v; $$('.hz').forEach(z => press(z, z.querySelector(`[data-v="${S.h}"]`))); refresh(); }));
  $('#bs').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; S.basis = b.dataset.v; press($('#bs'), b); refresh(); });
  $('.tabs').addEventListener('click', e => { const b = e.target.closest('button'); if (!b) return; $$('.tabs button').forEach(x => { const on = x === b; x.setAttribute('aria-selected', on); $('#' + x.dataset.t).hidden = !on; }); });
  $('#t_cat').addEventListener('change', () => { legend(); draw(); }); $('#t_dim').addEventListener('change', () => { domain(); legend(); draw(); }); $('#t_ev').addEventListener('change', draw);
  $('#v3').addEventListener('click', () => { S.td = !S.td; $('#v3').textContent = S.td ? 'Flat view' : '3D view'; draw(); fly({ pitch: S.td ? 46 : 0, bearing: S.td ? -14 : 0 }); });
  $('#vh').addEventListener('click', () => fly(home()));
  $('#names').innerHTML = areas.map(a => `<option value="${esc(a.name)}">`).join('');
  $('#find').addEventListener('change', e => { const t = e.target.value.trim().toLowerCase(), i = areas.findIndex(a => a.ok && a.name.toLowerCase() === t), j = i >= 0 ? i : areas.findIndex(a => a.ok && a.name.toLowerCase().includes(t)); if (t && j >= 0) pick(j); });
  $('#m_a').innerHTML = areas.map((a, i) => `<option value="${i}">${esc(a.name)}</option>`).join('');
  $('#r_reg').innerHTML = '<option value="">All of Trinidad</option>' + M.regions.map((r, i) => `<option value="${i}">${esc(r)}</option>`).join('');
  ['#r_reg', '#r_cf', '#r_by', '#r_bud'].forEach(s => $(s).addEventListener('change', rank)); $('#r_all').addEventListener('click', () => { S.all = !S.all; rank(); });
  $('#rank').addEventListener('click', e => { const r = e.target.closest('tr[data-i]'); if (r) { pick(+r.dataset.i); $('#map').scrollIntoView({ behavior: still ? 'auto' : 'smooth' }); } });
  $('#copy').addEventListener('click', async () => { const t = 'area,ttd_per_sqft,p10,p50,p90,chance_beats_average_area,chance_beats_bond,approval_upside,open_acres,confidence\n' + S.rows.map(a => [`"${a.name}"`, a.v.toFixed(1), a.p10.toFixed(3), a.p50.toFixed(3), a.p90.toFixed(3), a.out.toFixed(2), a.bond.toFixed(2), a.unl.toFixed(2), a.open, Math.round(a.cf)].join()).join('\n'); try { await navigator.clipboard.writeText(t); $('#copy').textContent = 'Copied'; } catch { $('#copy').textContent = 'Copy was blocked'; } setTimeout(() => $('#copy').textContent = 'Copy as CSV', 1800); });
  addEventListener('claude:export', e => e.detail.setRows('#rank', S.rows.map((a, i) => ({ Rank: i + 1, Area: a.name, 'TT$ per sq ft': a.v.toFixed(0), Low: sgn(a.p10), Median: sgn(a.p50), High: sgn(a.p90), 'Beats average area': pc(a.out), 'Beats bond': pc(a.bond), 'Approval upside': a.open >= 100 ? sgn(a.unl) : 'Little raw land', Confidence: Math.round(a.cf) }))));

  const charts = () => self.Report && self.Report({ BT, M, areas, cells, comps, cats, A, U, S, E, sgn, pc, psf, money, esc, $ });
  applyMine(); compute(); domain(); legend(); assume(); mine(); rank(); draw();
  S.sel = S.rows[0] || areas[30]; card(); draw(); charts(); load.hidden = true;
  const ro = new ResizeObserver(() => { card(); charts(); }); ro.observe($('.links'));
  h0?.ready?.(d => {                                    // put the view back after a new version loads
    if (!d || !d.h || !LAYERS[d.layer]) return; S.layer = d.layer; S.h = d.h; S.basis = d.basis; if (areas[d.sel]) S.sel = areas[d.sel];
    $('#l_' + d.layer).checked = true; $$('.hz').forEach(z => press(z, z.querySelector(`[data-v="${S.h}"]`))); press($('#bs'), $(`#bs [data-v="${S.basis}"]`)); refresh();
  });
  h0?.snapshot?.(() => ({ layer: S.layer, h: S.h, basis: S.basis, sel: areas.indexOf(S.sel) }));
  self.TT = { S, A, areas, cells, compute, E, U: () => U };
})();
