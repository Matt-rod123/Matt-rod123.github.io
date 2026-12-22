/* The figures. Each one has draw(host) and table(); State holds the slider settings. */
window.State = { leak: 2011, believe: 25, bench: null, race: null, runs: 4000 };
(function (C, T, M, S) {
  "use strict";
  var V = T.v, A = T.annual, num = C.num, sg = C.signed;
  var INK = "var(--ink)", MOVE = "var(--move)", HELP = "var(--help)", OCHRE = "var(--ochre)", PLUM = "var(--plum)", MUTE = "var(--mute)", MUTE2 = "var(--mute2)";
  S.bench = Object.assign({}, M.BENCH_DEFAULT);
  S.race = Object.assign({}, M.RACE_DEFAULT);

  function by(s) { var o = {}; s.forEach(function (r) { o[r[0]] = r[1]; }); return o; }
  function mean(a) { return a.reduce(function (x, y) { return x + y; }, 0) / a.length; }
  function last(a) { return a[a.length - 1]; }
  function clamp(x, a, b) { return Math.max(a, Math.min(b, x)); }
  function id(v) { return String(v); }
  /* year labels: two digits when each has less than 40 pixels; a step that keeps labels apart */
  function yr(px) { return px < 40 ? function (v) { return "’" + String(v).slice(2); } : id; }
  function gapYears(px, need) { return [1, 2, 3, 4, 6].filter(function (s) { return s * px >= (need || 40); })[0] || 6; }
  function fit(s, w, px, wt) { if (C.width(s, px, wt) <= w) return s; while (s.length > 3 && C.width(s + "…", px, wt) > w) s = s.slice(0, -1); return s.trim() + "…"; }
  function yq(q) { return +q.slice(0, 4) + (+q.slice(5) - 1) / 4; }
  function qname(q) { return ["Jan–Mar", "Apr–Jun", "Jul–Sep", "Oct–Dec"][+q.slice(5) - 1] + " " + q.slice(0, 4); }
  var MON = "January February March April May June July August September October November December".split(" ");
  function mname(m) { return MON[+m.slice(5) - 1] + " " + m.slice(0, 4); }
  function ym(m) { return +m.slice(0, 4) + (+m.slice(5) - .5) / 12; }

  /* ================================================================ held prices, moving quantities */
  var held = (function () {
    var g = {}, sum = {};
    T.gas.months.forEach(function (m, i) { var y = +m.slice(0, 4); (g[y] = g[y] || []).push(T.gas.production[i]); });
    Object.keys(g).forEach(function (y) { sum[y] = mean(g[y]); });
    function idx(o, base) { var b = o[base], r = {}; Object.keys(o).forEach(function (y) { if (+y >= base && +y <= 2026) r[y] = 100 * o[y] / b; }); return r; }
    var jobs = {}; T.jobs.forEach(function (r) { jobs[r[0]] = r[1]; });
    var res = by(A.reserves_total); res[2026] = V.res_now * 1000;
    var flat = {}; for (var y = 2014; y <= 2026; y++) flat[y] = 100;
    return [
      { n: "US dollar", s: "US dollar", d: idx(by(A.exchange_rate), 2014), held: true },
      { n: "Water and electricity rates", s: "Water, power", d: flat, held: true },
      { n: "Jobs", s: "Jobs", d: idx(jobs, 2014) },
      { n: "Real GDP", s: "Real GDP", d: idx(by(A.gdp_real_2015usd), 2014) },
      { n: "Dollars sold to the public", s: "Dollars sold", d: idx(by(A.fx_sales_public), 2015) },
      { n: "Gas output", s: "Gas output", d: idx(sum, 2014) },
      { n: "Foreign reserves", s: "Reserves", d: idx(res, 2014) }
    ];
  })();
  C.add("held", {
    draw: function (h) {
      var nar = h.clientWidth < 640, H = nar ? 430 : clamp(h.clientWidth * .355, 390, 455);
      var f = C.frame(h, H, { l: 34, r: nar ? 122 : 226, t: 14, b: 28 });
      var x = C.lin(2014, 2026, f.x0, f.x1), y = C.lin(40, 110, f.y0, f.y1);
      C.yAxis(f, y, [40, 60, 80, 100], id);
      C.xAxis(f, x, C.range(2014, 2026, gapYears((f.x1 - f.x0) / 12)), id);
      var tags = [];
      held.slice().reverse().forEach(function (s) {
        var ks = Object.keys(s.d).map(Number).sort(), pts = [], prev = null;
        ks.forEach(function (k) { pts.push([x(k), y(s.d[k])]); });
        C.line(f, pts, { c: s.held ? INK : MOVE, w: s.held ? 6 : 2.5, cap: s.held ? "butt" : "round" });
        var e = last(pts);
        tags.push({ x: e[0], y: e[1], c: s.held ? INK : MOVE, r: s.held ? 6 : 5, v: num(last(ks.map(function (k) { return s.d[k]; }))), name: nar ? s.s : s.n, strong: s.held });
      });
      C.ends(f, tags, { gap: 20 });
      if (!nar) C.text(f, x(2021), (y(100) + y(105.4)) / 2 + 1, "Water last changed in 1993, electricity in 2009", { anchor: "middle", base: "central" });
      C.reader(f, C.range(2014, 2026, 1).map(function (k) {
        var on = held.filter(function (s) { return s.d[k] != null; });
        return { x: x(k), head: String(k) + (k === 2026 ? ", latest" : ""), rows: on.map(function (s) { return [num(s.d[k], 1), s.n, s.held ? INK : MOVE]; }), dots: on.map(function (s) { return [x(k), y(s.d[k]), s.held ? INK : MOVE]; }) };
      }));
    },
    table: function () {
      return { head: ["Year"].concat(held.map(function (s) { return s.n; })), rows: C.range(2014, 2026, 1).map(function (k) { return [String(k)].concat(held.map(function (s) { return s.d[k] == null ? null : +s.d[k].toFixed(1); })); }) };
    }
  });

  /* ================================================================ prices against volumes */
  var shock = [
    ["LNG", "Japan-Korea marker", V.px_jkm_q2, V.vol_lng_q2], ["Ammonia", "", V.px_ammonia_q2, V.vol_ammonia_q2], ["Methanol", "", V.px_methanol_q2, V.vol_methanol_q2],
    ["Urea", "", V.px_urea_q2, -100], ["All energy", "price index; gas output", V.px_ecpi_q2, V.gas_q2_change]
  ];
  C.add("shock", {
    draw: function (h) {
      var nar = h.clientWidth < 560, L = nar ? 0 : 168, rh = nar ? 78 : 68, f = C.frame(h, 26 + rh * shock.length + 8, { l: L, r: 44, t: 26, b: 8 });
      var x = C.lin(-104, 104, f.x0, f.x1), z = x(0);
      [-100, -50, 50, 100].forEach(function (v) { C.rule(f, x(v), f.y1 - 4, x(v), f.y0); C.text(f, x(v), f.y1 - 12, sg(v), { anchor: "middle" }); });
      var stops = [];
      shock.forEach(function (r, i) {
        var top = f.y1 + i * rh + (nar ? 24 : 12), y = top;
        if (nar) C.text(f, 0, top - 7, r[0], { cls: "lg" });
        else { C.text(f, 0, top + 14, r[0], { cls: "lg" }); if (r[1]) C.text(f, 0, top + 32, r[1]); }
        [[r[2], INK, "price"], [r[3], MOVE, "output"]].forEach(function (b) {
          var a = Math.min(z, x(b[0])), w = Math.abs(x(b[0]) - z);
          C.bar(f, a, y, w, 20, b[1], b[0] < 0 ? "left" : "right");
          var lab = sg(b[0], Math.abs(b[0]) < 10 ? 1 : 0) + "%", lw = C.width(lab, 13, 600) + 8;
          var outL = b[0] < 0 && a - lw > f.x0;
          C.text(f, b[0] < 0 ? (outL ? a - 6 : z + 6) : a + w + 6, y + 10.5, lab, { cls: "lb halo", base: "central", anchor: outL ? "end" : "start" });
          stops.push({ x: b[0] < 0 ? a : a + w, y: y, box: [a, y, w, 20], hit: [0, y, f.W, 21], r: stops.length, c: 0, head: r[0] + ", " + b[2], rows: [[sg(b[0], 1) + "%", "on April–June 2025", b[1]]] });
          y += 22;
        });
      });
      C.rule(f, z, f.y1 - 4, z, f.y0, { c: MUTE2 });
      C.key(h, [["Price", INK], ["Output", MOVE]]);
      C.reader(f, stops, { by: "xy" });
    },
    table: function () { return { head: ["Product", "Price, % change", "Output, % change"], rows: shock.map(function (r) { return [r[0], +r[2].toFixed(1), +r[3].toFixed(1)]; }) }; }
  });

  /* ================================================================ exports and dollar sales */
  C.add("scatter", {
    draw: function (h) {
      var nar = h.clientWidth < 520, X = by(A.exports_gs), B = by(A.fx_purchases_public), ks = Object.keys(B).map(Number);
      var lx = ks.map(function (k) { return Math.log(X[k] / 1000); }), ly = ks.map(function (k) { return Math.log(B[k] / 1000); });
      var mx = mean(lx), my = mean(ly), sxy = 0, sxx = 0;
      lx.forEach(function (v, i) { sxy += (v - mx) * (ly[i] - my); sxx += (v - mx) * (v - mx); });
      var b = sxy / sxx, a = my - b * mx;
      var f = C.frame(h, nar ? 380 : 450, { l: 34, r: 16, t: 18, b: 48 });
      var x = C.log(6, 20, f.x0, f.x1), y = C.log(3, 7, f.y0, f.y1);
      C.yAxis(f, y, [3, 4, 5, 6, 7], id);
      C.xAxis(f, x, nar ? [6, 8, 12, 16, 20] : [6, 8, 10, 12, 14, 16, 18, 20], id);
      C.text(f, f.x1, f.H - 6, "Exports, US$ bn", { anchor: "end" });
      C.text(f, f.x0 + 6, f.y1 - 4, "Dollars sold to banks, US$ bn", { cls: "halo" });
      /* what one-for-one would look like, through the same mean point */
      var one = function (v) { return Math.exp(my) * v / Math.exp(mx); }, hi = 7 / Math.exp(my) * Math.exp(mx), lo = 3 / Math.exp(my) * Math.exp(mx);
      C.line(f, [[x(lo), y(3)], [x(hi), y(7)]], { c: MUTE2, w: 1.5, dash: "5 4" });
      C.line(f, [[x(6.2), y(Math.exp(a + b * Math.log(6.2)))], [x(19), y(Math.exp(a + b * Math.log(19)))]], { c: INK, w: 2 });
      var ang = Math.atan2(y(7) - y(3), x(hi) - x(lo)) * 180 / Math.PI, tx = x(lo) + (x(hi) - x(lo)) * .8, ty = y(3) + (y(7) - y(3)) * .8;
      C.text(f, tx, ty - 9, "One for one", { anchor: "middle", transform: "rotate(" + ang + " " + tx + " " + ty + ")", cls: "halo" });
      C.text(f, nar ? f.x1 : x(19), nar ? y(4.4) : y(Math.exp(a + b * Math.log(15.4))) + 20, "Actual: " + num(b, 2) + " for one", { anchor: "end", cls: "lb halo" });
      var off = { 2015: [0, -13], 2016: [0, 21], 2017: [0, 21], 2018: null, 2019: nar ? [-12, 1] : [-6, -13], 2020: [14, 4], 2021: [13, 10, "2018, 2021 and 2025"], 2022: [0, -13], 2023: [13, 1], 2024: [-12, 1], 2025: null };
      var stops = ks.map(function (k) {
        var px = x(X[k] / 1000), py = y(B[k] / 1000), o = off[k];
        C.dot(f, px, py, MOVE, 6);
        if (o) C.text(f, px + o[0], py + o[1], o[2] || id(k), { anchor: Math.abs(o[0]) < 1 ? "middle" : o[0] > 0 ? "start" : "end", cls: "halo" });
        return { x: px, y: py, dots: [[px, py, MOVE]], r: 0, c: k, head: id(k), rows: [["US$" + num(X[k] / 1000, 1) + "bn", "exports"], ["US$" + num(B[k] / 1000, 1) + "bn", "sold to banks"], [num(100 * B[k] / X[k]) + "%", "of exports"]] };
      });
      C.reader(f, stops, { by: "xy", reach: 60 });
    },
    table: function () { var X = by(A.exports_gs); return { head: ["Year", "Exports, US$ m", "Dollars sold to banks, US$ m", "Share, %"], rows: A.fx_purchases_public.map(function (r) { return [id(r[0]), X[r[0]], r[1], 100 * r[1] / X[r[0]]]; }) }; }
  });

  /* ================================================================ simulator 1: the dollar market */
  C.add("bench", {
    draw: function (h) {
      var p = S.bench, r = M.bench(p), R0 = M.MARKET.rate, nar = h.clientWidth < 560;
      var f = C.frame(h, nar ? 400 : 450, { l: 34, r: nar ? 12 : 20, t: 26, b: 48 });
      var top = r.rate ? clamp(Math.ceil(r.rate * 1.18), 14, 30) : 30, x = C.lin(2, 9, f.x0, f.x1), y = C.lin(5, top, f.y0, f.y1);
      C.yAxis(f, y, C.range(6, top, top > 20 ? 4 : 2), id);
      C.xAxis(f, x, C.range(2, 9, 1), id);
      C.text(f, f.x1, f.H - 6, "US$ bn a year", { anchor: "end" });
      C.text(f, f.x0 + 6, f.y1 - 10, "TT$ per US dollar");
      var D = [], U = [], rr;
      for (rr = 5; rr <= top; rr += .1) {
        var q = M.demand(rr / R0, p) / 1000, s = M.supply(rr / R0, p) / 1000;
        D.push(q >= 2 && q <= 9 ? [x(q), y(rr)] : null); U.push(s >= 2 && s <= 9 ? [x(s), y(rr)] : null);
      }
      C.rule(f, f.x0, y(R0), f.x1, y(R0), { c: "var(--ink2)", w: 1.5, dash: "5 4" });
      var d0 = M.demand(1, p) / 1000, s0 = M.supply(1, p) / 1000;
      C.line(f, [[x(s0), y(R0)], [x(Math.min(d0, 9)), y(R0)]], { c: MOVE, w: 7, cap: "butt" });
      C.line(f, U, { c: OCHRE, w: 3 }); C.line(f, D, { c: INK, w: 3 });
      /* labels go where there is room, because the sliders move everything */
      var Dp = D.filter(Boolean), Up = U.filter(Boolean), dl = last(Dp), ul = last(Up), names = [], stops = [];
      /* beside a curve, on a side where the other curve is not close enough to be mistaken for it */
      var beside = function (P, O) {
        var out = [];
        [.98, .02, .8, .6, .4, .2].forEach(function (t) {
          var q = P[Math.round(t * (P.length - 1))], o = O.reduce(function (m, v) { return Math.abs(v[1] - q[1]) < Math.abs(m[1] - q[1]) ? v : m; }), gap = o[0] - q[0];
          if (gap > 0 || gap < -76) out.push([q[0] - 10, q[1] + 14, "end"], [q[0] - 10, q[1] - 6, "end"]);
          if (gap < 0 || gap > 76) out.push([q[0] + 10, q[1] + 14, "start"], [q[0] + 10, q[1] - 6, "start"]);
        });
        return out;
      };
      if (r.r && r.rate <= top) {
        var qx = x(M.demand(r.r, p) / 1000), qy = y(r.rate);
        C.dot(f, qx, qy, INK, 8);
        names.push({ s: "Clears at TT$" + num(r.rate, 2), cls: "lg halo", at: [[qx + 16, qy - 12, "start"], [qx - 16, qy - 12, "end"], [qx + 16, qy + 20, "start"], [qx - 16, qy + 20, "end"], [f.x1, qy - 12, "end"], [f.x1, qy + 20, "end"]] });
      } else if (r.r) names.push({ s: "Clears at TT$" + num(r.rate, 2) + ", off this scale", cls: "lg halo", at: [[f.x1, f.y1 + 16, "end"], [f.x1, f.y1 + 40, "end"]] });
      var mid = x((s0 + Math.min(d0, 9)) / 2), hy = y(R0);
      names.push({ s: "Gap US$" + num(d0 - s0, 1) + "bn", cls: "lb halo", at: [[mid, hy + 22, "middle"], [f.x1, hy + 18, "end"], [mid, hy - 12, "middle"], [f.x0 + 6, hy + 18, "start"]] });
      names.push({ s: "Held at " + num(R0, 2), cls: "halo", at: [[f.x1, hy - 9, "end"], [f.x0 + 6, hy - 9, "start"], [f.x1, hy + 18, "end"]] });
      names.push({ s: "Demand", cls: "lb halo", at: beside(Dp, Up) }, { s: "Supply", cls: "lb halo", at: beside(Up, Dp) });
      C.place(f, names, Dp.concat(Up));
      for (rr = 6; rr <= top - .5; rr += .5) {
        var q1 = M.demand(rr / R0, p) / 1000, s1 = M.supply(rr / R0, p) / 1000;
        stops.push({ x: x((clamp(q1, 2, 9) + clamp(s1, 2, 9)) / 2), y: y(rr), r: stops.length, c: 0, box: null, head: "At TT$" + num(rr, 2), dots: [[x(clamp(q1, 2, 9)), y(rr), INK], [x(clamp(s1, 2, 9)), y(rr), OCHRE]],
          rows: [["US$" + num(q1, 2) + "bn", "wanted", INK], ["US$" + num(s1, 2) + "bn", "offered", OCHRE], ["US$" + num(q1 - s1, 2) + "bn", q1 > s1 ? "short" : "left over"]] });
      }
      C.key(h, [["What the public wants to buy", INK, "line"], ["What the public offers to sell", OCHRE, "line"], ["Met today mostly by the Central Bank", MOVE, "line"]]);
      C.reader(f, stops, { by: "xy", reach: 400 });
    },
    table: function () {
      var p = S.bench, R0 = M.MARKET.rate;
      return { head: ["TT$ per US$", "Wanted, US$ m", "Offered, US$ m", "Short, US$ m"], rows: [R0].concat(C.range(7, 16, .5)).map(function (r) { var q = M.demand(r / R0, p), s = M.supply(r / R0, p); return [num(r, 2), q, s, q - s]; }) };
    }
  });

  /* ================================================================ who holds the deposits */
  C.add("deposits", {
    draw: function (h) {
      var R = T.deposits, sa = 0, sm = 0; R.forEach(function (r) { sa += r[1]; sm += r[2]; });
      var f = C.frame(h, 236, { l: 0, r: 0, t: 0, b: 0 }), x = C.lin(0, 100, 0, f.W), stops = [];
      var ramp = [MUTE, MUTE, MUTE, MUTE, MUTE, MOVE];
      [[1, sa, 34, "Accounts", num(sa), function (v) { return num(v) + " accounts"; }], [2, sm, 144, "Money in them", "US$" + num(sm / 1e9, 2) + "bn", function (v) { return "US$" + num(v / 1e6) + "m"; }]].forEach(function (b, k) {
        C.text(f, 0, b[2] - 14, b[3], { cls: "lg" });
        C.text(f, f.W, b[2] - 14, b[4], { anchor: "end" });
        var at = 0;
        R.forEach(function (r, i) {
          var s = 100 * r[b[0]] / b[1], X0 = x(at), w = Math.max(2, x(at + s) - x(at) - 2);
          C.el("rect", { x: X0, y: b[2], width: w, height: 40, fill: ramp[i], rx: i === 5 ? 3 : 0 }, f.svg);
          if (w > 74) C.text(f, X0 + 8, b[2] + 20.5, num(s, 0) + "%", { base: "central", cls: i === 5 ? "on" : "lb" });
          stops.push({ x: X0 + w / 2, y: b[2], box: [X0, b[2], w, 40], r: k, c: i, head: r[0].replace(/\$/g, "US$"), rows: [[num(s, 1) + "%", "of " + (k ? "the money" : "accounts"), ramp[i]], [b[5](r[b[0]]), ""]] });
          at += s;
        });
      });
      C.text(f, f.W, 34 + 58, "Over US$500,000: " + num(R[5][1]) + " accounts, " + num(V.dep_big_n_share, 1) + "%", { anchor: "end" });
      C.text(f, x(100 - V.dep_big_share), 144 + 58, "Over US$500,000: US$" + num(R[5][2] / 1e9, 1) + "bn");
      C.reader(f, stops, { by: "xy" });
    },
    table: function () { return { head: ["Size of account, US$", "Accounts", "Money, US$ m"], rows: T.deposits.map(function (r) { return [r[0], r[1], +(r[2] / 1e6).toFixed(1)]; }) }; }
  });

  /* ================================================================ the untraced surplus */
  S.leakSum = function (from) {
    var ca = by(A.current_account), ne = by(A.net_errors_omissions), a = 0, b = 0, out = [[from - 1, 0, 0]], neg = 0;
    for (var y = from; y <= 2025; y++) { a += ca[y]; b -= ne[y]; if (ne[y] < 0) neg++; out.push([y, a / 1000, b / 1000]); }
    return { rows: out, ca: a / 1000, lost: b / 1000, n: 2026 - from, neg: neg, share: 100 * b / a };
  };
  C.add("leak", {
    draw: function (h) {
      var L = S.leakSum(S.leak), R = L.rows, nar = h.clientWidth < 520, f = C.frame(h, nar ? 340 : 400, { l: 34, r: nar ? 96 : 150, t: 12, b: 28 });
      var hi = Math.max.apply(null, R.map(function (r) { return Math.max(r[1], r[2]); })), lo = Math.min(0, Math.min.apply(null, R.map(function (r) { return Math.min(r[1], r[2]); })));
      var st = hi > 40 ? 10 : hi > 16 ? 5 : 2, x = C.lin(R[0][0], 2025, f.x0, f.x1), y = C.lin(Math.floor(lo / st) * st, Math.ceil(hi / st) * st, f.y0, f.y1);
      C.yAxis(f, y, C.range(Math.floor(lo / st) * st, Math.ceil(hi / st) * st, st), num, { base: 0 });
      var span = 2025 - R[0][0], step = gapYears((f.x1 - f.x0) / span), xs = []; for (var k = 2025; k >= R[0][0]; k -= step) xs.unshift(k);
      C.xAxis(f, x, xs, id);
      var a = R.map(function (r) { return [x(r[0]), y(r[1])]; }), b = R.map(function (r) { return [x(r[0]), y(r[2])]; }), z = R.map(function (r) { return [x(r[0]), y(0)]; });
      C.area(f, b, z, { c: MOVE, o: .14 });
      C.line(f, b, { c: MOVE, w: 3 }); C.line(f, a, { c: INK, w: 3 });
      C.ends(f, [{ x: last(a)[0], y: last(a)[1], c: INK, v: num(L.ca, 1), name: "earned" }, { x: last(b)[0], y: last(b)[1], c: MOVE, v: num(L.lost, 1), name: "untraced" }], { gap: 20 });
      C.reader(f, R.slice(1).map(function (r) { return { x: x(r[0]), head: "To the end of " + r[0], rows: [["US$" + num(r[1], 1) + "bn", "earned", INK], ["US$" + num(r[2], 1) + "bn", "untraced", MOVE]], dots: [[x(r[0]), y(r[1]), INK], [x(r[0]), y(r[2]), MOVE]] }; }));
    },
    table: function () { var ca = by(A.current_account), ne = by(A.net_errors_omissions), R = S.leakSum(S.leak).rows.slice(1); return { head: ["Year", "Current account, US$ m", "Errors and omissions, US$ m", "Earned to date, US$ bn", "Untraced to date, US$ bn"], rows: R.map(function (r) { return [id(r[0]), ca[r[0]], ne[r[0]], r[1], r[2]]; }) }; }
  });

  /* ================================================================ reserves with and without outside money */
  var loan = (function () {
    var F = T.flow, lvl = [[2020, V.res_now * 1000 - F.reduce(function (a, r) { return a + r.change; }, 0)]], cf = [[2020, lvl[0][1]]];
    F.forEach(function (r) { lvl.push([r.fy, last(lvl)[1] + r.change]); cf.push([r.fy, last(cf)[1] + r.underlying]); });
    return { lvl: lvl, cf: cf };
  })();
  C.add("loan", {
    draw: function (h) {
      var nar = h.clientWidth < 520, f = C.frame(h, nar ? 500 : 540, { l: 50, r: nar ? 100 : 158, t: 12, b: 28 }), split = 300;
      var x = C.lin(2020, 2026, f.x0 + 22, f.x1 - 26), y = C.lin(0, 8, split - 22, f.y1), y2 = C.lin(-1800, 1600, f.y0, split + 26);
      f.y0 = split - 22;
      C.yAxis(f, y, [0, 2, 4, 6, 8], id, { base: 0 });
      var a = loan.lvl.map(function (r) { return [x(r[0]), y(r[1] / 1000)]; }), b = loan.cf.map(function (r) { return [x(r[0]), y(r[1] / 1000)]; });
      C.area(f, a, b, { c: HELP, o: .13 });
      C.line(f, a, { c: INK, w: 3 }); C.line(f, b, { c: MOVE, w: 3 });
      C.ends(f, [{ x: last(a)[0], y: last(a)[1], c: INK, v: num(last(loan.lvl)[1] / 1000, 1), name: "published" }, { x: last(b)[0], y: last(b)[1], c: MOVE, v: num(last(loan.cf)[1] / 1000, 1), name: nar ? "without" : "without it" }], { gap: 20 });
      C.text(f, x(nar ? 2025.1 : 2024.95), y(3.75), nar ? "Outside" : "Outside money", { anchor: "middle", cls: "lb" });
      if (nar) C.text(f, x(2025.1), y(3.75) + 16, "money", { anchor: "middle", cls: "lb" });
      f.y1 = split + 26; f.y0 = nar ? 472 : 512;
      y2 = C.lin(-1800, 1600, f.y0, f.y1);
      C.yAxis(f, y2, [-1500, -750, 0, 750, 1500], function (v) { return sg(v); }, { base: 0 });
      var py = x(2021) - x(2020); loan.lvl.forEach(function (r) { if (py > 24 || r[0] % 2 === 0) C.text(f, x(r[0]), f.H - 9, yr(py)(r[0]), { anchor: "middle" }); });
      var bw = Math.min(22, (x(2021) - x(2020)) / 2 - 3), stops = [];
      T.flow.forEach(function (r, i) {
        var ex = r.external + r.sdr, X = x(r.fy);
        C.bar(f, X - bw - 1, Math.min(y2(0), y2(ex)), bw, Math.abs(y2(ex) - y2(0)), HELP, ex < 0 ? "down" : "up");
        C.bar(f, X + 1, Math.min(y2(0), y2(r.underlying)), bw, Math.abs(y2(r.underlying) - y2(0)), MOVE, r.underlying < 0 ? "down" : "up");
        stops.push({ x: X, head: "Fiscal " + r.fy, rows: [["US$" + num(loan.lvl[i + 1][1] / 1000, 2) + "bn", "published reserves", INK], ["US$" + num(loan.cf[i + 1][1] / 1000, 2) + "bn", "without outside money", MOVE], [sg(ex) + "m", "outside money in the year", HELP], [sg(r.underlying) + "m", "everything else", MOVE]],
          dots: [[X, a[i + 1][1], INK], [X, b[i + 1][1], MOVE]] });
      });
      C.key(h, [["Published reserves", INK, "line"], ["Loans, fund withdrawals and IMF allocation", HELP], ["Everything else, and reserves without outside money", MOVE]]);
      f.y1 = 12;
      C.reader(f, stops);
    },
    table: function () { return { head: ["Fiscal year", "Reserves, US$ m", "Change", "External financing", "IMF allocation", "Underlying change", "Reserves without outside money"], rows: T.flow.map(function (r, i) { return [id(r.fy), +loan.lvl[i + 1][1].toFixed(1), r.change, r.external, r.sdr, r.underlying, loan.cf[i + 1][1]]; }) }; }
  });

  /* ================================================================ import cover */
  var c1 = V.cover_dec24 * (1 + V.cover_res_change / 100);
  var cover = [["December 2024", 0, V.cover_dec24, INK, ""], ["Lower reserves", c1, V.cover_dec24, MOVE, num(c1 - V.cover_dec24, 1)], ["New import forecast", V.cover_jan25, c1, MOVE, num(V.cover_jan25 - c1, 1)], ["January 2025", 0, V.cover_jan25, INK, ""], ["August 2026", 0, V.cover_now, INK, ""], ["August 2026, old yardstick", 0, V.cover_old_basis, MUTE2, ""]];
  C.add("cover", {
    draw: function (h) {
      var nar = h.clientWidth < 560, L = nar ? 0 : 196, rh = nar ? 54 : 40, f = C.frame(h, rh * 6 + 8, { l: L, r: 44, t: 0, b: 8 }), x = C.lin(0, 8, f.x0, f.x1), stops = [];
      cover.forEach(function (r, i) {
        var t = i * rh + (nar ? 24 : 8);
        C.text(f, 0, nar ? t - 7 : t + 12, r[0], { base: nar ? null : "central", cls: r[3] === MOVE ? null : "lb" });
        C.bar(f, x(r[1]), t, Math.max(2, x(r[2]) - x(r[1])), 22, r[3], "right");
        if (i === 1 || i === 2) C.rule(f, x(r[2]), t - (rh - 22), x(r[2]), t, { c: MUTE2 });
        C.text(f, r[4] ? x(r[2]) + 8 : x(r[2]) + 8, t + 11.5, r[4] || num(r[2], 1), { base: "central", cls: "lb" });
        stops.push({ x: x(r[2]), y: t, box: [x(r[1]), t, Math.max(2, x(r[2]) - x(r[1])), 22], hit: [0, i * rh, f.W, rh], r: i, c: 0, head: r[0], rows: [[r[4] || num(r[2], 1), r[4] ? "months of cover lost" : "months of imports", r[3]]] });
      });
      C.reader(f, stops, { by: "xy" });
    },
    table: function () { return { head: ["Step", "Months of imports"], rows: cover.map(function (r) { return [r[0], +(r[4] ? -(r[2] - r[1]) : r[2]).toFixed(2)]; }) }; }
  });

  /* ================================================================ Jamaica */
  C.add("jamaica", {
    draw: function (h) {
      var J = T.neighbour.JAM.reserves_usm, Q = T.neighbour.TTO.reserves_usm, nar = h.clientWidth < 520, f = C.frame(h, nar ? 330 : 380, { l: 34, r: nar ? 100 : 168, t: 12, b: 28 });
      var x = C.lin(2008, 2025, f.x0, f.x1), y = C.lin(0, 12, f.y0, f.y1);
      C.yAxis(f, y, [0, 3, 6, 9, 12], id, { base: 0 }); C.xAxis(f, x, nar ? [2008, 2014, 2020, 2025] : [2008, 2011, 2014, 2017, 2020, 2023, 2025], id);
      var a = Q.map(function (r) { return [x(r[0]), y(r[1] / 1000)]; }), b = J.map(function (r) { return [x(r[0]), y(r[1] / 1000)]; });
      C.line(f, a, { c: MOVE, w: 3 }); C.line(f, b, { c: HELP, w: 3 });
      C.ends(f, [{ x: last(a)[0], y: last(a)[1], c: MOVE, v: num(last(Q)[1] / 1000, 1), name: nar ? "T&T" : "Trinidad and Tobago" }, { x: last(b)[0], y: last(b)[1], c: HELP, v: num(last(J)[1] / 1000, 1), name: "Jamaica" }], { gap: 22 });
      var fx = by(T.neighbour.JAM.lcu_per_usd), ft = by(T.neighbour.TTO.lcu_per_usd);
      C.reader(f, Q.map(function (r, i) { return { x: x(r[0]), head: id(r[0]), dots: [[a[i][0], a[i][1], MOVE], [b[i][0], b[i][1], HELP]], rows: [["US$" + num(r[1] / 1000, 1) + "bn", "Trinidad and Tobago", MOVE], ["US$" + num(J[i][1] / 1000, 1) + "bn", "Jamaica", HELP], ["TT$" + num(ft[r[0]], 2), "per US dollar"], ["J$" + num(fx[r[0]], 0), "per US dollar"]] }; }));
    },
    table: function () { var J = by(T.neighbour.JAM.reserves_usm), a = by(T.neighbour.TTO.lcu_per_usd), b = by(T.neighbour.JAM.lcu_per_usd); return { head: ["Year", "T&T reserves, US$ m", "Jamaica reserves, US$ m", "TT$ per US$", "J$ per US$"], rows: T.neighbour.TTO.reserves_usm.map(function (r) { return [id(r[0]), r[1], J[r[0]], a[r[0]], b[r[0]]]; }) }; }
  });

  /* ================================================================ gas by use */
  var USE = [["power", "Electricity", HELP], ["other", "Refinery and steel", MUTE2], ["methanol", "Methanol", OCHRE], ["ammonia", "Ammonia", PLUM], ["lng", "LNG", MOVE]];
  var gasv = T.gas.months.map(function (m, i) { var u = T.gas.use; return { m: m, t: ym(m), power: u.power[i] || 0, other: (u.steel[i] || 0) + (u.refinery[i] || 0), methanol: u.methanol[i] || 0, ammonia: u.ammonia[i] || 0, lng: u.lng[i] || 0, prod: T.gas.production[i] }; });
  C.add("gas", {
    draw: function (h) {
      var nar = h.clientWidth < 640, sp = (h.clientWidth - 44 - (nar ? 12 : 176)) / 12.5 * 4.9, up = sp < 110 ? 16 : 0, f = C.frame(h, nar ? 420 : 480, { l: 44, r: nar ? 12 : 176, t: 30 + up, b: 28 }), x = C.lin(2014, 2026.5, f.x0, f.x1), y = C.lin(0, 4200, f.y0, f.y1);
      var runs = [gasv.filter(function (r) { return r.t < 2015; }), gasv.filter(function (r) { return r.t > 2015; })], tags = [];
      C.yAxis(f, y, [0, 1000, 2000, 3000, 4000], function (v) { return num(v); }, { base: 0 });
      runs.forEach(function (R) {
        var base = R.map(function () { return 0; });
        USE.forEach(function (u) {
          var top = R.map(function (r, i) { return base[i] + r[u[0]]; });
          C.area(f, R.map(function (r, i) { return [x(r.t), y(top[i])]; }), R.map(function (r, i) { return [x(r.t), y(base[i])]; }), { c: u[2], stroke: "var(--surface)", sw: 1.2 });
          base = top;
        });
      });
      C.xAxis(f, x, C.range(2014, 2026, gapYears((f.x1 - f.x0) / 12.5)), id);
      var h1 = gasv.slice(-6), at = 0;
      if (!nar) {
        USE.forEach(function (u) { var v = mean(h1.map(function (r) { return r[u[0]]; })); if (u[0] !== "other") tags.push({ y: y(at + v / 2), c: u[2], v: num(v), name: u[1] }); at += v; });
        C.spread(tags, 20, f.y1, f.y0).forEach(function (p) {
          C.el("rect", { x: f.x1 + 12, y: p.at - 6, width: 12, height: 12, rx: 2, fill: p.c }, f.svg);
          var t = C.el("text", { x: f.x1 + 31, y: p.at, "dominant-baseline": "central" }, f.svg); C.el("tspan", { class: "lb" }, t, p.v + " "); C.el("tspan", {}, t, p.name);
        });
        C.text(f, f.x1 + 12, f.y1 + 8, "January–June 2026", {});
      } else C.key(h, USE.slice().reverse().map(function (u) { return [u[1], u[2]]; }));
      [[2018.87, "Refinery shuts", "Refinery"], [2020.9, "LNG Train 1 idles", "Train 1"], [2025.8, "Nutrien shuts", "Nutrien"]].forEach(function (e, i) {
        var X = x(e[0]), hi = i === 1 ? up : 0, lf = i === 2 || sp < 260 && i === 0; C.rule(f, X, f.y1 - 6 - hi, X, f.y0, { c: INK });
        C.text(f, lf ? X - 6 : X + 6, f.y1 - 12 - hi, sp < 215 ? e[2] : e[1], { anchor: lf ? "end" : "start", cls: "lb halo" });
      });
      C.reader(f, gasv.map(function (r) { return { x: x(r.t), y: null, head: mname(r.m), rows: USE.slice().reverse().map(function (u) { return [num(r[u[0]]), u[1], u[2]]; }).concat([[num(r.prod), "Total output"]]) }; }));
    },
    table: function () { return { head: ["Month", "LNG", "Ammonia", "Methanol", "Electricity", "Refinery and steel", "Total output"], rows: gasv.map(function (r) { return [r.m, Math.round(r.lng), Math.round(r.ammonia), Math.round(r.methanol), Math.round(r.power), Math.round(r.other), Math.round(r.prod)]; }) }; }
  });

  /* ================================================================ nineteen plants */
  var plants = Object.keys(T.plants.rows).map(function (k) { var v = T.plants.rows[k]; return { n: k.replace("AUM ammonia", "AUM"), from: k === "CGCL" ? v.findIndex(function (x) { return x > 0; }) : 0, k: k.indexOf("LNG") === 0 ? 0 : /Atlas|Titan|CMC|TTMC|Methanol|M5000|CGCL/.test(k) ? 1 : 2, v: v, max: Math.max.apply(null, v) }; });
  var GREY = ["light-dark(#a3adb1,#4c565b)", "light-dark(#737f84,#7f8b90)", "light-dark(#343d41,#c6cfd2)"];
  C.add("plants", {
    draw: function (h) {
      var nar = h.clientWidth < 520, L = nar ? 100 : 142, rh = 19, gapG = 22, Mo = T.plants.months, f = C.frame(h, plants.length * rh + 3 * gapG + 30, { l: L, r: 0, t: 0, b: 26 });
      var x = C.lin(0, Mo.length, f.x0, f.x1), y = 0, k0 = -1, stops = [], names = ["LNG", "Methanol", "Ammonia"], w = x(1) - x(0);
      plants.forEach(function (p, r) {
        if (p.k !== k0) { C.text(f, 0, y + 16, names[p.k], { cls: "lb" }); y += gapG; k0 = p.k; }
        C.text(f, 0, y + rh / 2, fit(p.n.replace("LNG ", ""), L - 8), { base: "central" });
        var st = p.v.map(function (v, q) { var s = v / p.max; return q < p.from ? -1 : v <= 0 ? 3 : s > 2 / 3 ? 2 : s > 1 / 3 ? 1 : 0; }), i = 0;
        while (i < st.length) { var j = i; while (j < st.length && st[j] === st[i]) j++; if (st[i] >= 0) C.el("rect", { x: x(i), y: y + 1.5, width: x(j) - x(i) + .3, height: rh - 3, fill: st[i] === 3 ? MOVE : GREY[st[i]] }, f.svg); i = j; }
        if (p.from) C.text(f, x(0) + 4, y + rh / 2, "Not yet built", { base: "central" });
        p.v.forEach(function (v, c) { if (c >= p.from) stops.push({ x: x(c) + w / 2, y: y, box: [x(c), y + 1, w, rh - 2], r: r, c: c, head: p.n + ", " + mname(Mo[c]), rows: [[num(v), p.k ? "tonnes" : "cubic metres of LNG", v <= 0 ? MOVE : null], [num(100 * v / p.max) + "%", "of best month"]] }); });
        y += rh;
      });
      var st0 = gapYears(12 * w); Mo.forEach(function (m, i) { if (m.slice(5) === "01" && (+m.slice(0, 4) - 2016) % st0 === 0 && x(i) + 34 <= f.W) { C.rule(f, x(i), y + 2, x(i), y + 7, { c: MUTE2 }); C.text(f, x(i) + 2, y + 21, m.slice(0, 4)); } });
      C.key(h, [["No output", MOVE], ["Under a third of best month", GREY[0]], ["A third to two-thirds", GREY[1]], ["Over two-thirds", GREY[2]]]);
      C.reader(f, stops, { by: "xy" });
    },
    table: function () { return { head: ["Month"].concat(plants.map(function (p) { return p.n; })), rows: T.plants.months.map(function (m, i) { return [m].concat(plants.map(function (p) { return Math.round(p.v[i]); })); }) }; }
  });

  /* ================================================================ plain bars */
  function bars(idv, rows, o) {
    C.add(idv, {
      draw: function (h) {
        var L = o.l, f = C.frame(h, rows.length * 42 + 4, { l: L, r: 56, t: 0, b: 4 }), x = C.lin(0, o.max, f.x0, f.x1), stops = [];
        rows.forEach(function (r, i) {
          var y = i * 42 + 9;
          C.text(f, 0, y + 12, r[0], { cls: "lb", base: "central" });
          C.bar(f, f.x0, y, x(r[1]) - f.x0, 24, r[2], "right");
          C.text(f, x(r[1]) + 8, y + 12.5, o.f(r[1]), { base: "central", cls: "lb" });
          stops.push({ x: x(r[1]), y: y, box: [f.x0, y, x(r[1]) - f.x0, 24], hit: [0, y - 9, f.W, 42], r: i, c: 0, head: r[0], rows: [[o.f(r[1], 1), o.what, r[2]]].concat(r[3] || []) });
        });
        C.rule(f, f.x0, 0, f.x0, f.H, { c: MUTE2 });
        C.reader(f, stops, { by: "xy" });
      },
      table: function () { return { head: o.head, rows: rows.map(function (r) { return [r[0], +(o.sign || 1) * +r[1].toFixed(1)]; }) }; }
    });
  }
  bars("cuts", [["LNG", V.cut_lng, MOVE, [[num(V.use_lng_2014), "mmcf/d in 2014"], [num(V.use_lng_h126), "in January–June 2026"]]], ["Ammonia", V.cut_ammonia, PLUM, [[num(V.use_ammonia_2014), "mmcf/d in 2014"], [num(V.use_ammonia_h126), "in January–June 2026"]]],
    ["Methanol", V.cut_methanol, OCHRE, [[num(V.use_methanol_2014), "mmcf/d in 2014"], [num(V.use_methanol_h126), "in January–June 2026"]]], ["Electricity", V.cut_power, HELP, [[num(V.use_power_2014), "mmcf/d in 2014"], [num(V.use_power_h126), "in January–June 2026"]]]],
    { l: 92, max: 55, f: function (v, p) { return "−" + num(v, p || 0) + "%"; }, what: "gas used", head: ["Use", "Change since 2014, %"], sign: -1 });

  /* ================================================================ four cushions */
  var cushions = [
    { t: "State savings run down", s: "Government deposits at the Central Bank, end of year, TT$\u00a0bn", d: A.imf_govt_deposits_cbtt.map(function (r) { return [r[0], r[1] / 1000]; }), p: 1, u: "TT$", v: "bn" },
    { t: "Fund drawn on", s: "Heritage and Stabilisation Fund withdrawals, fiscal year, TT$\u00a0bn", d: T.fiscal.hsf_withdrawal.map(function (r) { return [r[0], r[1] / 1000]; }), p: 1, u: "TT$", v: "bn" },
    { t: "Investment cut", s: "Capital spending, fiscal year, TT$\u00a0bn", d: T.fiscal.capital_expenditure.map(function (r) { return [r[0], r[1] / 1000]; }), p: 1, u: "TT$", v: "bn" },
    { t: "Debt built up", s: "Public debt, fiscal year, % of GDP", d: A.mof_public_debt_pct, p: 0, u: "", v: "%" }
  ];
  C.add("cushions", {
    draw: function (h) {
      var W = h.clientWidth, n = W > 1000 ? 4 : W > 520 ? 2 : 1, g = 40, cw = (W - g * (n - 1)) / n, ch = 262, f = C.frame(h, Math.ceil(4 / n) * ch, { l: 0, r: 0, t: 0, b: 0 }), stops = [];
      cushions.forEach(function (c, i) {
        var X = (i % n) * (cw + g), Y = Math.floor(i / n) * ch, hi = Math.max.apply(null, c.d.map(function (r) { return r[1]; })), y = C.lin(0, hi, Y + 206, Y + 84), k = c.d.length, sw = cw / k, bw = Math.min(24, sw - 8);
        C.text(f, X, Y + 16, c.t, { cls: "lg" });
        var words = c.s.split(" "), ln = "", yy = Y + 35; words.forEach(function (w) { if (C.width(ln + " " + w) > cw && ln) { C.text(f, X, yy, ln); yy += 17; ln = w; } else ln = ln ? ln + " " + w : w; }); C.text(f, X, yy, ln);
        C.rule(f, X, y(0), X + cw, y(0), { c: MUTE2 });
        c.d.forEach(function (r, j) {
          var cx = X + sw * (j + .5), top = y(r[1]), ends2 = j === 0 || j === k - 1 || r[1] === hi;
          if (r[1] > 0) C.bar(f, cx - bw / 2, top, bw, y(0) - top, MOVE, "up");
          if (ends2 || r[1] === 0) C.text(f, cx, top - 7, num(r[1], r[1] === 0 ? 0 : c.p), { anchor: "middle", cls: "lb" });
          C.text(f, cx, y(0) + 18, sw < 38 ? "’" + id(r[0]).slice(2) : id(r[0]), { anchor: "middle" });
          stops.push({ x: cx, y: top, box: [cx - bw / 2, Math.min(top, y(0) - 4), bw, Math.max(4, y(0) - top)], hit: [X + sw * j, Y + 60, sw, 170], r: i, c: j, head: id(r[0]), rows: [[c.u + num(r[1], 1) + c.v, c.t.toLowerCase(), MOVE]] });
        });
      });
      C.reader(f, stops, { by: "xy" });
    },
    table: function () { var ys = C.range(2019, 2026, 1), m = cushions.map(function (c) { return by(c.d); }); return { head: ["Year", "Deposits, TT$ bn", "Fund withdrawals, TT$ bn", "Capital spending, TT$ bn", "Public debt, % of GDP"], rows: ys.map(function (y) { return [id(y)].concat(m.map(function (o) { return o[y] == null ? null : +o[y].toFixed(1); })); }) }; }
  });

  /* ================================================================ the production index on repeat */
  var idp = T.idp.rows.map(function (r) { return { n: r[0], w: r[1], g: r[2], run: r[3], now: last(r[3]) }; }).sort(function (a, b) { return b.now - a.now || b.w - a.w; });
  C.add("autopilot", {
    draw: function (h) {
      var nar = h.clientWidth < 640, L = nar ? 116 : 330, Q = T.idp.q, rh = 16, top = 92, f = C.frame(h, top + idp.length * rh + 28, { l: L, r: nar ? 0 : 44, t: 16, b: 28 });
      var x = C.lin(0, Q.length, f.x0, f.x1), y = C.lin(0, 70, top - 14, f.y1), w = x(1) - x(0), stops = [];
      [0, 35, 70].forEach(function (v) { C.rule(f, f.x0, y(v), f.x1, y(v), { c: v ? "var(--grid)" : MUTE2 }); C.text(f, f.x0 - 8, y(v), num(v) + "%", { anchor: "end", base: "central" }); });
      C.text(f, 0, y(35), nar ? "Share" : "Share of index weight repeated", { base: "central" });
      Q.forEach(function (q, i) {
        var a = T.idp.rep[i], b = T.idp.rep5[i];
        if (a > 0) C.el("rect", { x: x(i) + .5, y: y(a), width: Math.max(1, w - 1), height: y(0) - y(a), fill: "#9b2a38" }, f.svg);
        if (b > 0) C.el("rect", { x: x(i) + .5, y: y(b), width: Math.max(1, w - 1), height: y(0) - y(b), fill: "#ff5a6c" }, f.svg);
      });
      idp.forEach(function (r, k) {
        var Y = top + k * rh;
        C.text(f, 0, Y + rh / 2, fit(r.n, L - (nar ? 6 : 58)), { base: "central" });
        if (!nar) C.text(f, f.x1 + 8, Y + rh / 2, r.now > 1 ? "×" + r.now : "", { base: "central" });
        r.run.forEach(function (n, i) {
          var c = n >= 5 ? "#ff5a6c" : n >= 2 ? "#9b2a38" : n === 0 && r.g[i] == null ? "none" : "#2c3438";
          C.el("rect", { x: x(i) + .5, y: Y + 1, width: Math.max(1, w - 1), height: rh - 2, fill: c }, f.svg);
          stops.push({ x: x(i) + w / 2, y: Y, box: [x(i), Y, w, rh], r: k, c: i, head: r.n + ", " + qname(Q[i]), rows: r.g[i] == null ? [["–", "no growth rate"]] : [[sg(r.g[i], 2) + "%", "on a year earlier", n >= 5 ? "#ff5a6c" : n >= 2 ? "#9b2a38" : null], [n > 1 ? num(n) + " quarters" : "New", n > 1 ? "at this same rate" : "rate this quarter"], [num(r.w, r.w % 1 ? 1 : 0), "of 1,000 in the index"]] });
        });
      });
      Q.forEach(function (q, i) { if (q.slice(4) === "Q1" && (+q.slice(0, 4) - 2014) % gapYears(4 * w, nar ? 56 : 40) === 0) C.text(f, x(i) + w / 2, f.H - 9, q.slice(0, 4), { anchor: "middle" }); });
      C.key(h, [["Growth rate changed", "#2c3438"], ["Same rate as the quarter before", "#9b2a38"], ["Same rate for five quarters or more", "#ff5a6c"]]);
      C.reader(f, stops, { by: "xy" });
    },
    table: function () { return { head: ["Industry", "Weight", "Quarters at the same rate"].concat(T.idp.q), rows: idp.map(function (r) { return [r.n, num(r.w, r.w % 1 ? 1 : 0), num(r.now)].concat(r.g.map(function (v) { return v == null ? null : num(v, 2); })); }) }; }
  });

  /* ================================================================ how much of the boom */
  S.boom = function (share) {
    var g = by(A.gdp_const), b = by(A.gdp_const_fbt), o = {};
    [2022, 2023, 2024, 2025, 2026].forEach(function (y) { var k = y > 2023 ? (1 - share / 100) * (b[y] - b[2023]) : 0; o[y] = [100 * g[y] / g[2023], 100 * (g[y] - k) / g[2023]]; });
    return o;
  };
  C.add("boom", {
    draw: function (h) {
      var o = S.boom(S.believe), nar = h.clientWidth < 520, f = C.frame(h, 330, { l: 40, r: nar ? 104 : 168, t: 12, b: 28 }), ks = [2022, 2023, 2024, 2025, 2026], x = C.lin(2022, 2026, f.x0 + 10, f.x1), y = C.lin(96, 103, f.y0, f.y1);
      C.yAxis(f, y, [96, 98, 100, 102], id, { base: 100 }); C.xAxis(f, x, ks, function (v) { return v === 2026 && !nar ? "2026 est." : yr(x(2023) - x(2022))(v); });
      var a = ks.map(function (k) { return [x(k), y(o[k][0])]; }), b = ks.map(function (k) { return [x(k), y(o[k][1])]; });
      C.area(f, a, b, { c: MOVE, o: .16 });
      C.line(f, a, { c: INK, w: 3 }); C.line(f, b, { c: MOVE, w: 3 });
      C.ends(f, [{ x: last(a)[0], y: last(a)[1], c: INK, v: num(o[2026][0], 1), name: "official" }, { x: last(b)[0], y: last(b)[1], c: MOVE, v: num(o[2026][1], 1), name: nar ? "yours" : "your version" }], { gap: 20 });
      C.reader(f, ks.map(function (k, i) { return { x: x(k), head: id(k), dots: [[a[i][0], a[i][1], INK], [b[i][0], b[i][1], MOVE]], rows: [[num(o[k][0], 1), "official", INK], [num(o[k][1], 1), "with " + S.believe + "% of the boom", MOVE]] }; }));
    },
    table: function () { var o = S.boom(S.believe), b = by(A.gdp_const_fbt); return { head: ["Year", "Official GDP, 2023 = 100", "With " + S.believe + "% of the rise", "Food, drink and tobacco, TT$ m"], rows: Object.keys(o).map(function (y) { return [y, +o[y][0].toFixed(2), +o[y][1].toFixed(2), b[y]]; }) }; }
  });

  /* ================================================================ producer prices */
  var ppi = T.ppi.rows.map(function (r) { var l = -1; r[2].forEach(function (v, i) { if (v) l = i; }); return { n: r[0], w: r[1], v: r[2], last: l, k: r[2].filter(Boolean).length }; }).sort(function (a, b) { return a.last - b.last || a.k - b.k; });
  C.add("ppi", {
    draw: function (h) {
      var nar = h.clientWidth < 520, L = nar ? 128 : 236, Q = T.ppi.q, rh = 18, f = C.frame(h, ppi.length * rh + 28, { l: L, r: 0, t: 0, b: 28 }), x = C.lin(0, Q.length, f.x0, f.x1), w = x(1) - x(0), stops = [];
      ppi.forEach(function (r, k) {
        var Y = k * rh, m = Y + rh / 2, froz = Q.length - 1 - r.last >= 40;
        C.text(f, 0, m, fit(r.n, L - 44), { base: "central", cls: froz ? "lb" : null }); C.text(f, L - 10, m, num(r.w), { base: "central", anchor: "end" });
        C.rule(f, f.x0, m, f.x1, m, { c: "var(--grid)" });
        if (froz) C.line(f, [[x(r.last + 1), m], [f.x1, m]], { c: "#ff5a6c", w: 2.5, cap: "butt" });
        r.v.forEach(function (v, i) { if (v) C.el("rect", { x: x(i), y: m - 5.5, width: Math.max(1.4, w - .8), height: 11, fill: "#aeb9bd" }, f.svg); });
        stops.push({ x: r.last < 0 ? f.x0 + 40 : Math.min(x(r.last), f.x1 - 30), y: Y, box: [f.x0, Y, f.x1 - f.x0, rh], r: k, c: 0, head: r.n, rows: [[num(r.k), "changes in " + (Q.length - 1) + " quarters"], [r.last < 0 ? "Never" : qname(Q[r.last]), r.last < 0 ? "moved since 2000" : "last change"], [num(r.w), "of 1,000 in the index"]] });
      });
      Q.forEach(function (q, i) { var y = +q.slice(0, 4); if (q.slice(4) === "Q1" && y % (nar ? 10 : 5) === 0) C.text(f, x(i), f.H - 9, id(y)); });
      C.key(h, [["Price moved", "#aeb9bd"], ["No change for ten years or more", "#ff5a6c", "line"]]);
      C.reader(f, stops, { by: "xy" });
    },
    table: function () { return { head: ["Line", "Weight", "Changes since 2000", "Last change"], rows: ppi.map(function (r) { return [r.n, r.w, r.k, r.last < 0 ? "Never" : T.ppi.q[r.last]]; }) }; }
  });

  /* ================================================================ share aged 65 and over */
  var ages = (function () { var pop = V.off65_n / V.off65_2025 * 100, off = by(T.ages.share_official); return { off: T.ages.share_official, un: T.ages.share_un, lfs: T.lfs65.map(function (r) { return [r[0], 100 * r[1] / T.pop[r[0]]]; }) }; })();
  C.add("ages", {
    draw: function (h) {
      var nar = h.clientWidth < 460, f = C.frame(h, 330, { l: 30, r: nar ? 118 : 160, t: 12, b: 28 }), x = C.lin(2005, 2025, f.x0, f.x1), y = C.lin(4, 18, f.y0, f.y1), S3 = [[ages.lfs, OCHRE, "labour survey"], [ages.un, HELP, "United Nations"], [ages.off, INK, "official estimate"]], tags = [];
      C.yAxis(f, y, [4, 8, 12, 16], id); C.xAxis(f, x, nar ? [2005, 2015, 2025] : [2005, 2010, 2015, 2020, 2025], id);
      S3.forEach(function (s) { var p = s[0].map(function (r) { return [x(r[0]), y(r[1])]; }); C.line(f, p, { c: s[1], w: s[1] === INK ? 5 : 2.5, cap: s[1] === INK ? "butt" : "round" }); tags.push({ x: last(p)[0], y: last(p)[1], c: s[1], v: num(last(s[0])[1], 1), name: nar ? s[2].split(" ")[s[2] === "labour survey" ? 1 : 0].replace("United", "UN") : s[2] }); });
      C.ends(f, tags, { gap: 20 });
      var m = S3.map(function (s) { return by(s[0]); });
      C.reader(f, C.range(2005, 2025, 1).map(function (k) { var on = S3.filter(function (s, i) { return m[i][k] != null; }); return { x: x(k), head: id(k), rows: on.map(function (s) { return [num(by(s[0])[k], 2) + "%", s[2], s[1]]; }), dots: on.map(function (s) { return [x(k), y(by(s[0])[k]), s[1]]; }) }; }));
    },
    table: function () { var a = by(ages.off), b = by(ages.lfs), c = by(ages.un); return { head: ["Year", "Official, %", "Labour survey, %", "United Nations, %"], rows: C.range(2005, 2025, 1).map(function (k) { return [id(k), a[k], b[k], c[k]]; }) }; }
  });

  /* ================================================================ births, deaths, cohorts */
  C.add("births", {
    draw: function (h) {
      var nar = h.clientWidth < 520, f = C.frame(h, 340, { l: 30, r: nar ? 84 : 110, t: 12, b: 28 }), ks = Object.keys(T.births).map(Number), x = C.lin(2020, 2025, f.x0 + 6, f.x1), y = C.lin(8, 20, f.y0, f.y1);
      C.yAxis(f, y, [8, 12, 16, 20], id); C.xAxis(f, x, ks, yr(x(2021) - x(2020)));
      var a = ks.map(function (k) { return [x(k), y(T.births[k] / 1000)]; }), b = ks.map(function (k) { return [x(k), y(T.deaths[k] / 1000)]; });
      C.line(f, b, { c: INK, w: 3 }); C.line(f, a, { c: MOVE, w: 3 });
      C.ends(f, [{ x: last(a)[0], y: last(a)[1], c: MOVE, v: num(T.births[2025] / 1000, 1), name: "births" }, { x: last(b)[0], y: last(b)[1], c: INK, v: num(T.deaths[2025] / 1000, 1), name: "deaths" }], { gap: 20 });
      C.reader(f, ks.map(function (k, i) { return { x: x(k), head: id(k), dots: [[a[i][0], a[i][1], MOVE], [b[i][0], b[i][1], INK]], rows: [[num(T.births[k]), "births", MOVE], [num(T.deaths[k]), "deaths", INK], [sg(T.births[k] - T.deaths[k]), "difference"]] }; }));
    },
    table: function () { return { head: ["Year", "Births", "Deaths", "Difference"], rows: Object.keys(T.births).map(function (k) { return [k, T.births[k], T.deaths[k], num(T.births[k] - T.deaths[k])]; }) }; }
  });
  C.add("cohort", {
    draw: function (h) {
      var R = T.cohorts, nar = h.clientWidth < 520, f = C.frame(h, 320, { l: 38, r: 0, t: 40, b: 6 }), y = C.lin(-16, 0, f.y0, f.y1), sw = (f.x1 - f.x0) / R.length, bw = Math.min(44, sw - 10), stops = [];
      C.yAxis(f, y, [-15, -10, -5, 0], function (v) { return num(v); }, { base: 0 });
      R.forEach(function (r, i) {
        var v = 100 * (r.now / r.then - 1), X = f.x0 + sw * (i + .5), c = i < 3 ? MOVE : MUTE2;
        C.bar(f, X - bw / 2, y(0), bw, y(v) - y(0), c, "down");
        if (sw > 50 || i % 2 === 0) C.text(f, X, f.y1 - 12, r.from.replace("-", "–"), { anchor: "middle" });
        C.text(f, X, y(v) + 17, num(v, nar ? 0 : 1), { anchor: "middle", cls: "lb halo" });
        stops.push({ x: X, y: y(v), box: [X - bw / 2, y(0), bw, y(v) - y(0)], hit: [X - sw / 2, 0, sw, f.H], r: 0, c: i, head: "Aged " + r.from.replace("-", "–") + ", then " + r.to.replace("-", "–"), rows: [[num(v, 1) + "%", "change", c], [num(r.then), "in 2013–15"], [num(r.now), "in 2023–25"]] });
      });
      C.reader(f, stops, { by: "xy" });
    },
    table: function () { return { head: ["Age in 2013–15", "People then", "Age in 2023–25", "People now", "Change, %"], rows: T.cohorts.map(function (r) { return [r.from, Math.round(r.then), r.to, Math.round(r.now), num(100 * (r.now / r.then - 1), 1)]; }) }; }
  });

  /* ================================================================ seventeen years of forecasts */
  var hog = (function () {
    var out = [[2007, 100]], g = by(T.outturn), lvl = { 2007: 100 }, y;
    for (y = 2008; y <= 2025; y++) { lvl[y] = lvl[y - 1] * (1 + g[y] / 100); out.push([y, lvl[y]]); }
    var f = [];
    Object.keys(T.weo).sort().forEach(function (v) {
      if (v.slice(5) !== "04") return;
      var y0 = +v.slice(0, 4), d = by(T.weo[v]), l = lvl[y0 - 1], p = [[y0 - 1, l]];
      if (l == null) return;
      for (var k = y0; d[k] != null; k++) { l *= 1 + d[k] / 100; p.push([k, l]); }
      f.push({ v: y0, p: p });
    });
    return { out: out, f: f, lvl: lvl };
  })();
  C.add("hedgehog", {
    draw: function (h) {
      var nar = h.clientWidth < 520, f = C.frame(h, nar ? 360 : 440, { l: 38, r: nar ? 14 : 24, t: 14, b: 28 }), x = C.lin(2007, 2031, f.x0, f.x1), y = C.lin(75, 135, f.y0, f.y1);
      C.yAxis(f, y, [80, 90, 100, 110, 120, 130], id); C.xAxis(f, x, nar ? [2007, 2013, 2019, 2025, 2031] : [2007, 2010, 2013, 2016, 2019, 2022, 2025, 2028, 2031], id);
      hog.f.forEach(function (s) { C.line(f, s.p.map(function (r) { return [x(r[0]), y(r[1])]; }), { c: MOVE, w: s.v === 2015 ? 2.6 : 1.6, o: s.v === 2015 || s.v >= 2025 ? 1 : .62 }); });
      C.line(f, hog.out.map(function (r) { return [x(r[0]), y(r[1])]; }), { c: INK, w: 4 });
      C.text(f, x(2016.4), nar ? y(91.5) : y(hog.lvl[2016]) + 34, "What happened", { cls: "lg halo", anchor: "end" });
      C.text(f, x(nar ? 2013.6 : 2014), y(131), nar ? "What the IMF expected" : "What the IMF expected, each April", { cls: "lg halo" });
      if (!nar) { C.text(f, x(2020) + 8, y(last(hog.f.filter(function (s) { return s.v === 2015; })[0].p)[1]) + 1, "2015", { base: "central", cls: "halo" }); C.text(f, x(2030) + 6, y(last(last(hog.f).p)[1]) - 4, id(last(hog.f).v), { cls: "halo" }); }
      var ks = C.range(2008, 2025, 1);
      C.reader(f, ks.map(function (k) {
        var s = hog.f.filter(function (q) { return q.v === k; })[0], rows = [[num(hog.lvl[k], 1), "outcome", INK]], dots = [[x(k), y(hog.lvl[k]), INK]];
        var five = s && s.p[5];
        if (s) { rows.push([sg(100 * (last(s.p)[1] / s.p[0][1] - 1), 1) + "%", "growth forecast to " + last(s.p)[0], MOVE]); var got = hog.lvl[last(s.p)[0]]; if (got) rows.push([sg(100 * (got / s.p[0][1] - 1), 1) + "%", "growth achieved", INK]); s.p.slice(1).forEach(function (r) { dots.push([x(r[0]), y(r[1]), MOVE]); }); }
        return { x: x(k), head: "April " + k + " forecast", rows: rows, dots: dots };
      }));
    },
    table: function () { var ks = C.range(2007, 2031, 1); return { head: ["Year", "Outcome"].concat(hog.f.map(function (s) { return "April " + s.v; })), rows: ks.map(function (k) { return [id(k), hog.lvl[k] == null ? null : +hog.lvl[k].toFixed(1)].concat(hog.f.map(function (s) { var p = by(s.p); return p[k] == null ? null : +p[k].toFixed(1); })); }) }; }
  });

  /* ================================================================ the main numbers, worked out other ways */
  C.add("stress", {
    draw: function (h) {
      var R = T.robust, nar = h.clientWidth < 760, L = nar ? 0 : 400, rh = nar ? 112 : 78, f = C.frame(h, R.length * rh, { l: L, r: 0, t: 0, b: 0 }), stops = [];
      R.forEach(function (r, i) {
        var top = i * rh, y = top + (nar ? 74 : 40), x = C.lin(r.lo, r.hi, f.x0 + 12, f.x1 - 12), X = x(r.fail), u = r.u === "%" ? "%" : r.u === "TT$" ? "" : "bn", pre = r.u === "%" ? "" : r.u === "TT$" ? "TT$" : "US$";
        var say = function (v) { return pre + num(v, r.p) + u; };
        if (i) C.rule(f, 0, top, f.W, top, { c: "var(--rule)" });
        C.text(f, 0, nar ? top + 24 : y, r.n, { cls: "lb", base: nar ? null : "central" });
        C.rule(f, f.x0, y, f.x1, y, { c: MUTE });
        C.rule(f, X, y - 17, X, y + 17, { c: INK, w: 1.5, dash: "4 3" });
        var why = r.t + (r.fail ? ", " + (r.u === "%" ? num(r.fail) + "%" : say(r.fail)) : ""), over = X + 6 + C.width(why) > f.x1;
        C.text(f, X + (over ? -6 : 6), y + 28, why, { cls: "halo", anchor: over ? "end" : "start" });
        r.alts.forEach(function (a) { C.el("circle", { cx: x(a[0]), cy: y, r: 5, fill: MOVE, stroke: "var(--surface)", "stroke-width": 1.2 }, f.svg); });
        C.el("rect", { x: x(r.base) - 3, y: y - 13, width: 6, height: 26, rx: 1.5, fill: INK, stroke: "var(--surface)", "stroke-width": 1.5 }, f.svg);
        C.text(f, x(r.base), y - 19, say(r.base), { cls: "lb halo", anchor: "middle" });
        r.alts.map(function (a) { return { x: x(a[0]), y: y, head: a[1], dots: [[x(a[0]), y, MOVE]], rows: [[say(a[0]), r.n.toLowerCase(), MOVE], [say(r.base), "used here", INK]] }; })
          .concat([{ x: x(r.base), y: y, head: "Used here", box: [x(r.base) - 3, y - 13, 6, 26], rows: [[say(r.base), r.n.toLowerCase(), INK]] }])
          .sort(function (a, b) { return a.x - b.x; }).forEach(function (s, k) { s.r = i; s.c = k; stops.push(s); });
      });
      C.key(h, [["Figure used here", INK], ["Same quantity, another sample, method or setting", MOVE], ["Where the claim would fail", "repeating-linear-gradient(90deg, var(--ink) 0 4px, transparent 4px 7px)", "line"]]);
      C.reader(f, stops, { by: "xy", reach: 60 });
    },
    table: function () { var o = []; T.robust.forEach(function (r) { o.push([r.n, r.u, "Used here", num(r.base, r.p + 1)]); r.alts.forEach(function (a) { o.push([r.n, r.u, a[1], num(a[0], r.p + 1)]); }); }); return { head: ["Quantity", "Unit", "Sample, method or setting", "Value"], rows: o }; }
  });

  /* ================================================================ simulator 2: gas against reserves */
  C.add("race", {
    draw: function (h) {
      var o = S.raceOut || (S.raceOut = M.race(S.race, S.runs, 20261222)), nar = h.clientWidth < 560, f = C.frame(h, nar ? 560 : 620, { l: 44, r: nar ? 12 : 20, t: 26, b: 28 });
      var imf = by(A.imf_reserves), x = C.lin(2027, 2032, f.x0, f.x1), P = [[f.y1, 252], [300, f.H - 28]];
      function panel(k, d, lo, hi, vals, name) {
        f.y1 = P[k][0]; f.y0 = P[k][1];
        var y = C.lin(lo, hi, f.y0, f.y1);
        C.yAxis(f, y, vals, function (v) { return num(v); }, { base: 0 });
        C.text(f, f.x0, f.y1 - 10, name, { cls: "lb" });
        var q = function (i) { return d.map(function (r, j) { return [x(o.t[j]), y(clamp(r[i], lo, hi))]; }); };
        C.area(f, q(4), q(0), { c: OCHRE, o: .2 }); C.area(f, q(3), q(1), { c: OCHRE, o: .3 }); C.line(f, q(2), { c: OCHRE, w: 3 });
        return y;
      }
      var y = panel(0, o.gas, 1500, 4500, [2000, 3000, 4000], "Gas output, million cubic feet a day");
      C.rule(f, f.x0, y(V.gas_h126), f.x1, y(V.gas_h126), { c: "var(--ink2)", w: 1.5, dash: "5 4" });
      C.text(f, f.x1, y(V.gas_h126) + 16, "Output in January–June 2026: " + num(V.gas_h126), { anchor: "end", cls: "halo" });
      var y2 = panel(1, o.res.map(function (r) { return r.map(function (v) { return v / 1000; }); }), 0, 8, [0, 2, 4, 6, 8], "Net reserves, US$ bn");
      var ln = o.line / 1000;
      C.rule(f, f.x0, y2(ln), f.x1, y2(ln), { c: "var(--ink)", w: 1.5, dash: "5 4" });
      C.text(f, f.x0 + 6, y2(ln) + 17, "Three months of imports: " + num(ln, 1), { cls: "lb halo" });
      [2026, 2027, 2028, 2029, 2030, 2031].forEach(function (k) { C.el("circle", { cx: x(k + 1), cy: y2(imf[k] / 1000), r: 4.5, fill: "var(--surface)", stroke: "var(--ink)", "stroke-width": 2 }, f.svg); });
      C.xAxis(f, x, [2027, 2028, 2029, 2030, 2031, 2032], function () { return ""; }, { y: f.H - 28 });
      [2027, 2028, 2029, 2030, 2031].forEach(function (v) { C.text(f, x(v + .5), f.H - 9, id(v), { anchor: "middle" }); });
      C.key(h, [["Median path", OCHRE, "line"], ["Middle half and middle 80% of paths", "color-mix(in srgb, var(--ochre) 45%, var(--surface))"], ["○ IMF projection of reserves, May 2026", "transparent"]]);
      f.y1 = P[0][0]; f.y0 = P[1][1];
      C.reader(f, o.t.map(function (t, i) {
        var g = o.gas[i], r = o.res[i], q = Math.round((t % 1) * 4), when = q === 0 ? "End of " + (Math.round(t) - 1) : ["", "End of March ", "End of June ", "End of September "][q] + Math.floor(t);
        return { x: x(t), head: when, dots: [[x(t), y(g[2]), OCHRE], [x(t), y2(clamp(r[2] / 1000, 0, 8)), OCHRE]], rows: [[num(g[2]), "gas, median", OCHRE], [num(g[0]) + "–" + num(g[4]), "middle 80%"], ["US$" + num(r[2] / 1000, 1) + "bn", "reserves, median", OCHRE], ["US$" + num(r[0] / 1000, 1) + "–" + num(r[4] / 1000, 1) + "bn", "middle 80%"]] };
      }));
    },
    table: function () { var o = S.raceOut; return { head: ["Quarter ending", "Gas p10", "Gas median", "Gas p90", "Reserves p10, US$ m", "Reserves median", "Reserves p90"], rows: o.t.map(function (t, i) { var q = Math.round((t % 1) * 4); return [(q === 0 ? Math.round(t) - 1 : Math.floor(t)) + "-Q" + (q || 4), o.gas[i][0], o.gas[i][2], o.gas[i][4], o.res[i][0], o.res[i][2], o.res[i][4]].map(function (v) { return typeof v === "number" ? Math.round(v) : v; }); }) }; }
  });
})(window.Charts, window.TT, window.Models, window.State);
