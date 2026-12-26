"""Recomputes the main figures a second time, without using compute.py.

Usage:  python3 check.py        (standard library only; takes about half a minute)

  1. the printed page    every linked number is the recorded value, rounded as printed
  2. the calculations    the main figures again, straight from the tables in data/, by separate code
  3. the constants       those written into js/models.js against the same tables
  4. the two models      rewritten here in Python; simulated risks with a different random generator
  5. the tables          what should add up does: budgets, dollar sales, gas use, labour force
  6. the references      every source and file named anywhere exists

Prints what disagrees and exits with an error if anything does.
"""
import csv
import html
import json
import math
import random
import re
import statistics as st
import sys
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
FX = 6.75
wrong, done = [], {}


def rows(name):
    with open(DATA / name, encoding="utf-8", newline="") as f:
        return list(csv.DictReader(f))


def same(part, what, found, expected, tol=1e-6):
    """Counts one comparison; tol is relative unless the expected value is tiny."""
    done[part] = done.get(part, 0) + 1
    if abs(found - expected) > tol * max(1, abs(expected)):
        wrong.append(f"{part}: {what} is {found:.6g} here and {expected:.6g} there")


derived = json.loads((DATA / "derived.json").read_text())
model = json.loads((DATA / "model_defaults.json").read_text())
facts = {r["key"]: r for r in rows("facts.csv")}
val = {k: float(r["value"]) for k, r in facts.items()}
val.update({k: r["value"] for k, r in model.items() if isinstance(r, dict)})
val.update({k: r["value"] for k, r in derived.items()})

# ================================================================ 1. the printed page
page = (ROOT / "index.html").read_text(encoding="utf-8")
by_anchor = {k.replace("_", "-"): k for k in val}
WORD = {w: i for i, w in enumerate("zero one two three four five six seven eight nine ten eleven twelve".split())}
for anchor, text in re.findall(r'<a class="n" href="#n-([^"]+)">([^<]*)</a>', page):
    key, text = by_anchor[anchor], html.unescape(text)
    v = abs(val[key])
    if text == "nil":
        same("page", key, 0, v, .05)
        continue
    if text.lower() in WORD:
        same("page", key, WORD[text.lower()], v)
        continue
    digits = re.search(r"\d[\d,]*(?:\.\d+)?", text).group(0).replace(",", "")
    places = len(digits.partition(".")[2])
    # as stored; in cents or per cent; for a 10% rise; from millions to billions; to the nearest hundred
    near = [abs(float(digits) - v * m) <= .5 * 10 ** -places + 1e-9 for m in (1, 100, 10, .001)] + [abs(float(digits) - v) <= 50 and float(digits) % 100 == 0]
    done["page"] = done.get("page", 0) + 1
    if not any(near):
        wrong.append(f"page: {key} is printed as {text} and recorded as {val[key]:.6g}")
    if ("−" in text) and val[key] > 0 and not key.endswith("change"):
        wrong.append(f"page: {key} is printed with a minus sign and recorded as {val[key]:.6g}")

# ================================================================ 2. the calculations
year = {}
for r in rows("annual.csv"):
    year.setdefault(r["series"], {})[int(r["year"])] = float(r["value"])
fis = {}
for r in rows("fiscal.csv"):
    fis.setdefault(r["series"], {})[int(r["fiscal_year"])] = float(r["ttm"])


def up(new, old):
    return (new - old) / old * 100


def check(key, value, tol=1e-6):
    same("calculations", key, value, derived[key]["value"], tol)


# gas, plants and prices
gas = {}
for r in rows("gas_monthly.csv"):
    y, m = r["month"].split("-")
    gas.setdefault(r["series"], {}).setdefault(int(y), {})[int(m)] = float(r["mmscfd"])


def g(s, y, a=1, z=12):
    got = [gas[s][y][m] for m in range(a, z + 1)]
    return math.fsum(got) / len(got)


now = {s: g(s, 2026, 1, 6) for s in ("production", "eog_production", "lng", "ammonia", "power", "total_use")}
check("gas_2014", g("production", 2014)); check("gas_h126", now["production"])
check("gas_q2_change", up(g("production", 2026, 4, 6), g("production", 2025, 4, 6)))
check("gas_june_yoy", up(g("production", 2026, 6, 6), g("production", 2025, 6, 6)))
check("gas_fall_2014", -up(now["production"], g("production", 2014)))
check("gas_h1_change", up(now["production"], g("production", 2025, 1, 6)))
check("gas_ex_eog", up(now["production"] - now["eog_production"], g("production", 2025, 1, 6) - g("eog_production", 2025, 1, 6)))
for s in ("lng", "ammonia"):
    check(f"use_{s}_yoy", up(now[s], g(s, 2025, 1, 6)))
for s in ("lng", "ammonia", "power"):
    check(f"cut_{s}", -up(now[s], g(s, 2014)))
check("loss_share_lng", (g("lng", 2014) - now["lng"]) / (g("total_use", 2014) - now["total_use"]) * 100)
made = {}
for r in rows("plants_monthly.csv"):
    made[r["product"], r["month"]] = made.get((r["product"], r["month"]), 0) + float(r["output"])
spring = lambda p, y: sum(made[p, f"{y}-0{m}"] for m in (4, 5, 6))
check("vol_ammonia_q2", up(spring("ammonia", 2026), spring("ammonia", 2025)))
price = {(r["commodity"], r["period"]): float(r["value"]) for r in rows("commodity_prices.csv")}
for k, n in (("ecpi", "Energy commodity price index"), ("brent", "Brent crude"), ("ammonia", "Ammonia")):
    check(f"px_{k}_q2", up(price[n, "2026Q2"], price[n, "2025Q2"]))
check("stack", sum(float(r["peak_mmscfd"]) for r in rows("gas_projects.csv")))
check("stack_ratio", 100 * val["stack"] / now["production"])
per_mcf = year["bop_gas_exports"][2025] / (g("lng", 2025) * .365)
check("mcf_lng", per_mcf)
check("mcf_pet", year["bop_petrochemical_exports"][2025] / (sum(g(s, 2025) for s in ("ammonia", "methanol", "ammonia_derivatives")) * .365))
check("power_forgone", g("power", 2025) * .365 * per_mcf)
check("gas_2122", up(g("production", 2022), g("production", 2021)))

# the state's money
part = {(r["series"], r["period"]): float(r["ttm"]) for r in rows("fiscal_partyear.csv")}
er = fis["energy_revenue"]
check("erev_q2", up(part["energy_revenue", "2026-04/06"], part["energy_revenue", "2025-04/06"]))
for t in ("2025-04/06", "2026-04/06"):
    same("calculations", f"parts of energy revenue, {t}", part["energy_tax", t] + part["energy_nontax", t], part["energy_revenue", t], 1e-4)
same("calculations", "three quarters of energy revenue", sum(part["energy_revenue", p] for p in ("2025-10/12", "2026-01/03", "2026-04/06")), part["energy_revenue", "Oct 2025-Jun 2026"], 1e-4)
extra = st.mean((er[2024] - part["energy_revenue", "fiscal 2024"], er[2025] - part["energy_revenue", "fiscal 2025"]))
full = er[2026] - extra
rest = full - part["energy_revenue", "Oct 2025-Jun 2026"]
check("erev_last_q", rest / 1000); check("erev_last_q_share", rest / full * 100); check("erev_fy26_growth", up(er[2026], er[2025]))
GDP26 = 179597.1
check("deficit_26", (fis["expenditure"][2026] - fis["revenue"][2026]) / GDP26 * 100, 2e-3)
check("debt_service_share", year["mof_debt_service"][2026] / fis["revenue"][2026] * 100)
check("capex_fall", up(fis["capital_expenditure"][2026], fis["capital_expenditure"][2023]))
check("debt_service_share25", year["mof_debt_service"][2025] / fis["revenue"][2025] * 100)
check("refunds_gdp", val["refunds_owed"] * 1e5 / GDP26); check("ttec_gdp", val["ttec_ngc"] * 1e5 / GDP26)
check("erev_x_2122", er[2022] / er[2021]); check("repay_26", -fis["external_repayment"][2026] / 1000); check("borrow_26", fis["external_borrowing"][2026] / 1000)
imf = {int(r["fiscal_year"]): r for r in rows("imf_energy_revenue.csv")}
rev27 = float(imf[2027]["imf_energy_revenue_pct_gdp"]) / 100 * float(imf[2027]["imf_nominal_gdp_ttbn"])
wider = st.mean(float(imf[y]["imf_energy_revenue_ttm"]) - er[y] for y in (2024, 2025, 2026)) / 1000
ours = val["budget_oilrev"] + 15.2331 - 11.254                 # the budget for 2027, on the wider count of the Ministry's review of 2026
check("imf_rev27", rev27); check("imf_def_gap", wider); check("budget_wide27", ours); check("imf_gap_net", rev27 - ours - wider)
check("imf_gap_gdp", (rev27 - ours - wider) / float(imf[2027]["imf_nominal_gdp_ttbn"]) * 100)

# the dollar market
buy, sell, X = year["fx_purchases_public"], year["fx_sales_public"], year["exports_gs"]
ys = list(range(2015, 2026))
FY = {int(r["fiscal_year"]): r for r in rows("dollar_flows.csv")}
tax, bank, deal = ([float(FY[y][k]) for y in ys] for k in ("energy_tax_usm", "bought_from_public_usm", "sold_to_dealers_usm"))
abroad = [(X[y - 1] + 3 * X[y]) / 4 for y in ys]                # October to September, from calendar years


def slope(xs, zs):
    """Least squares: slope and its standard error."""
    f = st.linear_regression(xs, zs)
    s2 = sum((z - f.intercept - f.slope * x) ** 2 for x, z in zip(xs, zs)) / (len(xs) - 2)
    return f.slope, math.sqrt(s2 / ((len(xs) - 1) * st.variance(xs)))


logs = lambda v: [math.log(x) for x in v]
both = [t + b for t, b in zip(tax, bank)]
for k, v in (("fx", bank), ("tax", tax), ("both", both)):
    found = slope(logs(abroad), logs(v))
    check(f"{k}_elast", found[0]); check(f"{k}_elast_se", found[1])
check("fx_elast_cal", slope(logs(X[y] for y in ys), logs(buy[y] for y in ys))[0])
at22 = ys.index(2022)
check("fx_pass_2122", 100 * (bank[at22] - bank[at22 - 1]) / (abroad[at22] - abroad[at22 - 1]))
check("home_share", 100 * sum(both[at22:]) / sum(abroad[at22:])); share = [100 * a / b for a, b in zip(both, abroad)]; check("home_lo", min(share)); check("home_hi", max(share))
check("deal_lo", min(deal[5:]) / 1000); check("deal_hi", max(deal[5:]) / 1000); check("deal_ten", sum(deal[1:]) / 1000); check("taxd_ten", sum(tax[1:]) / 1000)
found = slope([er[y] / FX for y in range(2021, 2026)], tax[6:])
check("doors_slope", found[0]); check("doors_slope_se", found[1])
tax_tt, by_energy = er[2025] / FX - tax[-1], bank[-1] * val["energy_share25"] / 100
check("tt_tax_25", tax_tt); check("en_bank_25", by_energy); check("local_tax_share", 100 * tax_tt / by_energy); check("fixed_ceiling", 1 - tax_tt / by_energy); check("tax_shift", 100 * tax_tt / bank[-1])
check("power_home", g("power", 2025) * .365 * per_mcf * sum(both[at22:]) / sum(abroad[at22:]))
check("power_home_share", 100 * g("power", 2025) * .365 * per_mcf * sum(both[at22:]) / sum(abroad[at22:]) / year["fx_cbtt_sales"][2025])
check("fx_sales_yoy", up(sell[2025], sell[2024]))
# had a dollar cost a quarter more since 2016
for k, cut in (("lo", .25), ("mid", .8), ("hi", 1)):
    esh = val["energy_share25"] / 100
    check(f"since16_{k}", sum((sell[y] - sell[y] / 1.25 ** cut) - (buy[y] - buy[y] * (esh * (.4 / 1.25 + .6) + (1 - esh) * 1.25 ** .3)) for y in range(2016, 2026)) / 1000)
span = {r["period"]: float(r["purchases_from_public_usm"]) for r in rows("fx_market_periods.csv")}
month = {r["month"]: float(r["purchases_from_public_usm"]) for r in rows("fx_market_monthly.csv")}
check("fxbuy_11m", up(span["Oct 2025-Jul 2026"] + month["2026-08"], span["Oct 2024-Jul 2025"] + month["2025-08"]))
# the same eleven months cut in three; the parts have to add up to the whole
now3 = [span["Oct 2025-Jul 2026"] - span["Jan-Apr 2026"] - month["2026-05"] - month["2026-06"] - month["2026-07"], span["Jan-Apr 2026"], sum(month[f"2026-0{k}"] for k in (5, 6, 7, 8))]
late25 = buy[2025] - span["Jan-Apr 2025"] - month["2025-07"] - month["2025-08"] - month["2025-09"] - now3[0]                                          # May and June 2025
then3 = [span["Oct 2024-Jul 2025"] - span["Jan-Apr 2025"] - late25 - month["2025-07"], span["Jan-Apr 2025"], late25 + month["2025-07"] + month["2025-08"]]
for k, a, b in zip(("od", "ja", "ma"), now3, then3):
    check(f"fxbuy_{k}", up(a, b))
same("calculations", "three parts of the eleven months", up(sum(now3), sum(then3)), val["fxbuy_11m"])
# the IMF's coefficients: its own figure for the country, its currency test on later data, and the price of a dollar they imply
M, usd = year["imports_gs"], year["gdp_usd"]
check("eba_eta", sum((-.46 * X[y] - .25 * M[y]) / usd[y] for y in ys) / 11)
check("reer_new", (4.8 - .3 - 3.9) / -.3); check("reer_untraced", (4.8 - 2.2 - .3 - 3.9) / -.3)
energy_x = year["bop_energy_exports"][2025]
check("energy_x_share", energy_x / X[2025] * 100)
for name, moves in (("fx_imf_all", X[2025]), ("fx_imf_fixed", X[2025] - energy_x)):
    r = 1.0
    while moves * (r ** .46 - 1) + M[2025] * (1 - r ** -.25) < sell[2025] - buy[2025]:
        r += 1e-5
    check(name, val["rate_now"] * r, 1e-4)
check("tob_air_fall", up(val["tob_air25"], val["tob_air19"])); check("tri_air_fall", up(val["tri_air25"], val["tri_air19"])); check("tob_air_5m", up(val["tob_air_5m26"], val["tob_air_5m25"]))
dep = rows("fx_deposits_by_size.csv")
check("dep_big_share", 100 * int(dep[-1]["usd"]) / sum(int(r["usd"]) for r in dep))
check("dep_big_n_share", 100 * int(dep[-1]["accounts"]) / sum(int(r["accounts"]) for r in dep))
check("fxdep_vs_res", val["fxdep_now"] / 5.2876 * 100)

# the external accounts
ca, neo = year["current_account"], year["net_errors_omissions"]
fifteen = range(2011, 2026)
check("ca_sum", math.fsum(ca[y] for y in fifteen) / 1000); check("neo_sum", -math.fsum(neo[y] for y in fifteen) / 1000)
check("neo_share", -sum(neo[y] for y in fifteen) / sum(ca[y] for y in fifteen) * 100)
minus = sum(neo[y] < 0 for y in fifteen)
check("neo_neg", minus); check("neo_sign_p", 100 * sum(math.comb(15, k) for k in range(minus, 16)) / 2 ** 15)
starts = [-sum(neo[y] for y in range(s, 2026)) / sum(ca[y] for y in range(s, 2026)) * 100 for s in range(2011, 2022)]
check("neo_share_min", min(starts)); check("neo_share_max", max(starts))
old = rows("bop_before_2011.csv")
part1, part2, part3 = (math.fsum(float(r[k]) for r in old) / 1000 for k in ("current_account_usm", "other_private_capital_usm", "of_which_errors_usm"))
check("pre11_ca", part1); check("pre11_other", -part2); check("pre11_err", -part3); check("pre11_share", -part2 / part1 * 100)
ten = range(2011, 2021)
dug = sum(year["energy_depletion"][y] * year["gni_usd"][y] for y in ten) / 1e5
saved = sum(year["gross_capital_formation"][y] * year["gdp_usd"][y] - year["fixed_capital_consumption"][y] * year["gni_usd"][y] for y in ten) / 1e5 + sum(ca[y] for y in ten) / 1000 - dug
check("hart_dep", dug); check("hart_net", saved); check("hart_net_neo", saved + sum(neo[y] for y in ten) / 1000)
nb = {(r["country"], int(r["year"])): r for r in rows("neighbour.csv")}
jam = lambda y, k: float(nb["JAM", y][k])
check("jam_fx", up(jam(2025, "lcu_per_usd"), jam(2014, "lcu_per_usd"))); check("jam_gdp", up(jam(2025, "gdp_real_2015usm"), jam(2014, "gdp_real_2015usm")))
check("jam_res_gain", (jam(2025, "reserves_usm") - jam(2010, "reserves_usm")) / 1000); check("jam_inflow", val["jam_res_gain"] - val["jam_ca_sum"]); check("jam_ca_sum", sum(jam(y, "current_account_usm") for y in fifteen) / 1000)
check("gdp_wb_fall", -up(year["gdp_real_2015usd"][2025], year["gdp_real_2015usd"][2014]))

# reserves without the outside money
q = {r["quarter"]: float(r["net_international_reserves_usm"]) for r in rows("reserves_quarterly.csv")}
m = {r["month"]: float(r["net_international_reserves_usm"]) for r in rows("reserves_monthly.csv")}
level = [q["2020Q3"], q["2021Q3"], q["2022Q3"], q["2023Q3"], m["2024-09"], m["2025-09"], m["2026-08"]]
outside = [fis["net_external_financing"][y] / FX + (644 if y == 2021 else 0) for y in range(2021, 2027)]
under = [b - a - o for a, b, o in zip(level, level[1:], outside)]
energy = [er[y] / FX for y in range(2021, 2027)]
line = st.linear_regression(energy, under)
check("und_sum", -sum(under) / 1000); check("und_counter", (level[0] + sum(under)) / 1000)
check("und_25", under[4]); check("und_26", under[5]); check("res_change_26", level[6] - level[5]); check("ext_26", outside[5])
check("und_slope", line.slope); check("und_breakeven", -line.intercept / line.slope / 1000); check("und_r2", st.correlation(energy, under) ** 2)
fund = sum(fis["hsf_withdrawal"][y] for y in range(2021, 2027)) / FX
check("res_change_22", level[2] - level[1]); check("res_fall_6y", (level[0] - level[-1]) / 1000); check("topup_fund", fund / 1000); check("topup_loans", (sum(outside) - 644 - fund) / 1000); check("topup_sum", sum(outside) / 1000)
same("calculations", "money put in less the fall is the loss", sum(outside) / 1000 + val["res_fall_6y"], val["und_sum"])
# lowest break-even that the 95% band around the line allows, found by stepping along it
band = lambda x: 2.7764451 * math.sqrt(sum((u - line.intercept - line.slope * e) ** 2 for u, e in zip(under, energy)) / 4 * (1 / 6 + (x - st.mean(energy)) ** 2 / (5 * st.variance(energy))))
x = st.mean(energy)
while line.intercept + line.slope * x + band(x) < 0:
    x += .01
check("und_be_low", x / 1000, 1e-5)
if any(line.intercept + line.slope * v - band(v) > 0 for v in range(3000, 200000, 500)):
    wrong.append("calculations: the break-even does have an upper bound")
check("und_own_fund", -(sum(under) + fund) / 1000); check("und26_own_fund", under[5] + fis["hsf_withdrawal"][2026] / FX)
bill_old, bill_new = m["2024-12"] / val["cover_dec24"], m["2025-01"] / val["cover_jan25"]
check("cover_jump", up(bill_new, bill_old))
check("cover_def_share", 100 * (m["2025-01"] / bill_old - val["cover_jan25"]) / (val["cover_dec24"] - val["cover_jan25"]))
check("month_imports", 5293.1 / val["cover_now"])

# the gauges
SUMS = {"Food Processing", "Drink and Tobacco", "Textiles, Garments and Footwear", "Printing, Publishing and Paper Converters", "Wood and Related Products", "Chemicals",
        "Assembly Type and Related Products", "Miscellaneous Manufacturing", "Petrochemicals", "Oil and Natural Gas Refining", "natural gas exploration, production and refining)",
        "natural gas exploration, production and refining) (2)", "Sugar"}
ENERGY = {"Exploration and Production of Oil and Natural Gas", "Oil refining", "Natural gas refining", "Amonia", "Urea", "Methanol", "Electricity", "Water"}
made_ix, weight = {}, {}
for r in rows("production_index.csv"):
    if r["industry"] not in SUMS:
        made_ix[r["industry"], r["quarter"]] = float(r["index_1995_100"]); weight[r["industry"]] = float(r["weight"])
quarters = sorted({k[1] for k in made_ix})
ago = lambda x, n: quarters[quarters.index(x) - n]


def growth(k, x):
    old = made_ix.get((k, ago(x, 4))) if quarters.index(x) >= 4 else None
    return up(made_ix[k, x], old) if old else None


def repeats(k, x):
    """How many quarters, this one included, have shown the same growth rate."""
    n, here = 1, growth(k, x)
    if here is None:
        return 0
    while (before := growth(k, ago(x, 1)) if quarters.index(x) >= 5 else None) is not None and abs(before - here) < .005:
        n, x, here = n + 1, ago(x, 1), before
    return n


def stuck(x, least, lines):
    return 100 * sum(weight[k] for k in lines if repeats(k, x) >= least) / sum(weight[k] for k in lines)


factories = [k for k in weight if k not in ENERGY]
early = [x for x in quarters if "2013Q2" <= x <= "2019Q4"]
check("rep_now", stuck("2026Q1", 2, weight)); check("rep5_now", stuck("2026Q1", 5, weight)); check("rep_1319", st.mean(stuck(x, 2, weight) for x in early))
check("rep_mfg_now", stuck("2026Q1", 2, factories)); check("rep5_mfg", stuck("2026Q1", 5, factories)); check("rep_mfg_1319", st.mean(stuck(x, 2, factories) for x in early))
check("tobacco_run", repeats("Tobacco", "2026Q1"))
drink = {x: round(growth("Alcoholic drinks", x), 2) for x in quarters[4:]}
check("alc_rate_n", sum(v == val["alc_rate"] for v in drink.values())); check("alc_next", drink["2025Q2"])
hours = {(r["industry"], r["quarter"]): float(r["index_1995_100"]) for r in rows("hours_index.csv")}
over = lambda d, k, y: math.fsum(d[k, f"{y}Q{i}"] for i in (1, 2, 3, 4))
check("alc_hours", up(over(hours, "Alcoholic drinks", 2025), over(hours, "Alcoholic drinks", 2023)))
check("furn_hours", up(hours["Metal furniture", "2026Q1"], hours["Metal furniture", "2019Q1"]))
check("excise_2325", up(fis["excise"][2025], fis["excise"][2023]))
G, food = year["gdp_const"], year["gdp_const_fbt"]
check("fb_2325", up(food[2025], food[2023])); check("fb_share_growth", (food[2025] - food[2023]) / (G[2025] - G[2023]) * 100)
check("gdp_2326", up(G[2026], G[2023])); check("gdp_flat_2326", up(G[2026] - food[2026] + food[2023], G[2023])); check("gdp_2026", up(G[2026], G[2025]))
sold = {}
for r in rows("exports_sitc.csv"):
    if r["section"][:2] in ("0:", "1:") and r["ttd"]:
        sold[r["quarter"][:4]] = sold.get(r["quarter"][:4], 0) + float(r["ttd"])
check("fb_exports", up(sold["2025"], sold["2023"]))
real = {(r["industry"], r["quarter"]): float(r["constant_2012_ttm"]) for r in rows("gdp_quarterly.csv") if r["constant_2012_ttm"]}
FOOD, ALL = "Food, beverages and tobacco products", "GDP at producer prices"
check("q126_ex", up(real[ALL, "2026Q1"] - real[FOOD, "2026Q1"], real[ALL, "2025Q1"] - real[FOOD, "2025Q1"]))


def solve(a, b):
    """Gaussian elimination with pivoting."""
    n = len(b); a = [r[:] + [v] for r, v in zip(a, b)]
    for i in range(n):
        p = max(range(i, n), key=lambda r: abs(a[r][i])); a[i], a[p] = a[p], a[i]
        for r in range(i + 1, n):
            f = a[r][i] / a[i][i]
            a[r] = [x - f * y for x, y in zip(a[r], a[i])]
    x = [0.0] * n
    for i in reversed(range(n)):
        x[i] = (a[i][n] - sum(a[i][j] * x[j] for j in range(i + 1, n))) / a[i][i]
    return x


# food and drink GDP from its ten production lines: try every subset, keep the best fit without a negative weight
TEN = ["Meat, poultry and fish", "Dairy Products", "Fruit and vegetable processing", "Grain and feed mills", "Vegetable oils, animal fats/fats", "Bakeries", "Miscellaneous", "Tobacco", "Alcoholic drinks", "Non-alcoholic drinks"]
qs = [x for x in quarters if (FOOD, x) in real]
unit = {k: over(made_ix, k, 2012) / 4 for k in TEN}
M = [[made_ix[k, x] / unit[k] for k in TEN] for x in qs]; y = [real[FOOD, x] for x in qs]
XX = [[math.fsum(r[i] * r[j] for r in M) for j in range(10)] for i in range(10)]; Xy = [math.fsum(r[i] * v for r, v in zip(M, y)) for i in range(10)]
best = (math.inf, None)
for size in range(1, 11):
    for pick in combinations(range(10), size):
        try:
            w = solve([[XX[i][j] for j in pick] for i in pick], [Xy[i] for i in pick])
        except ZeroDivisionError:
            continue
        if min(w) >= 0:
            full = [0.0] * 10
            for i, v in zip(pick, w):
                full[i] = v
            loss = math.fsum((v - math.fsum(a * b for a, b in zip(r, full))) ** 2 for r, v in zip(M, y))
            best = min(best, (loss, full))
w = best[1]
made_up = [math.fsum(a * b for a, b in zip(r, w)) for r in M]
check("fb_fit_max", 100 * max(abs(a / b - 1) for a, b in zip(made_up, y)), 1e-3)
gain = lambda k: w[TEN.index(k)] * (over(made_ix, k, 2025) - over(made_ix, k, 2023)) / unit[k]
check("fb_from_alc", 100 * gain("Alcoholic drinks") / sum(gain(k) for k in TEN), 1e-3)

lines = {}
for r in rows("producer_prices.csv"):
    if not r["line"].isupper():
        lines.setdefault((r["line"], float(r["weight"])), []).append((r["quarter"], float(r["index_oct1978_100"])))
still = lambda since: [k for k, v in lines.items() if max(x for t, x in v if t >= since) - min(x for t, x in v if t >= since) < 1e-6]
check("ppi_never", sum(k[1] for k in still("2000Q1")) / 10); check("ppi_never_n", len(still("2000Q1"))); check("ppi_2013", sum(k[1] for k in still("2013Q1")) / 10)

# people
pop = {(int(r["year"]), r["age"]): float(r["persons"]) for r in rows("population_age.csv")}
start = lambda a: int(re.match(r"\d+", a).group(0))
for y0 in (2011, 2025):
    total = {a: v for (y1, a), v in pop.items() if y1 == y0 and a[0].isdigit()}
    check(f"off65_{y0}", 100 * sum(v for a, v in total.items() if start(a) >= 65) / sum(total.values()))
check("off65_n", sum(v for (y1, a), v in pop.items() if y1 == 2025 and a[0].isdigit() and start(a) >= 65))
lf = {(r["age"], int(r["year"])): r for r in rows("labour_force_age.csv")}
ages = sorted({a for a, _ in lf if a[0].isdigit()})
many, active = lambda a, t: int(lf[a, t]["population_15plus"]), lambda a, t: int(lf[a, t]["labour_force"])
check("lfs65_share", 100 * many("65+", 2025) / 1367764)
T = lambda t, k: int(lf["Total all ages", t][k])
check("jobs_lost_pct", up(T(2025, "with_jobs"), T(2014, "with_jobs"))); check("unemp_2025", 100 * T(2025, "unemployed") / T(2025, "labour_force"))
check("part_fall", 100 * (T(2014, "labour_force") / T(2014, "population_15plus") - T(2025, "labour_force") / T(2025, "population_15plus")))
mix = {t: {a: many(a, t) / sum(many(b, t) for b in ages) for a in ages} for t in (2014, 2025)}
rate = {t: {a: active(a, t) / many(a, t) for a in ages} for t in (2014, 2025)}
at = lambda s, r: sum(mix[s][a] * rate[r][a] for a in ages)
aged = ((at(2014, 2014) - at(2025, 2014)) + (at(2014, 2025) - at(2025, 2025))) / 2      # mean of the two orders of swapping
check("part_ageing_share", 100 * aged / (at(2014, 2014) - at(2025, 2025)))
three = lambda names, ts: sum(many(a, t) for a in names for t in ts) / 3
was, isnow = three(("15-19", "20-24", "25-29"), (2013, 2014, 2015)), three(("25-29", "30-34", "35-39"), (2023, 2024, 2025))
check("cohort_young_n", was - isnow); check("cohort_young", up(isnow, was))
born = {t: year["birth_rate"][t] * year["population"][t] / 1000 for t in range(2020, 2026)}
died = {t: year["death_rate"][t] * year["population"][t] / 1000 for t in range(2020, 2026)}
check("births_fall", -up(born[2025], born[2020])); check("natural_2025", born[2025] - died[2025])
check("implied_mig", year["population"][2025] - year["population"][2020] - sum(born[t] - died[t] for t in range(2021, 2026)))

# forecasts and correlations
true = {int(r["year"]): float(r["real_gdp_growth_pct"]) for r in rows("growth_outturn.csv")}
said = [(int(r["year"]) - int(r["vintage"][:4]), int(r["year"]), float(r["real_gdp_growth_pct"])) for r in rows("weo_vintages.csv") if r["kind"] == "forecast"]
miss = [(h, v - true[t]) for h, t, v in said if h > 0 and t in true and t != 2020]
check("weo_over", 100 * sum(e > 0 for _, e in miss) / len(miss)); check("weo_bias_1x", st.mean(e for h, e in miss if h == 1))
check("weo_sets", len({r["vintage"] for r in rows("weo_vintages.csv")}))
check("weo15_19_act", 100 * (math.prod(1 + true[t] / 100 for t in range(2015, 2020)) - 1))
eight = [t for t in range(2017, 2026) if t != 2020]
R = year["gdp_real_2015usd"]; brent = {int(r["year"]): float(r["usd_per_barrel"]) for r in rows("brent_annual.csv")}
grew = [R[t] / R[t - 1] for t in eight]
check("r_gas", st.correlation([g("production", t) / g("production", t - 1) for t in eight], grew)); check("r_oil", st.correlation([brent[t] / brent[t - 1] for t in eight], grew))
fb = {int(r["fiscal_year"]): float(r["usd_per_barrel"]) for r in rows("brent_fiscal.csv")}


def fiscal_gas(t):
    v = [gas["production"][t - 1][k] for k in (10, 11, 12)] + [gas["production"][t][k] for k in range(1, 10) if k in gas["production"][t]]
    return sum(v) / len(v)


kap = st.linear_regression([math.log(fb[t]) for t in range(2021, 2027)], [math.log(er[t] / fiscal_gas(t)) for t in range(2021, 2027)])
check("kappa", kap.slope)

# ================================================================ 3. the constants in js/models.js
js = (ROOT / "js" / "models.js").read_text(encoding="utf-8")
js = re.sub(r"/\*.*?\*/", "", re.sub(r"//[^\n]*", "", js), flags=re.S)


def block(name):
    body = re.search(rf"var {name} = \{{(.*?)\}};", js, re.S).group(1)
    return {k: float(v) for k, v in re.findall(r"(\w+): (-?[\d.]+)", body)}


market, race, bench0, race0 = (block(n) for n in ("MARKET", "RACE", "BENCH_DEFAULT", "RACE_DEFAULT"))
projects = [(n, float(t), float(p)) for n, t, p in re.findall(r'\["([^"]+)", ([\d.]+), (\d+)\]', js)]
const = lambda what, found, expected, tol: same("constants", what, found, expected, tol)
const("rate", market["rate"], val["rate_now"], 1e-3); const("sales", market["sales"], sell[2025], 1e-4); const("purchases", market["purchases"], buy[2025], 1e-4)
const("cbtt", market["cbtt"], year["fx_cbtt_sales"][2025], 1e-4); const("energy", market["energy"], val["energy_share25"] / 100, 1e-6)
const("r0", race["r0"], level[6], 1e-5); const("mx", race["mx"], st.mean(energy), 1e-4); const("my", race["my"], st.mean(under), 1e-4); const("b", race["b"], line.slope, 1e-4)
left = [u - line.intercept - line.slope * e for u, e in zip(under, energy)]; sd = math.sqrt(sum(e * e for e in left) / 4)
const("sd", race["sd"], sd, 1e-3); const("seB", race["seB"], sd / math.sqrt(5 * st.variance(energy)), 1e-3)
const("g0", race["g0"], now["production"], 1e-4); const("rev", race["rev"], ours * 1000 / FX, 1e-4); const("deck", race["deck"], val["budget_oil"], 1e-6)
const("kappa", race["kappa"], kap.slope, 3e-3); const("spot", race["spot"], val["cur_brent"], 1e-3); const("monthImports", race["monthImports"], 5293.1 / val["cover_now"], 1e-3)
const("powerGas", race["powerGas"], now["power"], 1e-3); const("mcf", race["mcf"], per_mcf, 1e-3); const("home", race["home"], sum(both[at22:]) / sum(abroad[at22:]), 1e-3)
const("borrow", race0["borrow"], st.mean(fis["net_external_financing"][t] / FX for t in range(2021, 2027)), 5e-3); const("decline", race0["decline"], val["hosein_decline"] / 100, 1e-9)
peak = {r["project"]: float(r["peak_mmscfd"]) for r in rows("gas_projects.csv")}
for n, _, p in projects:
    const(n, p, peak[n], 1e-9)
const("number of projects", len(projects), len(peak), 0)

# ================================================================ 4. the two models again
simulated = lambda what, found, key, tol: same("models", what, found, val[key], tol)


def want(r, p):
    return (market["sales"] + p["queue"]) / r ** p["epsD"]


def offer(r, p):
    e, f = market["energy"], p["fixed"]
    return market["purchases"] * (e * (f / r + 1 - f) + (1 - e) * r ** p["epsS"])


def clears(**change):
    p = dict(bench0, **change)
    lo, hi = 1.0, 1.0
    while want(hi, p) > offer(hi, p):
        lo, hi = hi, hi + .001
    while hi - lo > 1e-12:
        mid = (lo + hi) / 2
        lo, hi = (mid, hi) if want(mid, p) > offer(mid, p) else (lo, mid)
    return market["rate"] * lo


simulated("clearing price", clears(), "bench_rate", 1e-6); simulated("textbook price", clears(fixed=0), "bench_text", 1e-6); simulated("price with a queue", clears(queue=1000), "bench_queue_rate", 1e-6)
simulated("price if buyers barely respond", clears(epsD=.25), "bench_weak_rate", 1e-6)
e = val["energy_share25"] / 100
crit = (1 - e) * bench0["epsS"] / e
simulated("share at which supply starts to fall", 100 * crit, "phi_crit", 1e-6)
slope_at_1 = lambda f: (offer(1 + 1e-6, dict(bench0, fixed=f)) - offer(1, dict(bench0, fixed=f)))
if not (slope_at_1(crit + .01) < 0 < slope_at_1(crit - .01)):
    wrong.append("models: supply does not turn at the stated share")


def relief(move, buyers):
    """What a dearer dollar takes off the yearly shortfall."""
    q = dict(bench0, epsD=buyers)
    return (want(1, q) - offer(1, q)) - (want(1 + move, q) - offer(1 + move, q))


def future(draw=None, **change):
    """One path of reserves, quarter by quarter; draw is a random generator, or None for the central path."""
    p = dict(race0, move=0, power=0); p.update(change)
    z = lambda: draw.gauss(0, 1) if draw else 0.0
    decline = max(.01, p["decline"] + .015 * z()) if draw else p["decline"]
    wells = []
    for _, begin, size in projects:
        share = min(1.2, max(0, p["delivered"] + .2 * z())) if draw else p["delivered"]
        wells.append((begin + (draw.expovariate(1 / p["delay"]) if draw and p["delay"] else p["delay"]), size * share))
    beta, drift = race["b"] + race["seB"] * z(), race["my"] + race["sd"] / math.sqrt(6) * z()
    help_ = relief(p["move"], p["buyers"])
    stock, shock, spread, stocks, gases, money = race["r0"], 0.0, 0.0, [], [], []
    for k in range(21):
        t = 2026.875 + k / 4                                  # middle of the quarter
        old = race["g0"] * math.exp(-decline * (t - 2026.25))
        new = 0.0
        for begin, size in wells:
            age = t - begin
            new += size * (0 if age <= 0 else age if age < 1 else 1 if age < 3 else math.exp(-decline * (age - 3)))
        if draw:
            shock = .88 * shock + .13 * z(); spread = .88 ** 2 * spread + .13 ** 2          # spread: the variance of the shock
        oil = (p["brent"] + (race["spot"] - p["brent"]) * math.exp(-(t - 2026.75))) * math.exp(shock - spread / 2)
        income = race["rev"] * (old + new) / race["g0"] * (oil / race["deck"]) ** race["kappa"]
        if p.get("level"):
            income /= math.exp(race["kappa"] * (race["kappa"] - 1) * spread / 2)
        money.append(income)
        saving = p["power"] * min(1, max(0, (t - 2027) / 3)) * race["powerGas"] * .365 * race["mcf"] * race["home"]
        stock += (drift + beta * (income - race["mx"]) + p["borrow"] + saving + (help_ if t > 2027.5 else 0)) / 4 + race["sd"] / 2 * z()
        stock = max(0, stock)
        stocks.append(stock); gases.append(old + new)
    return stocks, gases, money


simulated("central path, end-2031", future()[0][20] / 1000, "sim_hold_central", 1e-6)
for k, change in (("hold", {}), ("all", dict(delay=0, delivered=1))):
    simulated(f"energy revenue over five years, {k}", sum(future(**change)[2][:20]) / 4 * FX / 1000, f"sim_{k}_rev", 1e-6)
for k, buyers in (("move", .8), ("weak", .25), ("strong", 1)):
    simulated(f"gain from a dearer dollar, {k}", relief(.25, buyers), f"gain_{k}", 1e-6)
theirs = [(float(imf[t]["imf_energy_revenue_pct_gdp"]) * float(imf[t]["imf_nominal_gdp_ttbn"]) * 10 - wider * 1000) / FX for t in range(2027, 2032)]
simulated("the IMF's energy revenue over five years", sum(theirs) * FX / 1000, "imf_rev_sum", 1e-6)
yearly = [race["my"] + race["b"] * (v - race["mx"]) + race0["borrow"] for v in theirs]
simulated("reserves with the IMF's energy revenue", (race["r0"] + sum(yearly) + yearly[-1] / 4) / 1000, "imf_fed_res", 1e-6)
RUNS = 6000
for name, change in (("hold", {}), ("all", dict(delay=0, delivered=1)), ("move", dict(move=.25)), ("weak", dict(move=.25, buyers=.25)), ("strong", dict(move=.25, buyers=1)), ("power", dict(power=.3)),
                     ("bare", dict(borrow=0)), ("brent60", dict(brent=60)), ("brent91", dict(brent=race["spot"])), ("level", dict(level=True))):
    dice = random.Random(7)
    floor = race0["months"] * race["monthImports"]
    risk = 100 * sum(min(future(dice, **change)[0]) < floor for _ in range(RUNS)) / RUNS
    done["models"] += 1
    print(f"  simulated risk, {name:9s}{risk:5.1f}% here, {val[f'sim_{name}_risk']:5.1f}% on the page")
    if abs(risk - val[f"sim_{name}_risk"]) > 3:                # about four standard errors of the difference
        wrong.append(f"models: simulated risk '{name}' is {risk:.1f}% here and {val[f'sim_{name}_risk']:.1f}% there")

# ================================================================ 5. the tables add up
adds = lambda what, a, b, slack: same("tables", what, a / slack, b / slack, 1)          # equal to within the slack
for t in range(2021, 2027):
    f = {k: v[t] for k, v in fis.items()}
    adds(f"balance {t}", f["revenue"] - f["expenditure"], f["overall_balance"], .3); adds(f"spending {t}", f["current_expenditure"] + f["capital_expenditure"], f["expenditure"], .3)
    adds(f"financing {t}", f["net_external_financing"] + f["net_domestic_financing"], -f["overall_balance"], .3)
    adds(f"external financing {t}", f["external_borrowing"] + f["external_repayment"] + f["hsf_withdrawal"], f["net_external_financing"], .3)      # repayments are negative
for r in rows("fx_market_periods.csv"):
    adds(f"net dollar sales, {r['period']}", float(r["sales_to_public_usm"]) - float(r["purchases_from_public_usm"]), float(r["net_sales_usm"]), .3)
adds("reserves in fiscal 2025, item by item", val["taxd_25"] + val["hsf_usd25"] + val["loans_usd25"] - val["cb_out25"] - val["debt_usd25"], level[5] - level[4], 3)
adds("dollars banks took in and gave out, fiscal 2025", bank[-1] + deal[-1], val["public_usd25"], 60)
adds("dollars bought from the public in fiscal 2025, two sources", span["Oct 2024-Jul 2025"] + month["2025-08"] + month["2025-09"], bank[-1], 3)
for t in range(2017, 2026):                                                             # fiscal years against the calendar years that overlap them
    adds(f"dollars bought from the public, fiscal and calendar {t}", bank[ys.index(t)], .25 * buy[t - 1] + .75 * buy[t], .06 * buy[t])
for t in range(2021, 2025):
    if tax[ys.index(t)] > er[t] / FX:
        wrong.append(f"tables: more energy tax paid in dollars than collected in fiscal {t}")
for t, months in gas["total_use"].items():
    for k, whole in months.items():
        adds(f"gas use {t}-{k}", sum(v[t][k] for s, v in gas.items() if s not in ("production", "eog_production", "total_use") and k in v.get(t, {})), whole, 15)
for t in range(2012, 2026):
    for k in ("population_15plus", "labour_force", "with_jobs", "unemployed"):
        adds(f"{k} by age {t}", sum(int(lf[a, t][k]) for a in ages), T(t, k), 1100)              # published to the nearest hundred
for t in range(2022, 2026):
    adds(f"food and drink {t}, quarters and year", over(real, FOOD, t), food[t], 2)

# ================================================================ 6. the references
known = {r["id"]: r for r in rows("sources.csv")}
named = {s for r in derived.values() for s in r["src"]} | {s for r in facts.values() for s in r["source"].split()}
for f in DATA.glob("*.csv"):
    if f.name not in ("sources.csv", "facts.csv"):
        named |= {s for r in rows(f.name) for s in (r.get("source") or "").split()}
for s in sorted(named):
    done["references"] = done.get("references", 0) + 1
    if s not in known:
        wrong.append(f"references: no source '{s}'")
for s in known.values():
    done["references"] += 1
    if not re.match(r"https?://\S+$", s["url"]):
        wrong.append(f"references: bad address for '{s['id']}'")
for link in set(re.findall(r'(?:href|src)="((?:data|js|css|analysis)/[^"]+)"', page)):
    done["references"] += 1
    if not (ROOT / link).exists():
        wrong.append(f"references: no file {link}")

for k, n in done.items():
    print(f"{k:13s}{n:5d} compared, {sum(x.startswith(k) for x in wrong)} wrong")
print("\n".join(wrong) if wrong else "Everything agrees.")
sys.exit(bool(wrong))
