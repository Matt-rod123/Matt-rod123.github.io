/* Page behaviour: section links, "where does this come from" boxes, sliders, scenarios, search, copy. */
(function (C, M, S) {
  "use strict";
  var $ = function (id) { return document.getElementById(id); };
  var num = C.num;

  /* ---------------------------------------------------------------- where a number comes from */
  var pop = $("pop"), open = null;
  function close(back) {
    if (!open) return;
    var a = open;
    open = null;
    a.removeAttribute("aria-expanded");
    pop.hidden = true;
    if (back) a.focus();
  }
  function explain(a) {
    var row = $(a.hash.slice(1));
    if (!row) return;
    close();
    open = a;
    a.setAttribute("aria-expanded", "true");
    pop.textContent = "";
    var td = row.cells, said = td.length === 3;
    var k = C.html("p", "pk", pop, said ? "In the source" : td[2].dataset.l);
    if (!said) {
      var v = C.html("p", "pv", pop);
      v.append(td[1].firstChild.textContent.trim() + " ");
      C.html("span", "", v, td[1].querySelector(".u").textContent);
    }
    var body = td[td.length - 2];
    C.html("p", "", pop, body.querySelector(".hw").textContent);
    var sm = body.querySelector("small");
    if (sm) C.html("p", "pk", pop, sm.textContent);
    var src = C.html("p", "ps", pop);
    src.append("Source: ");
    Array.prototype.forEach.call(last(td).childNodes, function (n) { src.append(n.cloneNode(true)); });
    var to = C.html("p", "pa", pop), l = C.html("a", "", to, "See it in the full list");
    l.href = "#" + row.id;
    l.addEventListener("click", function () { $("q").value = ""; filter(); close(); });
    var b = C.html("button", "", pop, "×");
    b.type = "button";
    b.setAttribute("aria-label", "Close");
    b.addEventListener("click", function () { close(true); });
    pop.hidden = false;
    var r = a.getClientRects()[0], vw = document.documentElement.clientWidth, w = pop.offsetWidth, h = pop.offsetHeight;
    var top = r.bottom + 8;
    if (top + h > innerHeight - 8 && r.top - h - 8 > 56) top = r.top - h - 8;
    pop.style.left = Math.max(16, Math.min(r.left, vw - w - 16)) + scrollX + "px";
    pop.style.top = top + scrollY + "px";
    pop.tabIndex = -1;
    pop.focus({ preventScroll: true });
  }
  function last(a) { return a[a.length - 1]; }
  document.addEventListener("click", function (e) {
    var a = e.target.closest && e.target.closest("a.n");
    if (a) {
      if (e.metaKey || e.ctrlKey || e.shiftKey) return;
      e.preventDefault();
      if (open === a) close(); else explain(a);
    } else if (open && !pop.contains(e.target)) close();
  });
  document.addEventListener("keydown", function (e) { if (e.key === "Escape") close(true); });

  /* ---------------------------------------------------------------- section links */
  var links = Array.prototype.slice.call(document.querySelectorAll(".nav a")), bar = document.querySelector(".nav .wrap"), now = null;
  var marks = links.map(function (a) { return $(a.hash.slice(1)); });
  function spot() {
    var i = -1;
    marks.forEach(function (m, k) { if (m.getBoundingClientRect().top < innerHeight * .35) i = k; });
    var a = links[i] || null;
    if (a === now) return;
    if (now) now.removeAttribute("aria-current");
    now = a;
    if (!a) return;
    a.setAttribute("aria-current", "true");
    if (bar.scrollWidth > bar.clientWidth) bar.scrollLeft = a.offsetLeft - bar.clientWidth / 2 + a.offsetWidth / 2;
  }
  var ticking = false;
  addEventListener("scroll", function () { if (!ticking) { ticking = true; requestAnimationFrame(function () { ticking = false; spot(); }); } }, { passive: true });

  /* ---------------------------------------------------------------- sliders */
  function pct(v) { return num(100 * v) + "%"; }
  function track(i) { i.style.setProperty("--p", 100 * (i.value - i.min) / (i.max - i.min) + "%"); }
  function tiles(host, rows) {
    host.textContent = "";
    rows.forEach(function (r) { var d = C.html("div", "", host); C.html("b", "", d, r[0]); C.html("span", "", d, r[1]); });
  }
  var BENCH = [["b-eps", "epsD", function (v) { return num(v, 2) + "%"; }], ["b-fix", "fixed", pct], ["b-sup", "epsS", function (v) { return num(v, 2) + "%"; }], ["b-que", "queue", function (v) { return "US$" + num(v / 1000, 1) + "bn"; }]];
  function bench() {
    BENCH.forEach(function (b) { $(b[0]).value = S.bench[b[1]]; $(b[0] + "-o").textContent = b[2](S.bench[b[1]]); track($(b[0])); });
    var r = M.bench(S.bench);
    tiles($("b-tiles"), r.r ? [
      ["TT$" + num(r.rate, 2), "price at which the market clears without the Central Bank, " + num(100 * (r.r - 1)) + "% above today"],
      ["TT$" + num(r.textbook, 2), "the textbook answer, with no bills fixed in TT dollars"],
      [num(r.energyChange, 0) + "%", "change in dollars sold by energy companies"],
      ["TT$" + num(r.extDebt, 0) + "bn", "added to the TT-dollar value of the state’s foreign debt"]
    ] : [["No price clears", "At these settings a dearer dollar brings in fewer dollars than it saves. The gap has to be closed another way."]]);
    C.draw("bench");
  }
  BENCH.forEach(function (b) { $(b[0]).addEventListener("input", function (e) { S.bench[b[1]] = +e.target.value; bench(); }); });
  $("b-reset").addEventListener("click", function () { Object.assign(S.bench, M.BENCH_DEFAULT); bench(); });

  var RACE = [["r-dec", "decline", function (v) { return num(100 * v, 1) + "% a year"; }], ["r-del", "delay", function (v) { return v === 0 ? "not at all" : num(12 * v) + " months"; }], ["r-sha", "delivered", pct],
    ["r-bre", "brent", function (v) { return "US$" + num(v); }], ["r-bor", "borrow", function (v) { return "US$" + num(v) + "m"; }], ["r-mov", "move", function (v) { return v ? "+" + pct(v) : "none"; }], ["r-buy", "buyers", function (v) { return num(v, 2) + "%"; }], ["r-pow", "power", function (v) { return v ? pct(v) : "none"; }]];
  var PRE = { hold: {}, all: { delay: 0, delivered: 1 }, power: { power: .3 }, move: { move: .25 }, bare: { borrow: 0 } };
  var queued = false;
  function race(runs) {
    RACE.forEach(function (b) { $(b[0]).value = S.race[b[1]]; $(b[0] + "-o").textContent = b[2](S.race[b[1]]); track($(b[0])); });
    var o = S.raceOut = M.race(S.race, runs, 20261222), i29 = o.t.indexOf(2029.5);
    document.querySelectorAll(".presets .btn").forEach(function (b) {
      var q = Object.assign({}, M.RACE_DEFAULT, PRE[b.dataset.p]);
      b.setAttribute("aria-pressed", String(Object.keys(q).every(function (k) { return Math.abs(q[k] - S.race[k]) < 1e-9; })));
    });
    $("r-buy-n").textContent = S.race.move ? "At these settings a dearer dollar closes US$" + num(M.dearer(S.race)) + "m a year of the public’s shortfall" : "Counts only when the price of a dollar moves";
    tiles($("r-tiles"), [
      [num(o.risk) + "%", "of paths fall below three months of imports before 2032"],
      [last(o.res)[2] < 50 ? "Nil" : "US$" + num(last(o.res)[2] / 1000, 1) + "bn", "median reserves at the end of 2031, against US$" + num(window.TT.v.res_now, 1) + "bn now"],
      [num(o.gas[i29][2]), "median gas output in mid-2029, million cubic feet a day, against " + num(window.TT.v.gas_h126) + " now"]
    ]);
    C.draw("race");
  }
  RACE.forEach(function (b) {
    var i = $(b[0]);
    i.addEventListener("input", function () { S.race[b[1]] = +i.value; if (!queued) { queued = true; requestAnimationFrame(function () { queued = false; race(1000); }); } });
    i.addEventListener("change", function () { S.race[b[1]] = +i.value; race(S.runs); });
  });
  document.querySelectorAll(".presets .btn").forEach(function (b) { b.addEventListener("click", function () { S.race = Object.assign({}, M.RACE_DEFAULT, PRE[b.dataset.p]); race(S.runs); }); });

  function leak() {
    var i = $("l-from"), r = S.leakSum(S.leak);
    i.value = S.leak; track(i); $("l-from-o").textContent = S.leak;
    $("l-read").textContent = "Of US$" + num(r.ca, 1) + "bn earned, US$" + num(r.lost, 1) + "bn cannot be traced: " + num(r.share) + "%. The line was negative in " + r.neg + " of " + r.n + " years.";
    C.draw("leak");
  }
  $("l-from").addEventListener("input", function (e) { S.leak = +e.target.value; leak(); });
  function boom() {
    var i = $("g-bel"), o = S.boom(S.believe);
    i.value = S.believe; track(i); $("g-bel-o").textContent = S.believe + "%";
    $("g-read").textContent = "Accept " + S.believe + "% and the economy in 2026 is " + num(Math.abs(o[2026][1] - 100), 1) + "% " + (o[2026][1] < 100 ? "smaller" : "larger") + " than in 2023. Officially it is " + num(Math.abs(o[2026][0] - 100), 1) + "% " + (o[2026][0] < 100 ? "smaller" : "larger") + ".";
    C.draw("boom");
  }
  $("g-bel").addEventListener("input", function (e) { S.believe = +e.target.value; boom(); });

  /* ---------------------------------------------------------------- search the figures */
  var rows = Array.prototype.slice.call(document.querySelectorAll("#ledger tbody tr")), words = rows.map(function (r) { return r.textContent.toLowerCase(); });
  function filter() {
    var q = $("q").value.trim().toLowerCase().split(/\s+/).filter(Boolean), n = 0;
    rows.forEach(function (r, i) { var on = q.every(function (w) { return words[i].indexOf(w) >= 0; }); r.hidden = !on; if (on) n++; });
    $("q-n").textContent = q.length ? (n ? n + " of " + rows.length + " match" : "Nothing matches. Try one word, such as reserves or births.") : rows.length + " figures and statements";
  }
  $("q").addEventListener("input", filter);

  /* ---------------------------------------------------------------- tables and copying */
  function said(b, t) { var was = b.dataset.t || (b.dataset.t = b.textContent); b.textContent = t; clearTimeout(b._t); b._t = setTimeout(function () { b.textContent = was; }, 1800); }
  function copy(b, text) {
    if (!navigator.clipboard) return said(b, "Copying is blocked here");
    navigator.clipboard.writeText(text).then(function () { said(b, "Copied"); }, function () { said(b, "Copying is blocked here"); });
  }
  document.addEventListener("click", function (e) {
    var b = e.target.closest && e.target.closest("button[data-act]");
    if (!b) return;
    if (b.dataset.act === "table") {
      var t = $("t-" + b.dataset.for), show = t.hidden;
      t.hidden = !show;
      if (show) C.table(b.dataset.for);
      b.textContent = show ? "Hide table" : "Show table";
      b.setAttribute("aria-expanded", String(show));
    } else if (b.dataset.act === "copy") copy(b, C.csv(b.dataset.for));
    else if (b.dataset.act === "file") fetch("data/" + b.dataset.file).then(function (r) { if (!r.ok) throw 0; return r.text(); }).then(function (x) { copy(b, x); }, function () { said(b, "Could not be read"); });
  });

  /* ---------------------------------------------------------------- start, and keep settings across a refresh */
  function keep() { return { leak: S.leak, believe: S.believe, bench: S.bench, race: S.race, q: $("q").value }; }
  function start(was) {
    was = was || {};
    if (was.leak) S.leak = was.leak;
    if (was.believe != null) S.believe = was.believe;
    if (was.bench) Object.assign(S.bench, was.bench);
    if (was.race) Object.assign(S.race, was.race);
    S.raceOut = M.race(S.race, S.runs, 20261222);
    C.start();
    bench(); race(S.runs); leak(); boom();
    if (was.q) $("q").value = was.q;
    filter();
    spot();
  }
  var hot = window.claude && window.claude.hot;
  if (hot && hot.snapshot) hot.snapshot(keep);
  if (hot && hot.ready) hot.ready(start); else start((hot && hot.data) || {});
})(window.Charts, window.Models, window.State);
