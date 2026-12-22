/* Chart kit: scales, axes, direct labels, hover and keyboard reading, table view. */
window.Charts = (function () {
  "use strict";
  var NS = "http://www.w3.org/2000/svg";
  var tip = document.getElementById("tip");
  var figs = {};
  var ctx = document.createElement("canvas").getContext("2d");

  function curly(s) { return String(s).replace(/'/g, "\u2019"); }
  function el(tag, attrs, parent, text) {
    var e = document.createElementNS(NS, tag);
    for (var k in attrs) if (attrs[k] != null) e.setAttribute(k, attrs[k]);
    if (text != null) e.textContent = curly(text);
    if (parent) parent.appendChild(e);
    return e;
  }
  function html(tag, cls, parent, text) {
    var e = document.createElement(tag);
    if (cls) e.className = cls;
    if (text != null) e.textContent = curly(text);
    if (parent) parent.appendChild(e);
    return e;
  }
  function width(s, px, weight) {
    ctx.font = (weight || 400) + " " + (px || 13) + "px 'Libre Franklin', 'Franklin Gothic Medium', Arial, sans-serif";
    return ctx.measureText(s).width;
  }

  /* numbers */
  function num(v, places) {
    if (v == null || !isFinite(v)) return "–";
    var s = Math.abs(v).toLocaleString("en-GB", { minimumFractionDigits: places || 0, maximumFractionDigits: places || 0 });
    return (v < 0 && Number(s.replace(/,/g, "")) !== 0 ? "−" : "") + s;
  }
  function signed(v, places) { return (v > 0 ? "+" : "") + num(v, places); }

  /* scales */
  function lin(d0, d1, r0, r1) {
    var s = function (v) { return r0 + (v - d0) / (d1 - d0) * (r1 - r0); };
    s.inv = function (p) { return d0 + (p - r0) / (r1 - r0) * (d1 - d0); };
    return s;
  }
  function log(d0, d1, r0, r1) {
    var a = Math.log(d0), b = Math.log(d1);
    return function (v) { return r0 + (Math.log(v) - a) / (b - a) * (r1 - r0); };
  }
  function range(a, b, step) { var o = []; for (var v = a; v <= b + step * 1e-6; v += step) o.push(+v.toFixed(8)); return o; }

  function frame(host, H, m) {
    var W = Math.max(260, Math.round(host.clientWidth));
    host.textContent = "";
    var svg = el("svg", { viewBox: "0 0 " + W + " " + H, width: W, height: H, "aria-hidden": "true" }, host);
    return { host: host, svg: svg, W: W, H: H, x0: m.l, x1: W - m.r, y0: H - m.b, y1: m.t };
  }
  function text(f, x, y, s, a) {
    a = a || {};
    return el("text", { x: x, y: y, "text-anchor": a.anchor, class: a.cls, "dominant-baseline": a.base, transform: a.transform }, a.to || f.svg, s);
  }
  function rule(f, x1, y1, x2, y2, a) {
    a = a || {};
    return el("line", { x1: x1, y1: y1, x2: x2, y2: y2, stroke: a.c || "var(--grid)", "stroke-width": a.w || 1, "stroke-dasharray": a.dash, "shape-rendering": a.dash ? null : "crispEdges" }, a.to || f.svg);
  }

  /* horizontal gridlines with labels in the left margin; the zero or base line is darker */
  function yAxis(f, s, vals, fmt, o) {
    o = o || {};
    vals.forEach(function (v) {
      rule(f, f.x0, s(v), f.x1, s(v), { c: v === o.base ? "var(--mute2)" : "var(--grid)" });
      text(f, f.x0 - 8, s(v), fmt(v), { anchor: "end", base: "central" });
    });
  }
  function xAxis(f, s, vals, fmt, o) {
    o = o || {};
    var y = o.y == null ? f.y0 : o.y;
    if (o.line !== false) rule(f, f.x0, y, f.x1, y, { c: "var(--mute2)" });
    vals.forEach(function (v) {
      if (o.tick !== false) rule(f, s(v), y, s(v), y + 5, { c: "var(--mute2)" });
      text(f, s(v), y + 19, fmt(v), { anchor: "middle" });
    });
  }
  function d(pts) {
    var out = "", pen = false;
    pts.forEach(function (p) {
      if (!p || p[1] == null || !isFinite(p[1])) { pen = false; return; }
      out += (pen ? "L" : "M") + p[0].toFixed(1) + " " + p[1].toFixed(1);
      pen = true;
    });
    return out;
  }
  function line(f, pts, a) {
    return el("path", { d: d(pts), fill: "none", stroke: a.c, "stroke-width": a.w || 2, "stroke-linejoin": "round", "stroke-linecap": a.cap || "round", "stroke-dasharray": a.dash, opacity: a.o }, a.to || f.svg);
  }
  function area(f, up, lo, a) {
    return el("path", { d: d(up) + "L" + d(lo.slice().reverse()).slice(1) + "Z", fill: a.c, "fill-opacity": a.o == null ? 1 : a.o, stroke: a.stroke, "stroke-width": a.sw }, a.to || f.svg);
  }
  function dot(f, x, y, c, r, to) {
    return el("circle", { cx: x, cy: y, r: r || 4.5, fill: c, stroke: "var(--surface)", "stroke-width": 2 }, to || f.svg);
  }
  /* bar from the baseline b to the value v, rounded at the data end only */
  function bar(f, x, y, w, h, c, dir, to) {
    var r = Math.min(4, w / 2, h / 2);
    if (w < .5 || h < .5) return el("rect", { x: x, y: y, width: Math.max(w, .01), height: Math.max(h, .01), fill: c }, to || f.svg);
    var p = dir === "right" ? "M" + x + " " + y + "h" + (w - r) + "a" + r + " " + r + " 0 0 1 " + r + " " + r + "v" + (h - 2 * r) + "a" + r + " " + r + " 0 0 1 " + -r + " " + r + "h" + -(w - r) + "z"
      : dir === "left" ? "M" + (x + w) + " " + y + "h" + -(w - r) + "a" + r + " " + r + " 0 0 0 " + -r + " " + r + "v" + (h - 2 * r) + "a" + r + " " + r + " 0 0 0 " + r + " " + r + "h" + (w - r) + "z"
      : dir === "up" ? "M" + x + " " + (y + h) + "v" + -(h - r) + "a" + r + " " + r + " 0 0 1 " + r + " " + -r + "h" + (w - 2 * r) + "a" + r + " " + r + " 0 0 1 " + r + " " + r + "v" + (h - r) + "z"
      : "M" + x + " " + y + "v" + (h - r) + "a" + r + " " + r + " 0 0 0 " + r + " " + r + "h" + (w - 2 * r) + "a" + r + " " + r + " 0 0 0 " + r + " " + -r + "v" + -(h - r) + "z";
    return el("path", { d: p, fill: c }, to || f.svg);
  }

  /* moves labels apart so that none overlap; each has y (wanted) and gets at (placed) */
  function spread(a, gap, lo, hi) {
    a.sort(function (p, q) { return p.y - q.y; });
    a.forEach(function (p, i) { p.at = Math.max(p.y, lo, i ? a[i - 1].at + (p.h || gap) : lo); });
    for (var i = a.length - 1; i >= 0; i--) {
      var max = i === a.length - 1 ? hi : a[i + 1].at - (a[i + 1].h || gap);
      if (a[i].at > max) a[i].at = max;
    }
    return a;
  }
  /* names at the right-hand end of lines, with a hairline to the line's last point */
  function ends(f, list, o) {
    o = o || {};
    spread(list, o.gap || 18, f.y1 + 4, o.hi == null ? f.y0 : o.hi);
    list.forEach(function (p) {
      var x = f.x1 + 12;
      if (Math.abs(p.at - p.y) > 3 || f.x1 - p.x > 8) el("path", { d: "M" + (p.x + 6) + " " + p.y + "L" + (f.x1 + 2) + " " + p.y + "L" + (x - 2) + " " + p.at, fill: "none", stroke: "var(--mute2)", "stroke-width": 1 }, f.svg);
      dot(f, p.x, p.y, p.c, p.r || 4.5);
      var t = el("text", { x: x + 2, y: p.at, "dominant-baseline": "central" }, f.svg);
      if (p.v != null) el("tspan", { class: "lb" }, t, p.v + " ");
      el("tspan", { class: p.strong || p.v == null ? "lb" : null }, t, p.name);
    });
  }

  /* puts each label at the first of its places that is free of other labels and of the curves;
     list: [{s, cls, at: [[x, y, anchor], ...]}], most important first; avoid: points on the curves */
  function place(f, list, avoid) {
    var boxes = Array.prototype.map.call(f.svg.querySelectorAll("text"), function (t) { var b = t.getBBox(); return [b.x - 3, b.y + 1, b.x + b.width + 3, b.y + b.height - 1]; });
    list.forEach(function (l) {
      var w = width(l.s, /\blg\b/.test(l.cls) ? 14 : 13, 600), best = null, low = Infinity;
      l.at.forEach(function (p) {
        if (!p || low === 0) return;
        var x = p[2] === "end" ? p[0] - w : p[2] === "middle" ? p[0] - w / 2 : p[0], b = [x, p[1] - 12, x + w, p[1] + 3];
        if (b[0] < 0 || b[2] > f.W || b[1] < 0 || b[3] > f.H) return;
        if (boxes.some(function (q) { return b[0] < q[2] && b[2] > q[0] && b[1] < q[3] && b[3] > q[1]; })) return;
        var n = avoid.filter(function (q) { return q && q[0] > b[0] - 3 && q[0] < b[2] + 3 && q[1] > b[1] && q[1] < b[3]; }).length;
        if (n < low) { low = n; best = [p, b]; }
      });
      if (!best) return;
      text(f, best[0][0], best[0][1], l.s, { anchor: best[0][2], cls: l.cls });
      boxes.push(best[1]);
    });
  }

  function key(host, items) {
    var k = html("div", "key", host);
    items.forEach(function (i) {
      var s = html("span", "", k), m = html("i", i[2] === "line" ? "ln" : "", s);
      m.style.background = i[1];
      s.appendChild(document.createTextNode(i[0]));
    });
  }

  /* ---------------------------------------------------------------- reading values
     stops: [{x, y, head, rows: [[value, name, colour]], dots: [[x, y, colour]], box: [x, y, w, h], hit, r, c}]
     box is the mark that is outlined, hit an optional larger area that answers for it
     by: "x" picks the nearest column, "xy" the nearest mark */
  var owner = null;
  function reader(f, stops, o) {
    o = o || {};
    var h = f.host;
    h._r = { f: f, stops: stops, o: o, at: -1, layer: el("g", { "pointer-events": "none" }, f.svg) };
    if (h._on) return;
    h._on = true;
    h.tabIndex = 0;
    h.addEventListener("pointermove", function (e) { pick(h, e); });
    h.addEventListener("pointerdown", function (e) { pick(h, e); });
    h.addEventListener("pointerleave", function (e) { if (e.pointerType === "mouse") hide(h); });
    h.addEventListener("blur", function () { hide(h); });
    h.addEventListener("focus", function () { if (h.matches(":focus-visible")) show(h, h._r.at < 0 ? h._r.stops.length - 1 : h._r.at); });
    h.addEventListener("keydown", function (e) {
      var r = h._r, i = r.at < 0 ? r.stops.length - 1 : r.at, s = r.stops[i], j = i;
      if (e.key === "Escape") return hide(h);
      if (e.key === "Home") j = 0; else if (e.key === "End") j = r.stops.length - 1;
      else if (e.key === "ArrowRight") j = Math.min(i + 1, r.stops.length - 1);
      else if (e.key === "ArrowLeft") j = Math.max(i - 1, 0);
      else if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        if (s.r == null) return;
        var want = s.r + (e.key === "ArrowDown" ? 1 : -1);
        j = -1;
        r.stops.forEach(function (q, k) { if (q.r === want && (j < 0 || Math.abs(q.c - s.c) < Math.abs(r.stops[j].c - s.c))) j = k; });
        if (j < 0) j = i;
      } else return;
      e.preventDefault();
      show(h, j);
    });
  }
  function pick(h, e) {
    var r = h._r, box = r.f.svg.getBoundingClientRect(), k = r.f.W / box.width;
    var x = (e.clientX - box.left) * k, y = (e.clientY - box.top) * k, best = -1, bd = Infinity;
    if (y > r.f.H + 8) return hide(h);
    r.stops.forEach(function (s, i) {
      var q;
      if (r.o.by === "xy") {
        var a = s.hit || s.box, cx = a ? Math.max(a[0], Math.min(x, a[0] + a[2])) : s.x, cy = a ? Math.max(a[1], Math.min(y, a[1] + a[3])) : s.y;
        q = (cx - x) * (cx - x) + (cy - y) * (cy - y);
      } else if (r.o.panels) q = (s.panel && (y < s.panel[0] || y > s.panel[1]) ? 1e6 : 0) + Math.abs(s.x - x);
      else q = Math.abs(s.x - x);
      if (q < bd) { bd = q; best = i; }
    });
    if (r.o.by === "xy" && bd > (r.o.reach || 40) * (r.o.reach || 40)) return hide(h);
    show(h, best);
  }
  function show(h, i) {
    var r = h._r, s = r.stops[i], f = r.f;
    if (!s) return;
    r.at = i;
    owner = h;
    r.layer.textContent = "";
    if (r.o.by !== "xy") rule(f, s.x, s.panel ? s.panel[0] : f.y1, s.x, s.panel ? s.panel[1] : f.y0, { c: "var(--ink)", to: r.layer });
    if (s.box) el("rect", { x: s.box[0] - 1.5, y: s.box[1] - 1.5, width: s.box[2] + 3, height: s.box[3] + 3, fill: "none", stroke: "var(--ink)", "stroke-width": 2, rx: 2 }, r.layer);
    (s.dots || []).forEach(function (q) { dot(f, q[0], q[1], q[2], 5.5, r.layer); });
    /* the card takes its colours from the field the chart sits on, so every series key stays visible */
    var cs = getComputedStyle(h);
    tip.style.background = cs.getPropertyValue("--surface");
    tip.style.color = cs.getPropertyValue("--ink");
    tip.style.borderColor = cs.getPropertyValue("--mute2");
    tip.textContent = "";
    html("div", "th", tip, s.head);
    s.rows.forEach(function (q) {
      var t = html("div", "tr", tip);
      if (q[2]) html("i", "", t).style.background = cs.getPropertyValue(q[2].slice(4, -1)) || q[2];
      html("b", "", t, q[0]);
      html("span", "", t, q[1]);
    });
    tip.hidden = false;
    var box = f.svg.getBoundingClientRect(), k = box.width / f.W, w = tip.offsetWidth, hh = tip.offsetHeight;
    var X = box.left + s.x * k, Y = box.top + (s.y == null ? f.y1 + 10 : s.y) * k, vw = document.documentElement.clientWidth;
    var left = X + 16 + w > vw - 8 ? X - 16 - w : X + 16;
    if (left < 8) left = Math.max(8, Math.min(X - w / 2, vw - w - 8));
    var top = s.y == null ? Y : Y - hh - 14;
    if (s.y != null && top < 56) top = Y + 18;
    tip.style.left = left + window.scrollX + "px";
    tip.style.top = top + window.scrollY + "px";
    h.setAttribute("aria-label", h._name + ". " + s.head + ": " + s.rows.map(function (q) { return q[1] + " " + q[0]; }).join(", "));
  }
  function hide(h) {
    if (!h._r) return;
    h._r.layer.textContent = "";
    h._r.at = -1;
    if (owner === h) tip.hidden = true;
  }

  /* ---------------------------------------------------------------- registry */
  function add(id, spec) { figs[id] = spec; }
  /* a label that runs past either edge slides back inside the drawing */
  function inside(host) {
    host.querySelectorAll("svg").forEach(function (s) {
      var W = s.viewBox.baseVal.width;
      s.querySelectorAll("text:not([transform])").forEach(function (t) {
        var b = t.getBBox(), over = b.x + b.width - W, under = -b.x;
        if (over > .5) t.setAttribute("x", +t.getAttribute("x") - over); else if (under > .5) t.setAttribute("x", +t.getAttribute("x") + under);
      });
    });
  }
  function draw(id) {
    var host = document.getElementById("p-" + id), spec = figs[id];
    if (!host || !spec) return;
    if (!host._name) {
      host._name = "Chart. " + host.closest("figure").querySelector("h3").textContent;
      host.setAttribute("role", "img");
      host.setAttribute("aria-label", host._name + ". Use the arrow keys to read values.");
    }
    host._w = host.clientWidth;
    spec.draw(host);
    inside(host);
    var t = document.getElementById("t-" + id);
    if (t && !t.hidden) table(id);
  }
  function cells(id) { return figs[id].table(); }
  function table(id) {
    var t = document.getElementById("t-" + id), c = cells(id), tb = document.createElement("table");
    var tr = tb.createTHead().insertRow();
    c.head.forEach(function (x) { var th = document.createElement("th"); th.scope = "col"; th.textContent = x; tr.appendChild(th); });
    var body = tb.createTBody();
    c.rows.forEach(function (r) { var q = body.insertRow(); r.forEach(function (x) { q.insertCell().textContent = x == null || x === "" ? "–" : typeof x === "number" ? num(x, Math.abs(x) >= 1000 || Number.isInteger(x) ? 0 : Math.abs(x) >= 100 ? 1 : 2) : x; }); });
    t.textContent = "";
    t.tabIndex = 0;
    t.appendChild(tb);
  }
  function csv(id) {
    var c = cells(id);
    return [c.head].concat(c.rows).map(function (r) {
      return r.map(function (x) { x = x == null ? "" : typeof x === "number" ? String(+x.toFixed(6)) : String(x); return /[",\n]/.test(x) ? '"' + x.replace(/"/g, '""') + '"' : x; }).join(",");
    }).join("\n");
  }
  function start() {
    var all = Array.prototype.slice.call(document.querySelectorAll(".plot[data-fig]"));
    var ids = new Set();
    all.forEach(function (h) { draw(h.dataset.fig); });
    var busy = false;
    var ro = new ResizeObserver(function (es) {
      es.forEach(function (e) { if (Math.abs(e.target.clientWidth - e.target._w) > 1) ids.add(e.target.dataset.fig); });
      if (busy || !ids.size) return;
      busy = true;
      requestAnimationFrame(function () { busy = false; var l = Array.from(ids); ids.clear(); l.forEach(draw); });
    });
    all.forEach(function (h) { ro.observe(h); });
    if (document.fonts && document.fonts.ready) document.fonts.ready.then(function () { all.forEach(function (h) { draw(h.dataset.fig); }); });
    addEventListener("scroll", function () { tip.hidden = true; }, { passive: true });
  }

  return { el: el, html: html, width: width, num: num, signed: signed, lin: lin, log: log, range: range, frame: frame, text: text, rule: rule, yAxis: yAxis, xAxis: xAxis,
           line: line, area: area, dot: dot, bar: bar, spread: spread, ends: ends, place: place, key: key, reader: reader, add: add, draw: draw, table: table, csv: csv, start: start, figs: figs };
})();
