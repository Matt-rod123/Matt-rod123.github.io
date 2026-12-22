"""Turns src/article.html into index.html.

Every number in the text is a reference such as {{US$~res_now~2~bn}} that is looked up in
data/derived.json (calculated), data/model_defaults.json (simulated) or data/facts.csv
(published). A reference with no record stops the build.

  {{key|fmt||suffix}}  or  {{prefix~key~fmt~suffix}}
  fmt: digits after the point; a = without its sign; y = year; w, W = in words;
       r100 = rounded to 100; z = "nil" when it rounds to zero; *10 = multiplied by 10
  [[phrase|source ids|where in the source]]  a claim without a number

Run: python3 analysis/build_site.py
"""
import csv
import html
import json
import re
from decimal import Decimal, ROUND_HALF_UP
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
WORDS = "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen sixteen seventeen eighteen nineteen twenty".split()
esc = html.escape

derived = json.loads((DATA / "derived.json").read_text())
model = json.loads((DATA / "model_defaults.json").read_text())
facts = {r["key"]: r for r in csv.DictReader(open(DATA / "facts.csv", encoding="utf-8"))}
sources = {r["id"]: r for r in csv.DictReader(open(DATA / "sources.csv", encoding="utf-8"))}

used, claims, src_used = {}, [], {}


def hid(k):
    """Page anchors use hyphens."""
    return k.replace("_", "-")


def typeset(page):
    """Curly apostrophes and unbroken units in text, never inside tags."""
    page = re.sub(r"\b(US|TT)\$ (bn|m)\b", "\\1$\u00a0\\2", page)
    return re.sub(r">([^<]+)", lambda m: ">" + re.sub(r"(?<=[\w.%)])'", "’", m.group(1).replace("&#x27;", "'")), page)


def record(key):
    if key in derived or key in model:
        r = derived.get(key) or model[key]
        return dict(value=float(r["value"]), unit=r["unit"], how=r["how"], src=r["src"],
                    kind="Simulated" if key in model else "Calculated")
    if key in facts:
        r = facts[key]
        how = r["note"] or ""
        where = "; ".join(x for x in (r["asof"], r["locator"]) if x)
        return dict(value=float(r["value"]), unit=r["unit"], how=how, where=where, src=r["source"].split(), kind="Published")
    raise SystemExit(f"No record for figure '{key}'")


def half_up(v, places):
    """Round a tie away from zero, as the charts do, so 28.5 reads 29 in both."""
    return Decimal(repr(abs(v))).quantize(Decimal(1).scaleb(-int(places)), ROUND_HALF_UP)


def number(v, fmt):
    m = re.fullmatch(r"(a?)(\d+)(y|w|W|z|r\d+)?(?:\*([\d.]+))?", fmt or "0")
    if not m:
        raise SystemExit(f"Bad format '{fmt}'")
    sign, places, mode, mult = m.groups()
    v = v * float(mult) if mult else v
    v = abs(v) if sign else v
    if mode and mode[0] == "r":
        k = int(mode[1:])
        v = round(v / k) * k
    neg = v < 0 and half_up(v, places) != 0
    if mode in ("w", "W"):
        t = WORDS[int(half_up(v, 0))]
        t = t.capitalize() if mode == "W" else t
    elif mode == "y":
        t = str(int(half_up(v, 0)))
    else:
        t = f"{half_up(v, places):,}"
    return neg, t


def show(token):
    if "~" in token:
        pre, key, fmt, suf = (token.split("~") + ["", "", ""])[:4]
    else:
        key, fmt, _, suf = (token.split("|") + ["", "", ""])[:4]
        pre = ""
    r = record(key)
    neg, t = number(r["value"], fmt)
    text = ("−" if neg else "") + pre + t + suf
    if "z" in fmt and not float(t.replace(",", "")):
        text = "nil"
    if key not in used:
        used[key] = dict(r, text=text, times=fmt.partition("*")[2])
        for s in r["src"]:
            src_used.setdefault(s, None)
    return f'<a class="n" href="#n-{hid(key)}">{esc(text, quote=False)}</a>'


def cite(m):
    phrase, ids, note = m.group(1).split("|")
    ids = ids.split()
    for i in ids:
        if i not in sources:
            raise SystemExit(f"No source '{i}'")
        src_used.setdefault(i, None)
    k = f"c{len(claims) + 1}"
    claims.append(dict(id=k, text=html.unescape(re.sub(r"<[^>]+>|\{\{[^}]*\}\}", "", phrase)), note=html.unescape(note), src=ids))
    return f'<a class="n c" href="#n-{k}">{phrase}</a>'


def link(i, short=True):
    s = sources[i]
    return f'<a href="{esc(s["url"])}" target="_blank" rel="noopener" title="{esc(s["publisher"] + ": " + s["title"])}">{esc(s["short"] if short else s["title"])}</a>'


def figure(m):
    attrs, body = m.group(1), m.group(2).strip().split("\n")
    fid = re.search(r'id="([^"]+)"', attrs).group(1)
    ids = re.search(r'src="([^"]*)"', attrs).group(1).split()
    for i in ids:
        if i not in sources:
            raise SystemExit(f"No source '{i}'")
        src_used.setdefault(i, None)
    cls = "fig" + "".join(" " + c for c in ("tall", "bare") if re.search(rf"\b{c}\b(?!=)", re.sub(r'"[^"]*"', "", attrs)))
    title, sub, rest = body[0], body[1], "\n".join(body[2:])
    links = "; ".join(link(i) for i in ids)
    level = ' aria-level="2"' if fid == "held" else ""  # the opening chart sits directly under the page title
    return f'''<figure class="{cls}" id="f-{fid}">
<figcaption><h3{level}>{title}</h3><p>{sub}</p></figcaption>
{rest}
<div class="plot" id="p-{fid}" data-fig="{fid}"></div>
<div class="tv" id="t-{fid}" hidden></div>
<div class="ff"><p>{"Source" if len(ids) == 1 else "Sources"}: {links}</p><div class="fb"><button type="button" class="lk" data-act="table" data-for="{fid}" aria-expanded="false" aria-controls="t-{fid}">Show table</button><button type="button" class="lk" data-act="copy" data-for="{fid}">Copy data</button></div></div>
</figure>'''


def stacked(m):
    """Repeats each column heading on its cells, because phones show the table as a list."""
    heads = [esc(html.unescape(re.sub(r"<[^>]+>", "", h))) for h in re.findall(r"<th>(.*?)</th>", m.group(0))]

    def row(r):
        i = iter(heads)
        return re.sub(r"<td>", lambda _: f'<td data-l="{next(i)}">', r.group(0))
    return re.sub(r"<tr><td>.*?</tr>", row, m.group(0), flags=re.S)


def ledger():
    rows = []
    for k, r in used.items():
        v = r["value"]
        exact = f"{v:,.4f}".rstrip("0").rstrip(".") if abs(v) < 1e4 else f"{v:,.1f}".rstrip("0").rstrip(".")
        if r["unit"] in ("year", "") and float(v).is_integer():
            exact = str(int(v))
        exact = exact.replace("-", "−") + (f" × {r['times']}" if r["times"] else "")
        where = f'<small>{esc(r["where"], quote=False)}</small>' if r.get("where") else ""
        links = "; ".join(link(i) for i in r["src"]) or '<a href="js/models.js">js/models.js</a>'
        rows.append(f'<tr id="n-{hid(k)}"><td data-l="On the page"><b>{esc(r["text"], quote=False)}</b></td><td data-l="Exact value">{exact} <span class="u">{esc(r["unit"], quote=False)}</span></td>'
                    f'<td data-l="{r["kind"]}"><span class="hw">{esc(r["how"], quote=False)}</span>{where}</td><td data-l="Source">{links}</td></tr>')
    for c in claims:
        links = "; ".join(link(i) for i in c["src"])
        rows.append(f'<tr id="n-{c["id"]}"><td data-l="Statement" colspan="2"><b>{esc(c["text"], quote=False)}</b></td><td data-l="In the source"><span class="hw">{esc(c["note"], quote=False)}</span></td><td data-l="Source">{links}</td></tr>')
    return (f'<p class="read" id="q-n" aria-live="polite">{len(used)} figures and {len(claims)} statements</p><div class="scroll led"><table class="stack" id="ledger">'
            '<thead><tr><th>On the page</th><th>Exact value</th><th>How it was obtained</th><th>Source</th></tr></thead><tbody>' + "\n".join(rows) + "</tbody></table></div>")


FILES = [
    ("derived.json", "All calculated figures, with formula and source"), ("model_defaults.json", "All simulated figures at the opening settings"),
    ("facts.csv", "Published figures quoted directly, with location in the source"), ("sources.csv", "Source list"), ("raw_files.csv", "Address of each official file and series used"),
    ("annual.csv", "Yearly series: reserves, balance of payments, GDP, exchange market, births, debt"), ("bop_before_2011.csv", "External accounts, 2005 to 2010, as first published"), ("neighbour.csv", "Jamaica and Trinidad and Tobago: reserves, exchange rate, GDP, current account"),
    ("reserves_monthly.csv", "Net reserves and import cover by month"), ("reserves_quarterly.csv", "Net reserves by quarter, 2018 to 2023"),
    ("fiscal.csv", "Central government accounts by fiscal year"), ("fiscal_partyear.csv", "Energy revenue and spending within the year"), ("imf_energy_revenue.csv", "Energy revenue, IMF definition, with projections"),
    ("fx_market_periods.csv", "Dollars bought from and sold to the public, part years"), ("fx_market_monthly.csv", "Dollars bought and sold by month"), ("dollar_flows.csv", "Energy tax paid in dollars, dollars sold to banks and Central Bank sales, by fiscal year"), ("fx_deposits_by_size.csv", "Foreign-currency deposits by size of account"),
    ("commodity_prices.csv", "Energy prices by quarter"), ("brent_annual.csv", "Brent, yearly average"), ("brent_fiscal.csv", "Brent, fiscal-year average"),
    ("gas_monthly.csv", "Gas output, EOG's part of it, and use by month"), ("plants_monthly.csv", "Output of LNG trains and petrochemical plants by month"), ("gas_projects.csv", "Seven gas projects: first gas and peak"),
    ("gdp_quarterly.csv", "Quarterly GDP by industry"), ("production_index.csv", "Index of Domestic Production by industry"), ("hours_index.csv", "Index of hours worked by industry"), ("producer_prices.csv", "Producer price index by line"),
    ("cpi_monthly.csv", "Consumer prices by section"), ("activity_indices.csv", "Central Bank activity index beside official GDP growth"), ("exports_sitc.csv", "Goods exports by section"),
    ("population_age.csv", "Official population by age group"), ("labour_force_age.csv", "Labour force survey by age group"),
    ("weo_vintages.csv", "IMF growth forecasts, April 2008 to April 2025"), ("growth_outturn.csv", "Growth as later recorded"),
]


def files():
    have = {p.name for p in DATA.iterdir()}
    named = {f for f, _ in FILES}
    if have != named:
        raise SystemExit(f"File list out of step: {sorted(have ^ named)}")
    rows = "".join(f'<li><a href="data/{f}">{f}</a><span>{esc(t, quote=False)}</span><button type="button" class="lk" data-act="file" data-file="{f}">Copy</button></li>' for f, t in FILES)
    return f'<ul class="files">{rows}</ul>'


def source_list():
    rows = []
    for i, s in sources.items():
        if i not in src_used:
            continue
        rows.append(f'<li id="s-{hid(i)}"><b>{esc(s["publisher"], quote=False)}</b> {link(i, False)}<span>{esc(s["published"], quote=False)}</span></li>')
    return f'<ol class="srcl">{"".join(rows)}</ol>'


NAV = [("test", "The test"), ("prices", "Held prices"), ("dollar", "Dollars"), ("leak", "The leak"), ("reserves", "Reserves"), ("gas", "Gas"), ("state", "The state"),
       ("gauges", "The gauges"), ("people", "People"), ("bet", "The bet"), ("against", "Objections"), ("watch", "Watchlist"), ("check", "Check the work")]

t = (ROOT / "src" / "article.html").read_text(encoding="utf-8")
def halves(s):
    """Rows that hold only text get two equal columns."""
    at = 0
    while (at := s.find('<div class="row', at)) >= 0:
        depth, end = 0, at
        for m in re.finditer(r"<div\b|</div>", s[at:]):
            depth += 1 if m.group(0) == "<div" else -1
            if depth == 0:
                end = at + m.end()
                break
        if "<x-fig" not in s[at:end] and "tblbox" not in s[at:end]:
            s = s[:at] + '<div class="row two' + s[at + len('<div class="row'):]
        at += 15
    return s


t = halves(t)
t = re.sub(r'<table class="stack.*?</table>', stacked, t, flags=re.S)
t = re.sub(r"<x-fig ([^>]*)>\n(.*?)</x-fig>", figure, t, flags=re.S)
t = re.sub(r"\[\[(.*?)\]\]", cite, t, flags=re.S)
t = re.sub(r"\{\{(.*?)\}\}", lambda m: show(m.group(1)), t)
t = t.replace("<x-ledger/>", ledger()).replace("<x-files/>", files()).replace("<x-sources/>", source_list())
if re.search(r"\{\{|\}\}|\[\[|\]\]|<x-", t):
    raise SystemExit("Unresolved marker: " + re.search(r".{60}(\{\{|\}\}|\[\[|\]\]|<x-).{60}", t, re.S).group(0))

shell = (ROOT / "src" / "shell.html").read_text(encoding="utf-8")
nav = "".join(f'<a href="#{i}">{n}</a>' for i, n in NAV)
for i, _ in NAV:
    if f'id="{i}"' not in t:
        raise SystemExit(f"Navigation target '{i}' is missing")
out = shell.replace("<!--nav-->", nav).replace("<!--article-->", typeset(t))
ids = re.findall(r'\sid="([^"]+)"', out)
if len(ids) != len(set(ids)):
    raise SystemExit(f"Repeated ids: {sorted({i for i in ids if ids.count(i) > 1})}")
for h in re.findall(r'href="#([^"]+)"', out):
    if h not in ids:
        raise SystemExit(f"Link to a missing place: #{h}")
(ROOT / "index.html").write_text(out, encoding="utf-8")
idle = [i for i in sources if i not in src_used]
print(f"{len(used)} figures, {len(claims)} statements, {len(src_used)} of {len(sources)} sources cited" + (f"; not cited: {', '.join(idle)}" if idle else ""))
