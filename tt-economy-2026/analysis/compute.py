"""Compute every derived number in the publication from the CSV files in ../data.

Usage:  python3 compute.py            (standard library only; runs in about a second)

Writes  data/derived.json   every figure, with its formula and sources
        js/data.js          the arrays the charts draw
"""
import csv, json, math, os
from collections import OrderedDict, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, "..", "data")
FX = 6.75  # TT$ per US$, the rate the IMF report uses for conversions


def read(name):
    with open(os.path.join(DATA, name)) as f:
        return list(csv.DictReader(f))


A = defaultdict(dict)
for r in read("annual.csv"):
    A[r["series"]][int(r["year"])] = float(r["value"])
F = defaultdict(dict)
for r in read("fiscal.csv"):
    F[r["series"]][int(r["fiscal_year"])] = float(r["ttm"])
P = {(r["series"], r["period"]): float(r["ttm"]) for r in read("fiscal_partyear.csv")}
M = {r["period"]: {k: float(v) for k, v in r.items() if k.endswith("usm")} for r in read("fx_market_periods.csv")}
MM = {r["month"]: {k: float(v) for k, v in r.items() if k.endswith("usm")} for r in read("fx_market_monthly.csv")}
G = defaultdict(dict)
for r in read("gas_monthly.csv"):
    G[r["series"]][r["month"]] = float(r["mmscfd"])

OUT = OrderedDict()


def d(key, value, unit, how, src):
    """Register one derived figure."""
    assert key not in OUT, key
    assert value is not None and math.isfinite(value), key
    OUT[key] = {"value": value, "unit": unit, "how": how, "src": src.split()}
    return value


def pct(new, old):
    return 100 * (new / old - 1)


def mean(v):
    v = list(v)
    return sum(v) / len(v)


def ols(x, y):
    n = len(x); mx, my = mean(x), mean(y)
    sxx = sum((a - mx) ** 2 for a in x)
    b = sum((a - mx) * (c - my) for a, c in zip(x, y)) / sxx
    a = my - b * mx
    e = [c - a - b * t for t, c in zip(x, y)]
    s2 = sum(u * u for u in e) / (n - 2)
    r2 = 1 - sum(u * u for u in e) / sum((c - my) ** 2 for c in y)
    return {"a": a, "b": b, "se": math.sqrt(s2 / sxx), "r2": r2, "s": math.sqrt(s2), "n": n, "mx": mx, "my": my}


# ================================================================ 1. gas and the 2026 price shock
def gas(series, year, months=range(1, 13)):
    return mean(G[series][f"{year}-{m:02d}"] for m in months)


H1 = range(1, 7); Q2 = range(4, 7)
g14 = d("gas_2014", gas("production", 2014), "mmcf/d", "Mean of the twelve monthly figures for 2014, Table 3A", "meei")
d("gas_peak_month", max(v for k, v in G["production"].items() if k.startswith("2014")), "mmcf/d", "Highest month of 2014 (February), Table 3A", "meei")
g25 = d("gas_2025", gas("production", 2025), "mmcf/d", "Mean of the twelve monthly figures for 2025, Table 3A", "meei")
g26 = d("gas_h126", gas("production", 2026, H1), "mmcf/d", "Mean of January to June 2026, Table 3A", "meei")
d("gas_h125", gas("production", 2025, H1), "mmcf/d", "Mean of January to June 2025, Table 3A", "meei")
d("gas_2122", pct(gas("production", 2022), gas("production", 2021)), "%", "Average daily gas output, 2022 against 2021", "meei")
d("gas_fall_2014", -pct(g26, g14), "%", "1 - (January-June 2026 mean / 2014 mean)", "meei")
d("gas_h1_change", pct(g26, gas("production", 2025, H1)), "%", "January-June 2026 mean against January-June 2025 mean", "meei")
d("gas_q2_change", pct(gas("production", 2026, Q2), gas("production", 2025, Q2)), "%", "April-June 2026 mean against April-June 2025 mean", "meei")
d("gas_2021", gas("production", 2021), "mmcf/d", "Mean of the twelve monthly figures for 2021", "meei")
d("gas_2018", gas("production", 2018), "mmcf/d", "Mean of the twelve monthly figures for 2018", "meei")
d("gas_2019", gas("production", 2019), "mmcf/d", "Mean of the twelve monthly figures for 2019", "meei")
d("gas_june26", G["production"]["2026-06"], "mmcf/d", "June 2026, Table 3A", "meei")
d("gas_june_yoy", pct(G["production"]["2026-06"], G["production"]["2025-06"]), "%", "June 2026 against June 2025, Table 3A", "meei")
for u in ("lng", "ammonia", "methanol", "power"):
    d(f"use_{u}_h126", gas(u, 2026, H1), "mmcf/d", f"Gas used for {u}, mean of January to June 2026, Table 3B", "meei")
    d(f"use_{u}_2014", gas(u, 2014), "mmcf/d", f"Gas used for {u}, 2014 mean, Table 3B", "meei")
use26 = gas("total_use", 2026, H1)
d("use_total_h126", use26, "mmcf/d", "Total gas used, mean of January to June 2026, Table 3B", "meei")
d("power_share", 100 * gas("power", 2026, H1) / use26, "%", "Power generation as a share of all gas used, January-June 2026", "meei")
d("loss_share_lng", 100 * (gas("lng", 2014) - gas("lng", 2026, H1)) / (gas("total_use", 2014) - use26), "%", "Fall in gas used for LNG as a share of the fall in all gas used, 2014 to January-June 2026", "meei")

PL = defaultdict(lambda: defaultdict(float)); PLANT = defaultdict(lambda: defaultdict(float))
for r in read("plants_monthly.csv"):
    PL[r["product"]][r["month"]] += float(r["output"]); PLANT[r["plant"]][r["month"]] += float(r["output"])


def out(product, year, months):
    return sum(PL[product][f"{year}-{m:02d}"] for m in months)


for p in ("lng", "ammonia", "methanol"):
    d(f"vol_{p}_q2", pct(out(p, 2026, Q2), out(p, 2025, Q2)), "%", f"{p} output, April-June 2026 against April-June 2025, Tables 5B, 5D and 5E", "meei")
    d(f"vol_{p}_h1", pct(out(p, 2026, H1), out(p, 2025, H1)), "%", f"{p} output, January-June 2026 against January-June 2025, Tables 5B, 5D and 5E", "meei")
CP = {(r["commodity"], r["period"]): float(r["value"]) for r in read("commodity_prices.csv")}
PRICE = {"brent": "Brent crude", "jkm": "LNG, Japan-Korea marker", "nbp": "Gas, UK NBP", "ammonia": "Ammonia", "methanol": "Methanol", "urea": "Urea", "hh": "Gas, Henry Hub", "ecpi": "Energy commodity price index"}
for k, n in PRICE.items():
    d(f"px_{k}_q2", pct(CP[n, "2026Q2"], CP[n, "2025Q2"]), "%", f"{n}: average of April-June 2026 against April-June 2025", "cbtt_dp26")
d("brent_q2", CP["Brent crude", "2026Q2"], "US$/bbl", "Average of April to June 2026", "cbtt_dp26")
d("erev_9m", pct(P["energy_revenue", "Oct 2025-Jun 2026"], P["energy_revenue", "Oct 2024-Jun 2025"]), "%", "Government energy revenue, October 2025-June 2026 (TT$9,534.4m) against a year earlier (TT$12,121.7m)", "cbtt_dp26")
d("erev_q2", pct(P["energy_revenue", "2026-04/06"], P["energy_revenue", "2025-04/06"]), "%", "Government energy revenue, April-June 2026 (taxes of TT$1,766.3m plus other receipts of TT$1,074.5m = TT$2,840.8m) against April-June 2025 (TT$3,741.6m). The subtotal printed for the quarter, TT$3,502.5m, does not match its own parts, the nine-month total or the non-energy deficit, which all give TT$2,840.8m", "cbtt_dp26 cbtt_dp25")
d("etax_q2", pct(P["energy_tax", "2026-04/06"], P["energy_tax", "2025-04/06"]), "%", "Taxes on energy companies alone, April-June 2026 (TT$1,766.3m) against April-June 2025 (TT$2,839.5m)", "cbtt_dp26 cbtt_dp25")
d("erev_q2_26", P["energy_revenue", "2026-04/06"], "TT$ m", "Energy taxes plus other energy receipts, April-June 2026, page 11 of the data pack; also nine months less the first two quarters, and the overall deficit less the non-energy deficit", "cbtt_dp26")
d("erev_q2_print", P["energy_revenue_subtotal_as_printed", "2026-04/06"], "TT$ m", "Energy revenue subtotal for April-June 2026 as printed on page 11 of the data pack", "cbtt_dp26")
# the Ministry counts a little more as energy revenue than the Central Bank: take the average difference off its full-year estimate
wider = mean(F["energy_revenue"][y] - P["energy_revenue", f"fiscal {y}"] for y in (2024, 2025))
d("erev_def_gap", wider, "TT$ m", "Energy revenue on the Ministry of Finance's measure less the Central Bank's, average of fiscal 2024 and 2025", "roe26 cbtt_dp26")
q4 = F["energy_revenue"][2026] - wider - P["energy_revenue", "Oct 2025-Jun 2026"]
d("erev_last_q", q4 / 1000, "TT$ bn", "Full-year estimate (TT$17,103.5m), less TT$579.0m for the Ministry's wider definition, less October-June (TT$9,534.4m): what July-September 2026 must have brought in", "roe26 cbtt_dp26")
d("erev_last_q_share", 100 * q4 / (F["energy_revenue"][2026] - wider), "%", "July-September 2026 as a share of fiscal 2026 energy revenue, both on the Central Bank's definition", "roe26 cbtt_dp26")
p25 = M["Oct 2024-Jul 2025"]["purchases_from_public_usm"] + MM["2025-08"]["purchases_from_public_usm"]
p26 = M["Oct 2025-Jul 2026"]["purchases_from_public_usm"] + MM["2026-08"]["purchases_from_public_usm"]
d("fxbuy_11m", pct(p26, p25), "%", "US dollars bought from the public by banks, October 2025-August 2026 against October 2024-August 2025", "roe26 cbtt_dp26 cbtt_dp25")
d("fxbuy_11m_usd", p26, "US$ m", "Purchases from the public, October 2025-August 2026", "roe26 cbtt_dp26")
bought = lambda p: M[p]["purchases_from_public_usm"]
bm = lambda *ks: sum(MM[k]["purchases_from_public_usm"] for k in ks)
od25 = bought("Oct 2025-Jul 2026") - bought("Jan-Apr 2026") - bm("2026-05", "2026-06", "2026-07")
mj25 = A["fx_purchases_public"][2025] - bought("Jan-Apr 2025") - bm("2025-07", "2025-08", "2025-09") - od25
od24 = bought("Oct 2024-Jul 2025") - bought("Jan-Apr 2025") - mj25 - bm("2025-07")
d("fxbuy_od", pct(od25, od24), "%", "US dollars bought from the public by banks, October-December 2025 against a year earlier. Both quarters are what is left of a longer published total once the published parts are taken off", "roe26 cbtt_mpr26 cbtt_dp25 cbtt_dp26")
d("fxbuy_ja", pct(bought("Jan-Apr 2026"), bought("Jan-Apr 2025")), "%", "US dollars bought from the public by banks, January-April 2026 (US$1,345.8m) against January-April 2025 (US$1,502.0m)", "cbtt_mpr26")
d("fxbuy_ma", pct(bm("2026-05", "2026-06", "2026-07", "2026-08"), mj25 + bm("2025-07", "2025-08")), "%", "US dollars bought from the public by banks, May-August 2026 against May-August 2025. May and June 2025 are the calendar-year total less every other month", "cbtt_mpr26 cbtt_dp25 cbtt_dp26 roe26")
d("capex_9m", pct(P["capital_expenditure", "Oct 2025-Jun 2026"], P["capital_expenditure", "Oct 2024-Jun 2025"]), "%", "Government capital spending, October 2025-June 2026 (TT$966.2m) against a year earlier (TT$2,735.8m)", "cbtt_dp26")

# ================================================================ 2. how the dollars come home
Y = range(2015, 2026)
buy, sell, cb = A["fx_purchases_public"], A["fx_sales_public"], A["fx_cbtt_sales"]
X, IM = A["exports_gs"], A["imports_gs"]
# Fiscal years run from October to September: a quarter of the calendar year before and three quarters of this one.
XF = {y: .25 * X[y - 1] + .75 * X[y] for y in Y}
DF = {int(r["fiscal_year"]): r for r in read("dollar_flows.csv")}
column = lambda k: {y: float(r[k]) for y, r in DF.items() if r[k]}
TAXD, BANK, ESH, DEAL = column("energy_tax_usm"), column("bought_from_public_usm"), column("energy_share_pct"), column("sold_to_dealers_usm")
BOTH = {y: TAXD[y] + BANK[y] for y in Y}
FXY = "exports of goods and services, where a fiscal year takes a quarter of the calendar year before and three quarters of its own"
for k, s, n in (("fx", BANK, "US$ sold to banks by the public"), ("tax", TAXD, "energy tax paid to the Central Bank in US$"), ("both", BOTH, "energy tax paid in US$ plus US$ sold to banks by the public")):
    e = ols([math.log(XF[y]) for y in Y], [math.log(s[y]) for y in Y])
    d(f"{k}_elast", e["b"], "", f"Slope of ln({n}) on ln({FXY}), fiscal 2015 to 2025, n = 11", "cbar cbar25 wb")
    d(f"{k}_elast_se", e["se"], "", "Standard error of that slope", "cbar cbar25 wb")
    d(f"{k}_elast_r2", e["r2"], "", "R-squared of that regression", "cbar cbar25 wb")
e = ols([math.log(X[y]) for y in Y], [math.log(buy[y]) for y in Y])
d("fx_elast_cal", e["b"], "", "Slope of ln(US$ sold to banks by the public) on ln(exports of goods and services), calendar years 2015 to 2025, n = 11", "cbtt_mpr26 cbtt_mpr21 wb")
LATE = range(2022, 2026)
d("home_share", 100 * sum(BOTH[y] for y in LATE) / sum(XF[y] for y in LATE), "%", "Energy tax paid in US$ plus US$ sold to banks by the public / exports of goods and services, fiscal 2022 to 2025 combined", "cbar cbar25 wb")
d("home_lo", min(100 * BOTH[y] / XF[y] for y in Y), "%", "Lowest yearly value of that share, fiscal 2015 to 2025 (fiscal 2017)", "cbar cbar25 wb")
d("home_hi", max(100 * BOTH[y] / XF[y] for y in Y), "%", "Highest yearly value of that share, fiscal 2015 to 2025 (fiscal 2020)", "cbar cbar25 wb")
d("taxd_21", TAXD[2021] / 1000, "US$ bn", "Energy receipts paid into the reserves, fiscal 2021", "cbar")
d("taxd_22", TAXD[2022] / 1000, "US$ bn", "Energy receipts paid into the reserves, fiscal 2022", "cbar")
d("taxd_23", TAXD[2023], "US$ m", "Energy receipts paid into the reserves, fiscal 2023, Annual Report 2024, PDF page 37", "cbar")
d("taxd_25", TAXD[2025], "US$ m", "Energy receipts paid into the reserves, fiscal 2025, PDF page 41", "cbar25")
d("fx_x_2122", (XF[2022] - XF[2021]) / 1000, "US$ bn", f"Rise in {FXY}, fiscal 2021 to 2022", "wb")
d("fx_b_2122", (BANK[2022] - BANK[2021]) / 1000, "US$ bn", "Rise in US$ sold to banks by the public, fiscal 2021 to 2022", "cbar")
d("fx_pass_2122", 100 * (BANK[2022] - BANK[2021]) / (XF[2022] - XF[2021]), "cents per dollar", "Rise in US$ sold to banks / rise in exports, fiscal 2021 to 2022", "cbar wb")
SINCE20 = range(2020, 2026)
d("deal_lo", min(DEAL[y] for y in SINCE20) / 1000, "US$ bn", "Lowest yearly sale of US$ by the Central Bank to authorised dealers, fiscal 2020 to 2025 (fiscal 2022); also the lowest since fiscal 2015", "cbar cbar25")
d("deal_hi", max(DEAL[y] for y in SINCE20) / 1000, "US$ bn", "Highest yearly sale of US$ by the Central Bank to authorised dealers, fiscal 2020 to 2025 (fiscal 2025)", "cbar cbar25")
TEN = range(2016, 2026)
d("deal_ten", sum(DEAL[y] for y in TEN) / 1000, "US$ bn", "US$ sold by the Central Bank to authorised dealers, fiscal 2016 to 2025", "cbar cbar25")
d("taxd_ten", sum(TAXD[y] for y in TEN) / 1000, "US$ bn", "Energy receipts paid into the reserves, fiscal 2016 to 2025", "cbar cbar25")
# the circuit in fiscal 2025
pub = {r["key"]: float(r["value"]) for r in read("facts.csv")}
en_bank = d("en_bank_25", ESH[2025] / 100 * BANK[2025], "US$ m", "61.4% of the US$4,208.7m that dealers bought from the public in fiscal 2025", "cbar25")
d("oth_bank_25", BANK[2025] - en_bank, "US$ m", "The rest of the US$4,208.7m that dealers bought from the public in fiscal 2025", "cbar25")
d("deal_25", DEAL[2025], "US$ m", "US$ bought by dealers from the Central Bank, fiscal 2025: US$1,250.0m in regular sales and US$120.1m under the liquidity facility, PDF page 40", "cbar25")
d("windows_25", pub["cb_out25"] - DEAL[2025], "US$ m", "All Central Bank dollar sales in fiscal 2025 (US$2,482.4m) less those to dealers (US$1,370.1m): what went through the special facilities", "cbar25")
tt_tax = d("tt_tax_25", F["energy_revenue"][2025] / FX - TAXD[2025], "US$ m", "Energy revenue of fiscal 2025 (TT$16,445.1m at TT$6.75) less the part paid in US$ (US$1,487.4m): what was paid in TT dollars", "roe26 cbar25")
d("local_tax_share", 100 * tt_tax / en_bank, "%", "Energy revenue paid in TT dollars / US$ sold to banks by energy companies, fiscal 2025", "roe26 cbar25")
d("fixed_ceiling", 1 - tt_tax / en_bank, "share", "1 less energy revenue paid in TT dollars / US$ sold to banks by energy companies, fiscal 2025: the part of their local bill that is not tax", "roe26 cbar25")
d("tax_shift", 100 * tt_tax / BANK[2025], "%", "That amount / all US$ bought from the public by dealers in fiscal 2025 (US$4,208.7m)", "roe26 cbar25")
d("erev_x_2122", F["energy_revenue"][2022] / F["energy_revenue"][2021], "times", "Energy revenue, fiscal 2022 (TT$30,370.3m) / fiscal 2021 (TT$9,474.3m)", "roe26")
USDREV = {y: F["energy_revenue"][y] / FX for y in range(2021, 2026)}
d("usd_tax_share", 100 * sum(TAXD[y] for y in USDREV) / sum(USDREV.values()), "%", "Energy receipts paid into the reserves in US$ / energy revenue at TT$6.75, fiscal 2021 to 2025", "roe26 cbar cbar25")
e = ols([USDREV[y] for y in USDREV], [TAXD[y] for y in USDREV])
d("doors_slope", e["b"], "US$ per US$", "Slope of energy receipts paid into the reserves on energy revenue, fiscal 2021 to 2025, n = 5", "roe26 cbar cbar25")
d("doors_slope_se", e["se"], "US$ per US$", "Standard error of that slope", "roe26 cbar cbar25")
d("cbtt_2025", cb[2025] / 1000, "US$ bn", "US$ sold by the Central Bank to dealers in 2025", "cbtt_mpr26")
d("cbtt_share_2025", 100 * cb[2025] / sell[2025], "%", "Central Bank sales as a share of dealers' sales to the public, 2025", "cbtt_mpr26")
ENSHARE = ESH[2025] / 100
dep = read("fx_deposits_by_size.csv"); tot = sum(float(r["usd"]) for r in dep); big = [r for r in dep if r["size"].startswith("Over")][0]
d("dep_total", tot / 1e9, "US$ bn", "All foreign-currency deposits at commercial banks, second quarter of 2023, Table 31", "cbtt_eb24")
d("dep_big_n", float(big["accounts"]), "accounts", "Accounts above US$500,000, second quarter of 2023, Table 31", "cbtt_eb24")
d("dep_big_share", 100 * float(big["usd"]) / tot, "%", "Share of foreign-currency deposits held in accounts above US$500,000", "cbtt_eb24")
d("dep_big_n_share", 100 * float(big["accounts"]) / sum(float(r["accounts"]) for r in dep), "%", "Accounts above US$500,000 as a share of all foreign-currency accounts", "cbtt_eb24")

# ================================================================ 3. reserves: whose dollars are they
CA, NEO, RES = A["current_account"], A["net_errors_omissions"], A["reserves_total"]
S15 = range(2011, 2026)
ca = d("ca_sum", sum(CA[y] for y in S15) / 1000, "US$ bn", "Sum of current-account balances, 2011 to 2025", "wb")
neo = d("neo_sum", -sum(NEO[y] for y in S15) / 1000, "US$ bn", "Sum of net errors and omissions, 2011 to 2025, sign reversed", "wb")
d("neo_share", 100 * neo / ca, "%", "Cumulative errors and omissions / cumulative current-account surplus, 2011 to 2025", "wb")
d("res_loss_2010", (RES[2010] - RES[2025]) / 1000, "US$ bn", "Reserves at end-2010 less reserves at end-2025", "wb")
d("neo_2022_25", -sum(NEO[y] for y in range(2022, 2026)) / 1000, "US$ bn", "Sum of net errors and omissions, 2022 to 2025, sign reversed (the years with revised travel imports)", "wb")
d("neo_share_2022_25", -100 * sum(NEO[y] for y in range(2022, 2026)) / sum(CA[y] for y in range(2022, 2026)), "%", "Errors and omissions / current-account surplus, 2022 to 2025", "wb")
OLD = read("bop_before_2011.csv")
old_ca, old_oth, old_err = (sum(float(r[k]) for r in OLD) / 1000 for k in ("current_account_usm", "other_private_capital_usm", "of_which_errors_usm"))
d("pre11_ca", old_ca, "US$ bn", "Sum of current-account balances, 2005 to 2010, Table 1C", "bop11")
d("pre11_other", -old_oth, "US$ bn", "Net outflow entered as other private sector capital, 2005 to 2010, Table 1C. Its note reads “Includes Other Investment, Portfolio Investment and Net Errors and Omissions”", "bop11")
d("pre11_err", -old_err, "US$ bn", "The part of that line labelled net errors and omissions, 2005 to 2010, Table 1C: outflows in 2005 to 2008, small inflows in 2009 and 2010", "bop11")
d("pre11_share", -100 * old_oth / old_ca, "%", "That line / the current-account surplus, 2005 to 2010", "bop11")
d("neo_exports", 100 * neo * 1000 / sum(X[y] for y in S15), "%", "Cumulative errors and omissions / cumulative exports of goods and services, 2011 to 2025", "wb")

Rq = {r["quarter"]: float(r["net_international_reserves_usm"]) for r in read("reserves_quarterly.csv")}
Rm = {r["month"]: float(r["net_international_reserves_usm"]) for r in read("reserves_monthly.csv")}
END = {2020: Rq["2020Q3"], 2021: Rq["2021Q3"], 2022: Rq["2022Q3"], 2023: Rq["2023Q3"], 2024: Rm["2024-09"], 2025: Rm["2025-09"], 2026: Rm["2026-08"]}
SDR = {2021: 644.0}
flow = []
for y in range(2021, 2027):
    ext = F["net_external_financing"][y] / FX
    flow.append({"fy": y, "change": END[y] - END[y - 1], "external": ext, "sdr": SDR.get(y, 0.0),
                 "underlying": END[y] - END[y - 1] - ext - SDR.get(y, 0.0), "energy_rev": F["energy_revenue"][y] / FX})
und = sum(f["underlying"] for f in flow)
how_u = "Change in net international reserves (September to September; August for 2026) less government net external financing at TT$6.75, less the 2021 SDR allocation of US$644m"
d("und_sum", -und / 1000, "US$ bn", "Sum over fiscal 2021 to 2026 of: " + how_u, "cbtt_eb24 cbtt_dp25 cbtt_dp26 roe26")
d("und_counter", (END[2020] + und) / 1000, "US$ bn", "Reserves at September 2020 (US$7,301.8m) plus the underlying flow: where reserves would stand without borrowing, fund withdrawals and the SDR allocation", "cbtt_eb24 cbtt_dp26 roe26")
d("und_actual_fall", (END[2020] - END[2026]) / 1000, "US$ bn", "Actual fall in reserves, September 2020 to August 2026", "cbtt_eb24 cbtt_dp26")
d("ext_sum", sum(f["external"] for f in flow) / 1000, "US$ bn", "Government net external financing, including fund withdrawals, fiscal 2021 to 2026, at TT$6.75", "roe26")
fund = sum(F["hsf_withdrawal"][y] for y in range(2021, 2027)) / FX
ext6 = sum(f["external"] for f in flow)
d("topup_fund", fund / 1000, "US$ bn", "Withdrawals from the Heritage and Stabilisation Fund, fiscal 2021 to 2026, at TT$6.75", "roe26")
d("topup_loans", (ext6 - fund) / 1000, "US$ bn", "Government net external financing less fund withdrawals, fiscal 2021 to 2026, at TT$6.75", "roe26")
d("topup_imf", SDR[2021] / 1000, "US$ bn", "IMF allocation of special drawing rights to the country, August 2021", "cbtt_eb24")
d("topup_sum", (ext6 + SDR[2021]) / 1000, "US$ bn", "Fund withdrawals, net foreign loans to the state and the IMF allocation, fiscal 2021 to 2026", "roe26 cbtt_eb24")
d("fund_avg", fund / 6, "US$ m a year", "Withdrawals from the Heritage and Stabilisation Fund, average of fiscal 2021 to 2026", "roe26")
d("loans_avg", (ext6 - fund) / 6, "US$ m a year", "Government net external financing less fund withdrawals, average of fiscal 2021 to 2026", "roe26")
d("res_fall_6y", -sum(f["change"] for f in flow) / 1000, "US$ bn", "Net international reserves, end-September 2020 less end-August 2026", "cbtt_eb24 cbtt_dp26")
d("res_change_22", flow[1]["change"], "US$ m", "Net international reserves, end-September 2022 less end-September 2021", "cbtt_eb24")
d("circuit_gap", TAXD[2025] + pub["hsf_usd25"] + pub["loans_usd25"] - pub["cb_out25"] - pub["debt_usd25"] - flow[4]["change"], "US$ m", "Energy receipts, fund transfers and loans less dollar sales and foreign debt payments in fiscal 2025, less the change in net reserves over the year (US$968.4m down): what the listed items leave unexplained", "cbar25 cbtt_dp25")
d("res_change_26", flow[-1]["change"], "US$ m", "Net international reserves, September 2025 to August 2026", "cbtt_dp26")
d("ext_26", flow[-1]["external"], "US$ m", "Government net external financing in fiscal 2026 (TT$6,497.6m at TT$6.75), including US$380m from the Heritage and Stabilisation Fund", "roe26")
d("und_26", flow[-1]["underlying"], "US$ m", how_u + ", fiscal 2026", "cbtt_dp26 roe26")
d("und_25", flow[-2]["underlying"], "US$ m", how_u + ", fiscal 2025", "cbtt_dp26 roe26")
b = ols([f["energy_rev"] for f in flow], [f["underlying"] for f in flow])
d("und_mx", b["mx"], "US$ m", "Mean energy revenue, fiscal 2021 to 2026, at TT$6.75", "roe26")
d("und_my", b["my"], "US$ m", "Mean underlying reserve flow, fiscal 2021 to 2026", "cbtt_eb24 cbtt_dp26 roe26")
d("und_slope", b["b"], "US$ per US$", "Slope of the underlying reserve flow on energy revenue, fiscal 2021 to 2026, n = 6", "cbtt_eb24 cbtt_dp26 roe26")
d("und_slope_se", b["se"], "US$ per US$", "Standard error of that slope", "cbtt_eb24 cbtt_dp26 roe26")
d("und_int", b["a"], "US$ m", "Intercept of that regression", "cbtt_eb24 cbtt_dp26 roe26")
d("und_r2", b["r2"], "", "R-squared of that regression", "cbtt_eb24 cbtt_dp26 roe26")
d("und_sd", b["s"], "US$ m", "Residual standard deviation of that regression", "cbtt_eb24 cbtt_dp26 roe26")
d("und_breakeven", -b["a"] / b["b"] / 1000, "US$ bn", "Energy revenue at which the fitted underlying flow is zero: 2,224 / 0.434", "cbtt_eb24 cbtt_dp26 roe26")
d("erev_fy26_usd", F["energy_revenue"][2026] / FX / 1000, "US$ bn", "Fiscal 2026 energy revenue, TT$17,103.5m at TT$6.75", "roe26")
d("erev_fy22_usd", F["energy_revenue"][2022] / FX / 1000, "US$ bn", "Fiscal 2022 energy revenue, TT$30,370.3m at TT$6.75", "roe26")
# 95% bounds on the break-even: where the band around the fitted line still includes zero (Student t, 4 degrees of freedom: 2.776)
T4 = 2.7764451
qa, qb, qc = b["b"] ** 2 - (T4 * b["se"]) ** 2, 2 * b["my"] * b["b"], b["my"] ** 2 - (T4 * b["s"]) ** 2 / b["n"]
assert qa < 0                                   # the slope could be zero at 95%, so there is no upper bound
roots = sorted((-qb + k * math.sqrt(qb * qb - 4 * qa * qc)) / (2 * qa) for k in (1, -1))
d("und_be_low", (b["mx"] + roots[1]) / 1000, "US$ bn", "Lowest energy revenue at which the 95% band around that line includes zero (Fieller's method). There is no upper bound, because the slope is less than 2.78 standard errors from zero", "cbtt_eb24 cbtt_dp26 roe26")
lo = ols([f["energy_rev"] for f in flow[:5]], [f["underlying"] for f in flow[:5]])
d("und_breakeven_ex26", -lo["a"] / lo["b"] / 1000, "US$ bn", "Energy revenue at which the underlying change in reserves is zero, fitted without fiscal 2026", "cbtt_eb24 cbtt_dp26 roe26")
d("res_sep25", Rm["2025-09"] / 1000, "US$ bn", "Net international reserves, end-September 2025", "cbtt_dp25")
d("res_now", Rm["2026-08"] / 1000, "US$ bn", "Net international reserves, end-August 2026", "cbtt_dp26")
d("res_fall_2014", -pct(Rm["2026-08"], RES[2014]), "%", "End-August 2026 against end-2014 (US$11,493.2m)", "cbtt_dp26 wb")
d("cover_old", Rm["2024-12"] / 8.0, "US$ m a month", "Reserves of US$5,599.1m / 8.0 months, December 2024: the monthly import bill implied by the published cover", "cbtt_dp25")
d("cover_new", Rm["2025-01"] / 6.4, "US$ m a month", "Reserves of US$5,473.2m / 6.4 months, January 2025", "cbtt_dp25")
d("cover_jump", pct(Rm["2025-01"] / 6.4, Rm["2024-12"] / 8.0), "%", "Change in the implied monthly import bill between December 2024 and January 2025", "cbtt_dp25")
d("cover_res_change", pct(Rm["2025-01"], Rm["2024-12"]), "%", "Change in reserves, December 2024 to January 2025", "cbtt_dp25")
d("cover_old_basis", Rm["2026-08"] / (Rm["2024-12"] / 8.0), "months", "August 2026 reserves / the import bill implied in December 2024", "cbtt_dp25 cbtt_dp26")

# ---- saving out of a depleting resource (Hartwick test)
gs = {}
for y in range(2011, 2021):
    s = A["gross_capital_formation"][y] / 100 * A["gdp_usd"][y] + CA[y]
    dep_ = A["energy_depletion"][y] / 100 * A["gni_usd"][y]; cfc = A["fixed_capital_consumption"][y] / 100 * A["gni_usd"][y]
    gs[y] = (s, dep_, cfc, NEO[y])
d("hart_dep", sum(v[1] for v in gs.values()) / 1000, "US$ bn", "Energy depletion, World Bank estimate, summed over 2011 to 2020", "wb")
d("hart_net", sum(v[0] - v[1] - v[2] for v in gs.values()) / 1000, "US$ bn", "Investment plus current account, less wear of fixed capital, less energy depletion, 2011 to 2020", "wb")
d("hart_net_neo", sum(v[0] - v[1] - v[2] + v[3] for v in gs.values()) / 1000, "US$ bn", "Investment less wear on capital plus the current account less energy used up, 2011 to 2020, with errors and omissions counted as money the country no longer has", "wb")

# ================================================================ 4. output, prices and the state
gc = A["gdp_const"]; fb = A["gdp_const_fbt"]
d("gdp_wb_fall", -pct(A["gdp_real_2015usd"][2025], A["gdp_real_2015usd"][2014]), "%", "Real GDP, 2025 against 2014, constant 2015 US dollars", "wb")
d("gdp_2026", pct(gc[2026], gc[2025]), "%", "Real GDP, 2026 estimate against 2025, constant 2012 prices", "roe26")
d("gdp_2325", pct(gc[2025], gc[2023]), "%", "Real GDP, 2025 against 2023", "roe26")
d("fb_2325", pct(fb[2025], fb[2023]), "%", "Real output of food, beverages and tobacco, 2025 against 2023", "roe26")
d("fb_2325_ttm", fb[2025] - fb[2023], "TT$ m", "Rise in real output of food, beverages and tobacco, 2023 to 2025, 2012 prices", "roe26")
d("gdp_2325_ttm", gc[2025] - gc[2023], "TT$ m", "Rise in real GDP, 2023 to 2025, 2012 prices", "roe26")
d("fb_share_growth", 100 * (fb[2025] - fb[2023]) / (gc[2025] - gc[2023]), "%", "Food, beverages and tobacco's share of all growth in real GDP, 2023 to 2025", "roe26")
d("gdp_ex_2325", pct(gc[2025] - fb[2025], gc[2023] - fb[2023]), "%", "Real GDP without food, beverages and tobacco, 2025 against 2023", "roe26")
d("gdp_ex_2326", pct(gc[2026] - fb[2026], gc[2023] - fb[2023]), "%", "Real GDP without food, beverages and tobacco, 2026 estimate against 2023", "roe26")
d("gdp_2326", pct(gc[2026], gc[2023]), "%", "Real GDP, 2026 estimate against 2023", "roe26")
FYGDP = {2025: 174971.6, 2026: 179597.1}
d("deficit_26", -100 * F["overall_balance"][2026] / FYGDP[2026], "% of GDP", "Fiscal 2026 deficit (TT$7,000.0m) / fiscal-year GDP (TT$179,597.1m)", "roe26")
d("debt_service_share", 100 * A["mof_debt_service"][2026] / F["revenue"][2026], "%", "Debt service (TT$21,063.1m) / total revenue (TT$54,247.1m), fiscal 2026", "roe26")
d("capex_fall", pct(F["capital_expenditure"][2026], F["capital_expenditure"][2023]), "%", "Government capital spending, fiscal 2026 against fiscal 2023", "roe26")
d("transfers_share", 100 * F["transfers_subsidies"][2026] / F["expenditure"][2026], "%", "Transfers and subsidies / total expenditure, fiscal 2026", "roe26")
d("state_dep_2021", A["imf_govt_deposits_cbtt"][2021] / 1000, "TT$ bn", "Government deposits at the Central Bank, end-2021", "imf26120")
d("state_dep_2025", A["imf_govt_deposits_cbtt"][2025] / 1000, "TT$ bn", "Government deposits at the Central Bank, end-2025", "imf26120")
d("state_dep_2015", A["imf_govt_deposits_fincorps"][2015] / 1000, "TT$ bn", "Government claims on all financial corporations, 2015", "imf26120")
d("state_dep_2024", A["imf_govt_deposits_fincorps"][2024] / 1000, "TT$ bn", "Government claims on all financial corporations, 2024", "imf26120")
d("debt_service_share25", 100 * A["mof_debt_service"][2025] / F["revenue"][2025], "%", "Debt service / total revenue (TT$48,334.3m), fiscal 2025", "roe26")
d("repay_25", -F["external_repayment"][2025] / 1000, "TT$ bn", "Repayments of foreign debt by the central government, fiscal 2025", "roe26")
d("repay_26", -F["external_repayment"][2026] / 1000, "TT$ bn", "Repayments of foreign debt by the central government, fiscal 2026", "roe26")
d("borrow_26", F["external_borrowing"][2026] / 1000, "TT$ bn", "New foreign borrowing by the central government, fiscal 2026", "roe26")
d("refunds_gdp", 100 * 10.6 * 1000 / FYGDP[2026], "% of GDP", "Tax refunds owed (TT$10.6bn) / fiscal 2026 GDP (TT$179,597.1m)", "hansard roe26")
d("ttec_gdp", 100 * 12.1 * 1000 / FYGDP[2026], "% of GDP", "T&TEC's debt to the National Gas Company (TT$12.1bn) / fiscal 2026 GDP (TT$179,597.1m)", "sur10 roe26")
d("tax_catchup", F["oil_company_taxes"][2026] - F["oil_company_taxes"][2025], "TT$ m", "Oil-company tax receipts, fiscal 2026 less fiscal 2025", "roe26")

# ================================================================ 5. instruments
S = OrderedDict(); W = {}
for r in read("production_index.csv"):
    S.setdefault(r["industry"], OrderedDict())[r["quarter"]] = float(r["index_1995_100"]); W[r["industry"]] = float(r["weight"])
GROUPS = {"Food Processing", "Drink and Tobacco", "Textiles, Garments and Footwear", "Printing, Publishing and Paper Converters",
          "Wood and Related Products", "Chemicals", "Assembly Type and Related Products", "Miscellaneous Manufacturing", "Petrochemicals",
          "Oil and Natural Gas Refining", "natural gas exploration, production and refining)", "natural gas exploration, production and refining) (2)", "Sugar"}
leaf = [k for k in S if k not in GROUPS]
QS = list(S["Electricity"])
gy = {k: [None if i < 4 or not S[k].get(QS[i - 4]) else 100 * (S[k][QS[i]] / S[k][QS[i - 4]] - 1) for i in range(len(QS))] for k in leaf}
run = {}
for k in leaf:
    run[k], n = [], 0
    for i, g in enumerate(gy[k]):
        same = i and g is not None and gy[k][i - 1] is not None and abs(g - gy[k][i - 1]) < 0.005
        n = 0 if g is None else n + 1 if same else 1
        run[k].append(n)
TOTW = sum(W[k] for k in leaf)
rep = [100 * sum(W[k] for k in leaf if run[k][i] >= 2) / TOTW for i in range(len(QS))]
rep5 = [100 * sum(W[k] for k in leaf if run[k][i] >= 5) / TOTW for i in range(len(QS))]
how_r = "Weight of industries whose year-on-year growth equals the previous quarter's to within 0.005 percentage points"
d("rep_now", rep[-1], "% of index weight", how_r + ", first quarter of 2026", "cso_idp")
d("rep_2013", mean(rep[QS.index("2013Q2"):QS.index("2013Q4") + 1]), "% of index weight", how_r + ", mean of the second to fourth quarters of 2013", "cso_idp")
d("rep_1319", mean(rep[QS.index("2013Q2"):QS.index("2019Q4") + 1]), "% of index weight", how_r + ", mean of 2013 to 2019", "cso_idp")
d("rep5_now", rep5[-1], "% of index weight", "Weight of industries that have repeated the same growth rate for five quarters or more, first quarter of 2026", "cso_idp")
d("rep5_n", float(sum(run[k][-1] >= 5 for k in leaf)), "industries", "Number of the 44 industries that have repeated the same growth rate for five quarters or more", "cso_idp")
d("idp_n", float(len(leaf)), "industries", "Lowest-level industries in the Index of Domestic Production", "cso_idp")
d("tobacco_run", float(run["Tobacco"][-1]), "quarters", "Consecutive quarters in which tobacco output is recorded as falling exactly 20.00% year on year", "cso_idp")
ALC, FRU = "Alcoholic drinks", "Fruit and vegetable processing"


def yr(k, y):
    return mean(S[k][f"{y}Q{q}"] for q in (1, 2, 3, 4))


d("alc_index", yr(ALC, 2025) / yr(ALC, 2012), "times", "Index of alcoholic drinks output, 2025 mean / 2012 mean", "cso_idp")
d("fruit_index", yr(FRU, 2025) / yr(FRU, 2012), "times", "Index of fruit and vegetable processing, 2025 mean / 2012 mean", "cso_idp")
HO = OrderedDict(); WH = {}
for r in read("hours_index.csv"):
    HO.setdefault(r["industry"], {})[r["quarter"]] = float(r["index_1995_100"])
hk = [k for k in HO if k.lower().startswith("alcoholic")][0]
d("alc_hours", pct(mean(HO[hk][f"2025Q{q}"] for q in (1, 2, 3, 4)), mean(HO[hk][f"2023Q{q}"] for q in (1, 2, 3, 4))), "%", "Index of hours worked in alcoholic drinks, 2025 against 2023", "cso_hours")
d("alc_output", pct(yr(ALC, 2025), yr(ALC, 2023)), "%", "Index of alcoholic drinks output, 2025 against 2023", "cso_idp")

# rebuild quarterly food, beverages and tobacco GDP from the production index (non-negative least squares)
GQ = defaultdict(dict); GC = defaultdict(dict)
for r in read("gdp_quarterly.csv"):
    if r["constant_2012_ttm"]:
        GQ[r["industry"]][r["quarter"]] = float(r["constant_2012_ttm"])
    if r["current_ttm"]:
        GC[r["industry"]][r["quarter"]] = float(r["current_ttm"])
FBT, TOT = "Food, beverages and tobacco products", "GDP at producer prices"
SUB = ["Meat, poultry and fish", "Dairy Products", FRU, "Grain and feed mills", "Vegetable oils, animal fats/fats", "Bakeries", "Miscellaneous", "Tobacco", ALC, "Non-alcoholic drinks"]


def nnls(Xm, y, sweeps=60000):
    """Coordinate descent on 1/2|Xb-y|^2 with b >= 0."""
    p = len(Xm[0]); XtX = [[sum(r[i] * r[j] for r in Xm) for j in range(p)] for i in range(p)]
    Xty = [sum(r[i] * v for r, v in zip(Xm, y)) for i in range(p)]; w = [0.0] * p
    for _ in range(sweeps):
        big = 0.0
        for i in range(p):
            nw = max(0.0, w[i] + (Xty[i] - sum(XtX[i][j] * w[j] for j in range(p))) / XtX[i][i])
            big = max(big, abs(nw - w[i]) * math.sqrt(XtX[i][i])); w[i] = nw
        if big < 1e-9:
            break
    return w


qq = [q for q in QS if q in GQ[FBT]]
base = {k: mean(S[k][f"2012Q{q}"] for q in (1, 2, 3, 4)) for k in SUB}
Xm = [[S[k][q] / base[k] for k in SUB] for q in qq]; yv = [GQ[FBT][q] for q in qq]
w = nnls(Xm, yv); fit = [sum(a * c for a, c in zip(r, w)) for r in Xm]
my = mean(yv)
d("fb_fit_r2", 1 - sum((a - c) ** 2 for a, c in zip(yv, fit)) / sum((a - my) ** 2 for a in yv), "", "R-squared of quarterly food, beverages and tobacco GDP rebuilt from ten production sub-indices (non-negative least squares), 2012Q1-2026Q1, n = 57", "cso_gdp cso_idp")
d("fb_fit_max", 100 * max(abs(a / c - 1) for a, c in zip(fit, yv)), "%", "Largest quarterly error of that reconstruction", "cso_gdp cso_idp")
rise = sum(fit[qq.index(f"2025Q{q}")] - fit[qq.index(f"2023Q{q}")] for q in (1, 2, 3, 4))
con = {k: w[i] * sum((S[k][f"2025Q{q}"] - S[k][f"2023Q{q}"]) / base[k] for q in (1, 2, 3, 4)) for i, k in enumerate(SUB)}
d("fb_from_alc", 100 * con[ALC] / rise, "%", "Share of the rebuilt 2023-2025 rise that comes from the alcoholic drinks index", "cso_gdp cso_idp")
d("fb_from_fruit", 100 * con[FRU] / rise, "%", "Share of the rebuilt 2023-2025 rise that comes from the fruit and vegetable processing index", "cso_gdp cso_idp")


def ann(D, k, y):
    return sum(D[k][f"{y}Q{q}"] for q in (1, 2, 3, 4))


defl = {y: 100 * ann(GC, FBT, y) / ann(GQ, FBT, y) for y in range(2012, 2026)}
d("fb_deflator", pct(defl[2025], defl[2023]), "%", "Current-price / constant-price output of food, beverages and tobacco, 2025 against 2023: the price fall the accounts imply", "cso_gdp")
d("fb_nominal", pct(ann(GC, FBT, 2025), ann(GC, FBT, 2023)), "%", "Food, beverages and tobacco output at current prices, 2025 against 2023", "cso_gdp")
EXC = F["excise"]
d("excise_2325", pct(EXC[2025], EXC[2023]), "%", "Excise duty receipts, fiscal 2025 against fiscal 2023, before the October 2025 rate rise", "roe26")
XS = defaultdict(lambda: defaultdict(float))
for r in read("exports_sitc.csv"):
    if r["ttd"]:
        XS[r["section"]][r["quarter"]] += float(r["ttd"])
fb_sec = [k for k in XS if k.startswith("0:") or k.startswith("1:")]


def xfb(y, qs=(1, 2, 3, 4)):
    return sum(XS[k][f"{y}Q{q}"] for k in fb_sec for q in qs) / 1e6


d("fb_exports", pct(xfb(2025), xfb(2023)), "%", "Customs exports of food, live animals, beverages and tobacco (SITC 0 and 1), 2025 against 2023, TT$", "cso_trade")
d("fb_exports_rise", xfb(2025) - xfb(2023), "TT$ m", "Rise in customs exports of food, beverages and tobacco, 2023 to 2025, current TT$", "cso_trade")
d("ang_rev", pct(1117.3, 1055.9), "%", "Angostura Holdings group revenue, 2025 (TT$1,117.3m) against 2023 (TT$1,055.9m)", "ang25")
qg = {}
for i, q in enumerate(qq):
    if i >= 4:
        p = qq[i - 4]
        qg[q] = (pct(GQ[TOT][q], GQ[TOT][p]), pct(GQ[TOT][q] - GQ[FBT][q], GQ[TOT][p] - GQ[FBT][p]))
d("q126", qg["2026Q1"][0], "%", "Real GDP at producer prices, first quarter of 2026 against a year earlier", "cso_gdp")
d("q126_ex", qg["2026Q1"][1], "%", "Real GDP without food, beverages and tobacco, first quarter of 2026 against first quarter of 2025", "cso_gdp")

PP = OrderedDict(); PW = {}
for r in read("producer_prices.csv"):
    PP.setdefault(r["line"], OrderedDict())[r["quarter"]] = float(r["index_oct1978_100"]); PW[r["line"]] = r["weight"]
q13 = "2013Q1"
pleaf = OrderedDict((k, v) for k, v in PP.items() if not k.isupper())   # capitals are group totals
never = [k for k, v in pleaf.items() if len(set(round(x, 6) for x in v.values())) == 1]
since13 = [k for k, v in pleaf.items() if len(set(round(x, 6) for q, x in v.items() if q >= q13)) == 1]
wsum = lambda ks: sum(float(PW[k]) for k in ks) / 10
d("ppi_never", wsum(never), "% of index weight", f"Weight of the {len(never)} producer price lines whose index is identical in every quarter from 2000 to the second quarter of 2026", "cso_ppi")
d("ppi_never_n", float(len(never)), "lines", "Number of producer price lines whose index is identical in every quarter from 2000 to the second quarter of 2026", "cso_ppi")
d("ppi_2013", wsum(since13), "% of index weight", f"Weight of the {len(since13)} producer price lines that have not changed since the first quarter of 2013 or earlier", "cso_ppi")
d("ppi_2013_n", float(len(since13)), "lines", "Number of producer price lines that have not changed since the first quarter of 2013 or earlier", "cso_ppi")
d("ppi_n", float(len(pleaf)), "lines", "Producer price lines published, group totals left out", "cso_ppi")

# population by age: official estimate, labour force survey, United Nations
POP = defaultdict(dict)
for r in read("population_age.csv"):
    POP[int(r["year"])][r["age"]] = float(r["persons"])
AGES = [a for a in POP[2025] if a[0].isdigit()]
old = [a for a in AGES if int(a.replace("+", "").split("-")[0].split(" ")[0]) >= 65]
off65 = {y: sum(POP[y][a] for a in old) for y in POP}; offT = {y: sum(POP[y][a] for a in AGES) for y in POP}
spread = max(abs(max(POP[y][a] / POP[y - 1][a] for a in AGES) - min(POP[y][a] / POP[y - 1][a] for a in AGES)) for y in range(2012, 2026))
d("age_spread", 1e4 * spread, "basis points", "Largest gap in any year from 2012 to 2025 between the fastest- and slowest-growing of the 17 age bands", "cso_pop")
d("off65_2011", 100 * off65[2011] / offT[2011], "%", "Share aged 65 and over in the official estimate, 2011", "cso_pop")
d("off65_2025", 100 * off65[2025] / offT[2025], "%", "Share aged 65 and over in the official estimate, 2025", "cso_pop")
d("off65_n", off65[2025], "people", "People aged 65 and over in the official estimate, 2025", "cso_pop")
d("un65_2025", A["share_65plus_un"][2025], "%", "Share aged 65 and over, United Nations estimate carried by the World Bank, 2025", "wb")
L = defaultdict(dict)
for r in read("labour_force_age.csv"):
    L[r["age"]][int(r["year"])] = {k: int(v) for k, v in r.items() if k not in ("age", "year")}
d("lfs65_2014", L["65+"][2014]["population_15plus"], "people", "People aged 65 and over in the Labour Force Survey, 2014", "cso_lfs")
d("lfs65_2025", L["65+"][2025]["population_15plus"], "people", "People aged 65 and over in the Labour Force Survey, 2025", "cso_lfs")
d("lfs65_gap", L["65+"][2025]["population_15plus"] - off65[2025], "people", "Labour Force Survey count less the population estimate, aged 65 and over, 2025: same office, same year", "cso_lfs cso_pop")

# ================================================================ 6. people
T = L["Total all ages"]
jobs14, jobs25 = T[2014]["with_jobs"], T[2025]["with_jobs"]
d("jobs_lost", jobs14 - jobs25, "jobs", "Persons with jobs, 2014 less 2025", "cso_lfs")
d("jobs_lost_pct", pct(jobs25, jobs14), "%", "Persons with jobs, 2025 against 2014", "cso_lfs")
u = lambda y: 100 * T[y]["unemployed"] / T[y]["labour_force"]
pr = lambda y: 100 * T[y]["labour_force"] / T[y]["population_15plus"]
d("unemp_2014", u(2014), "%", "Unemployment rate, 2014", "cso_lfs"); d("unemp_2025", u(2025), "%", "Unemployment rate, 2025", "cso_lfs")
d("part_2014", pr(2014), "%", "Labour force participation rate, 2014", "cso_lfs"); d("part_2025", pr(2025), "%", "Labour force participation rate, 2025", "cso_lfs")
B = [a for a in L if a[0].isdigit()]
pa = lambda a, y: L[a][y]["population_15plus"]; ra = lambda a, y: L[a][y]["labour_force"] / pa(a, y)
ta, tb = sum(pa(a, 2014) for a in B), sum(pa(a, 2025) for a in B)
comp = sum((pa(a, 2025) / tb - pa(a, 2014) / ta) * (ra(a, 2014) + ra(a, 2025)) / 2 for a in B)
with_ = sum((ra(a, 2025) - ra(a, 2014)) * (pa(a, 2025) / tb + pa(a, 2014) / ta) / 2 for a in B)
d("part_ageing", -100 * comp, "points", "Part of the 2014-2025 fall in participation due to the changing age mix (midpoint shift-share over 11 age bands)", "cso_lfs")
d("part_within", -100 * with_, "points", "Part of the fall due to lower participation within age bands", "cso_lfs")
d("part_ageing_share", 100 * comp / (comp + with_), "%", "Share of the fall in participation explained by age mix", "cso_lfs")
ORD = ["15-19", "20-24", "25-29", "30-34", "35-39", "40-44", "45-49", "50-54", "55-59", "60-64"]
av = lambda a, ys: mean(pa(a, y) for y in ys)
coh = [{"from": ORD[i], "to": ORD[i + 2], "then": av(ORD[i], (2013, 2014, 2015)), "now": av(ORD[i + 2], (2023, 2024, 2025))} for i in range(8)]
yng = coh[:3]
d("cohort_young", pct(sum(c["now"] for c in yng), sum(c["then"] for c in yng)), "%", "People aged 15-29 in 2013-15 compared with people aged 25-39 in 2023-25: the same birth cohorts ten years on, three-year means", "cso_lfs")
d("cohort_young_n", sum(c["then"] for c in yng) - sum(c["now"] for c in yng), "people", "Missing members of those cohorts", "cso_lfs")
mid = coh[3:6]
d("cohort_mid", pct(sum(c["now"] for c in mid), sum(c["then"] for c in mid)), "%", "People aged 30-44 in 2013-15 compared with people aged 40-54 in 2023-25", "cso_lfs")
br, dr, pop = A["birth_rate"], A["death_rate"], A["population"]
births = {y: br[y] * pop[y] / 1000 for y in br}; deaths = {y: dr[y] * pop[y] / 1000 for y in dr}
d("births_2020", births[2020], "births", "Birth rate of 11.51 per 1,000 x mid-year population", "roe26"); d("births_2025", births[2025], "births", "Provisional birth rate of 7.97 per 1,000 x mid-year population", "roe26")
d("births_fall", -pct(births[2025], births[2020]), "%", "Implied births, 2025 against 2020", "roe26")
d("natural_2025", births[2025] - deaths[2025], "people", "Implied births less implied deaths, 2025", "roe26")
nat = sum(births[y] - deaths[y] for y in range(2021, 2026))
d("implied_mig", pop[2025] - pop[2020] - nat, "people", "Official population change, 2020 to 2025, less births minus deaths over 2021 to 2025: net immigration the official estimate must be assuming", "roe26")
d("natural_sum", nat, "people", "Implied births less deaths, 2021 to 2025", "roe26")
d("nis_gap", 6628.0 - 5000.8, "TT$ m", "National Insurance benefits (TT$6,628.0m) less contributions (TT$5,000.8m), fiscal 2025", "nis26")
d("nis_ratio", 473707 / 230722, "contributors per beneficiary", "473,707 contributors / 230,722 beneficiaries", "nis26")

# ================================================================ 7. the record of forecasts
V = defaultdict(dict)
for r in read("weo_vintages.csv"):
    V[r["vintage"]][int(r["year"])] = (float(r["real_gdp_growth_pct"]), r["kind"])
ACT = {int(r["year"]): float(r["real_gdp_growth_pct"]) for r in read("growth_outturn.csv")}
err = defaultdict(list)
for v, s in V.items():
    y0 = int(v[:4])
    for y, (g, kind) in s.items():
        if kind == "forecast" and y in ACT and y > y0:
            err[y - y0].append((g - ACT[y], y))
for h in (1, 3, 5):
    d(f"weo_bias_{h}", mean(x for x, _ in err[h]), "points", f"Mean of (forecast less outturn) for growth {h} year(s) ahead, all April and October vintages from 2008", "weo_2025_04 imf26120")
ahead = [x for h in err for x, y in err[h] if y != 2020]
d("weo_over", 100 * sum(x > 0 for x in ahead) / len(ahead), "%", "Share of all forecasts one to five years ahead that were above the outturn, leaving out 2020", "weo_2025_04 imf26120")
d("weo_n", float(len(ahead)), "forecasts", "Number of forecasts in that test", "weo_2025_04")


def cum(gs_):
    x = 1.0
    for g_ in gs_:
        x *= 1 + g_ / 100
    return 100 * (x - 1)


v15 = V["2015-04"]
d("weo15_fc", cum(v15[y][0] for y in range(2015, 2021)), "%", "Cumulative growth 2015-2020 forecast in April 2015", "weo_2025_04")
d("weo15_19_fc", cum(v15[y][0] for y in range(2015, 2020)), "%", "Cumulative growth 2015-2019 forecast in April 2015", "weo_2025_04")
d("weo15_19_act", cum(ACT[y] for y in range(2015, 2020)), "%", "Cumulative growth 2015-2019 as now recorded", "weo_2025_04")
d("weo15_act", cum(ACT[y] for y in range(2015, 2021)), "%", "Cumulative growth 2015-2020 as now recorded", "weo_2025_04")
d("gas_promise_miss", -pct(gas("production", 2021), 4140), "%", "2021 output against the 4.14 bcf/d projected to Parliament in the 2018-19 budget debate", "enow18 meei")
PR = read("gas_projects.csv")
stack = sum(float(r["peak_mmscfd"]) for r in PR)
d("stack", stack, "mmcf/d", "Sum of the peak rates of the seven named projects not yet producing (midpoint of 100-130 for Aphrodite)", "hansard")
d("stack_ratio", 100 * stack / g26, "%", "Promised peak additions / January-June 2026 output", "hansard meei")

# ================================================================ 8. what a molecule earns
MMCF_YR = 365.0
gas25 = lambda s: gas(s, 2025)
lng_usd = A["bop_gas_exports"][2025] / (gas25("lng") * MMCF_YR / 1000)      # US$ m per bcf = US$ per mcf
pet_usd = A["bop_petrochemical_exports"][2025] / ((gas25("ammonia") + gas25("methanol") + gas25("ammonia_derivatives")) * MMCF_YR / 1000)
d("mcf_lng", lng_usd, "US$ per mcf", "2025 gas exports (US$2,867.3m) / gas delivered to LNG in 2025", "roe26 meei")
d("mcf_pet", pet_usd, "US$ per mcf", "2025 petrochemical exports (US$3,326.7m) / gas delivered to ammonia, methanol and derivatives in 2025", "roe26 meei")
d("power_forgone", gas25("power") * MMCF_YR / 1000 * lng_usd, "US$ m a year", "Gas burned for power in 2025 x what the same gas earned as LNG", "roe26 meei")
home = gas25("power") * MMCF_YR / 1000 * lng_usd * OUT["home_share"]["value"] / 100
d("power_home", home, "US$ m a year", "What that gas would have earned as LNG x the share of export earnings that came home in fiscal 2022 to 2025", "roe26 meei cbar cbar25 wb")
d("power_home_share", 100 * home / cb[2025], "%", "That amount / the Central Bank's dollar sales to dealers in 2025 (US$1,287.7m)", "roe26 meei cbar cbar25 cbtt_mpr26 wb")
d("sur_households", 100 * 364251 / 472579, "%", "364,251 accounts at or below 2,000 kWh / 472,579 residential accounts", "sur10")

# ================================================================ 9. further checks quoted in the text
d("fx_gap_2025", (sell[2025] - buy[2025]) / 1000, "US$ bn", "US$ sold to the public less US$ bought from the public, 2025", "cbtt_mpr26")
neo, ca = A["net_errors_omissions"], A["current_account"]
d("neo_neg", float(sum(neo[y] < 0 for y in range(2011, 2026))), "years", "Years from 2011 to 2025 in which net errors and omissions were negative, out of 15", "wb")
d("neo_sign_p", 100 * (math.comb(15, 14) + 1) / 2 ** 15, "%", "Chance of 14 or more negatives in 15 fair coin tosses: 16 / 32,768", "wb")
share_from = {s0: 100 * -sum(neo[y] for y in range(s0, 2026)) / sum(ca[y] for y in range(s0, 2026)) for s0 in range(2011, 2022)}
d("neo_share_min", min(share_from.values()), "%", "Lowest value of cumulative errors / cumulative surplus to 2025 across start years 2011 to 2021", "wb")
d("neo_share_max", max(share_from.values()), "%", "Highest value of the same ratio across start years 2011 to 2021", "wb")
old_new_cover = 5473.2 / (5599.1 / 8.0)
d("cover_def", old_new_cover - 6.4, "months", "January 2025 reserves on the December 2024 import bill (7.8 months) less the published 6.4 months", "cbtt_dp25")
d("cover_def_share", 100 * (old_new_cover - 6.4) / 1.6, "%", "Fall in import cover not explained by the change in reserves / the published fall from 8.0 to 6.4 months", "cbtt_dp25")
d("refund_per_bn", 1000 / FX, "US$ m", "TT$1bn at TT$6.75", "imf26120")
d("refund_usd", 10.6 / FX, "US$ bn", "Tax refunds owed (TT$10.6bn) at TT$6.75", "hansard")
d("refund_share", 100 * 10600 / FX / A["fx_purchases_public"][2025], "%", "Refunds owed in US$ / US$ bought by banks from the public in 2025", "hansard cbtt_mpr26")
IDP = {(r["industry"], r["quarter"]): float(r["index_1995_100"]) for r in read("production_index.csv")}
HRS = {(r["industry"], r["quarter"]): float(r["index_1995_100"]) for r in read("hours_index.csv")}
furn = "Metal furniture"
d("furn_now", IDP[furn, "2026Q1"], "index, 1995 = 100", "Output index for metal furniture, first quarter of 2026", "cso_idp")
d("furn_2019", IDP[furn, "2019Q1"], "index, 1995 = 100", "Output index for metal furniture, first quarter of 2019", "cso_idp")
d("furn_ratio", IDP[furn, "2026Q1"] / IDP[furn, "2019Q1"], "times", "Metal furniture output, first quarter of 2026 / first quarter of 2019", "cso_idp")
fh = [k for k, _ in HRS if k.lower().startswith("metal furn")][0]
d("furn_hours", pct(HRS[fh, "2026Q1"], HRS[fh, "2019Q1"]), "%", "Hours worked in metal furniture, first quarter of 2026 against first quarter of 2019", "cso_hours")
for u_ in ("lng", "ammonia", "methanol", "power"):
    d(f"cut_{u_}", -pct(OUT[f"use_{u_}_h126"]["value"], OUT[f"use_{u_}_2014"]["value"]), "%", f"Fall in gas used for {u_}, 2014 mean to January-June 2026 mean", "meei")
d("gas_lost", OUT["gas_2014"]["value"] - OUT["gas_h126"]["value"], "mmcf/d", "2014 mean less January-June 2026 mean", "meei")
unit = 0.37 * 1.125
d("sur_mult_low", (unit + 0.85) / unit, "times", "(TT$0.37 plus 12.5% VAT plus the TT$0.85 surcharge) / (TT$0.37 plus VAT)", "ttecsur sur10")
d("sur_mult_high", (unit + 1.70) / unit, "times", "(TT$0.37 plus 12.5% VAT plus the TT$1.70 surcharge) / (TT$0.37 plus VAT)", "ttecsur sur10")
IM = {int(r["fiscal_year"]): r for r in read("imf_energy_revenue.csv")}
imf27 = float(IM[2027]["imf_energy_revenue_pct_gdp"]) * float(IM[2027]["imf_nominal_gdp_ttbn"]) / 100
d("imf_rev27", imf27, "TT$ bn", "IMF projection for 2027, May 2026: 11.6% of GDP of TT$190.2bn", "imf26120")
d("imf_def_gap", mean(float(IM[y]["imf_energy_revenue_ttm"]) - F["energy_revenue"][y] for y in (2024, 2025, 2026)) / 1000, "TT$ bn", "Mean gap between the IMF's and the Ministry of Finance's measure of energy revenue, fiscal 2024 to 2026", "imf26120 roe26")
d("budget_def_gap", pub["budget26_energy"] - pub["budget26_oil"], "TT$ bn", "Energy revenue in the fiscal 2026 budget as the Ministry's review describes it (TT$15.2331bn) less “oil revenue” in the same budget (TT$11.254bn). Total revenue is the same in both, TT$55.367bn", "roe26 bs26")
d("budget_wide27", pub["budget_oilrev"] + OUT["budget_def_gap"]["value"], "TT$ bn", "“Oil revenue” in the fiscal 2027 budget (TT$14.355bn) plus that difference", "hansard roe26 bs26")
BR = {int(r["fiscal_year"]): float(r["usd_per_barrel"]) for r in read("brent_fiscal.csv")}


def gas_fy(y):
    ms = [f"{y-1}-{m}" for m in (10, 11, 12)] + [f"{y}-{m:02d}" for m in range(1, 10)]
    return mean(G["production"][m] for m in ms if m in G["production"])


kp = ols([math.log(BR[y]) for y in sorted(BR)], [math.log(F["energy_revenue"][y] / gas_fy(y)) for y in sorted(BR)])
d("kappa", kp["b"], "", "Slope of ln(energy revenue / gas output) on ln(Brent), fiscal 2021 to 2026, n = 6 (fiscal 2026 price and gas: October to June)", "roe26 meei")
d("kappa_se", kp["se"], "", "Standard error of that slope", "roe26 meei")
d("kappa_r2", kp["r2"], "", "R-squared of that regression", "roe26 meei")
d("month_imports", 5293.1 / 6.1, "US$ m a month", "August 2026 net official reserves (US$5,293.1m) / published cover (6.1 months)", "cbtt_dp26")
d("fxdep_vs_res", 100 * 4300 / 5287.6, "%", "Foreign-currency deposits at banks (US$4.3bn, May 2026) / net international reserves (August 2026)", "cbtt_dp26")
EB = {int(r["year"]): float(r["usd_per_barrel"]) for r in read("brent_annual.csv")}
gas_y = {y: gas("production", y) for y in range(2016, 2026)}
RG = A["gdp_real_2015usd"]


def corr(x, y):
    mx, my = mean(x), mean(y)
    return sum((a - mx) * (c - my) for a, c in zip(x, y)) / math.sqrt(sum((a - mx) ** 2 for a in x) * sum((c - my) ** 2 for c in y))


yy = [y for y in range(2017, 2026) if y != 2020]
g_ = [pct(RG[y], RG[y - 1]) for y in yy]
d("r_gas", corr([pct(gas_y[y], gas_y[y - 1]) for y in yy], g_), "correlation", "Real GDP growth with growth in gas output, 2017 to 2025 without 2020, n = 8", "wb meei")
d("r_oil", corr([pct(EB[y], EB[y - 1]) for y in yy], g_), "correlation", "Real GDP growth with the change in Brent, 2017 to 2025 without 2020, n = 8", "wb eia")
# ================================================================ 10. the neighbour that let its currency move
NB = defaultdict(dict)
for r in read("neighbour.csv"):
    NB[r["country"]][int(r["year"])] = {k: float(r[k]) for k in ("reserves_usm", "lcu_per_usd", "gdp_real_2015usm", "current_account_usm") if r[k]}
J, T_ = NB["JAM"], NB["TTO"]
d("jam_res_2014", J[2014]["reserves_usm"] / 1000, "US$ bn", "Jamaica, total reserves, end-2014", "wb")
d("jam_res_2025", J[2025]["reserves_usm"] / 1000, "US$ bn", "Jamaica, total reserves, end-2025", "wb")
d("tto_res_2014", T_[2014]["reserves_usm"] / 1000, "US$ bn", "Trinidad and Tobago, total reserves, end-2014", "wb")
d("tto_res_2025", T_[2025]["reserves_usm"] / 1000, "US$ bn", "Trinidad and Tobago, total reserves, end-2025", "wb")
d("jam_res_gain", (J[2025]["reserves_usm"] - J[2010]["reserves_usm"]) / 1000, "US$ bn", "Jamaica, total reserves, end-2025 less end-2010", "wb")
d("jam_ca_sum", sum(J[y]["current_account_usm"] for y in range(2011, 2026)) / 1000, "US$ bn", "Jamaica, sum of current-account balances, 2011 to 2025", "wb")
d("jam_inflow", (J[2025]["reserves_usm"] - J[2010]["reserves_usm"] - sum(J[y]["current_account_usm"] for y in range(2011, 2026))) / 1000, "US$ bn", "Jamaica, rise in reserves plus the cumulative current-account deficit, 2011 to 2025: net money that came in on other accounts", "wb")
d("jam_fx", pct(J[2025]["lcu_per_usd"], J[2014]["lcu_per_usd"]), "%", "Jamaican dollars per US dollar, 2025 average against 2014 average", "wb")
d("tto_fx", pct(T_[2025]["lcu_per_usd"], T_[2014]["lcu_per_usd"]), "%", "TT dollars per US dollar, 2025 average against 2014 average", "wb")
d("jam_gdp", pct(J[2025]["gdp_real_2015usm"], J[2014]["gdp_real_2015usm"]), "%", "Jamaica, real GDP, 2025 against 2014, constant 2015 US dollars", "wb")

d("gdp_flat_2325", pct(A["gdp_const"][2025] - (A["gdp_const_fbt"][2025] - A["gdp_const_fbt"][2023]), A["gdp_const"][2023]), "%", "Real GDP, 2025 against 2023, with food, beverages and tobacco held at its 2023 level", "roe26")
d("gdp_flat_2326", pct(A["gdp_const"][2026] - (A["gdp_const_fbt"][2026] - A["gdp_const_fbt"][2023]), A["gdp_const"][2023]), "%", "Real GDP, 2026 estimate against 2023, with food, beverages and tobacco held at its 2023 level", "roe26")
d("fb_2326", pct(A["gdp_const_fbt"][2026], A["gdp_const_fbt"][2023]), "%", "Real output of food, beverages and tobacco, 2026 estimate against 2023", "roe26")
d("lfs65_share", 100 * 220500 / 1367764, "%", "People aged 65 and over in the Labour Force Survey, 2025 / official mid-year population of 1,367,764", "cso_lfs cso_pop")
d("un65_2011", dict(A["share_65plus_un"])[2011], "%", "Share aged 65 and over, United Nations estimate carried by the World Bank, 2011", "wb")
d("scg_ratio", 100 * 123393 / OUT["off65_n"]["value"], "%", "Recipients of the Senior Citizens Grant (123,393) / people aged 65 and over in the official estimate", "hansard cso_pop")
cu = [float(r["index_jan2015_100"]) for r in read("cpi_monthly.csv") if r["section"] == "Water, electricity, gas and other fuels"]
d("cpi_util_same", float(len(cu)) if len(set(cu)) == 1 else float("nan"), "months", "Consecutive months, January 2024 to June 2026, in which the water, electricity, gas and fuels section of the price index reads 100.7", "cso_cpi")
d("imf_res31", A["imf_reserves"][2031] / 1000, "US$ bn", "IMF projection of net official reserves, end-2031", "imf26120")
d("imf_gap_net", OUT["imf_rev27"]["value"] - OUT["budget_wide27"]["value"] - OUT["imf_def_gap"]["value"], "TT$ bn", "IMF projection for 2027, less the budget on the Ministry's wider definition, less the usual gap between the IMF's definition and the Ministry's", "imf26120 hansard roe26 bs26")
d("imf_gap_gdp", 100 * OUT["imf_gap_net"]["value"] / 190.2, "% of GDP", "That gap / the IMF's GDP projection for 2027 (TT$190.2bn)", "imf26120 hansard roe26 bs26")
d("erev_fy27_usd", OUT["budget_wide27"]["value"] / FX, "US$ bn", "Energy revenue in the fiscal 2027 budget on the Ministry's wider definition, at TT$6.75", "hansard roe26 bs26")

d("erev_fy26_growth", pct(F["energy_revenue"][2026], F["energy_revenue"][2025]), "%", "Energy revenue, fiscal 2026 estimate (TT$17,103.5m) against fiscal 2025 (TT$16,445.1m)", "roe26")
d("part_fall", OUT["part_2014"]["value"] - OUT["part_2025"]["value"], "points", "Participation rate, 2014 less 2025", "cso_lfs")
for h in (1, 3, 5):
    d(f"weo_bias_{h}x", mean(x for x, y in err[h] if y != 2020), "points", f"Mean of (forecast less outturn) for growth {h} year(s) ahead, all April and October vintages from 2008, leaving out 2020", "weo_2025_04 imf26120")
d("queue_step", 1000.0, "US$ m a year", "Hidden demand assumed in the example", "cbtt_mpr26")

alc = {r["month"]: float(r["index_jan2015_100"]) for r in read("cpi_monthly.csv") if r["section"] == "Alcoholic beverages and tobacco"}
CP_ = {(r["section"], r["month"]): float(r["index_jan2015_100"]) for r in read("cpi_monthly.csv")}
for k, n in (("food", "Food and non-alcoholic beverages"), ("cloth", "Clothing and footwear")):
    d(f"cpi_{k}", pct(CP_[n, "2026-06"], CP_[n, "2025-06"]), "%", f"Consumer price index for {n[0].lower() + n[1:]}, June 2026 against June 2025", "cso_cpi")
d("alc_cpi", pct(alc["2025-11"], alc["2025-10"]), "%", "Consumer price index for alcoholic beverages and tobacco, November 2025 (158.2) against October 2025 (130.5)", "cso_cpi")

act = [r for r in read("activity_indices.csv") if r["measure"] == "CBTT activity index"]
mfg = [float(r["yoy_pct"]) for r in act if r["sector"] == "manufacturing"]
d("cbtt_mfg_avg", mean(mfg), "%", f"Mean year-on-year change in the Central Bank's manufacturing activity index over {len(mfg)} quarters, third quarter of 2024 to second quarter of 2026", "cbtt_dp26")
d("cbtt_q126", next(float(r["yoy_pct"]) for r in act if r["sector"] == "total" and r["quarter"] == "2026Q1"), "%", "Central Bank activity index, all sectors, first quarter of 2026, year on year", "cbtt_dp26")

# manufacturing alone: GDP takes oil, gas, petrochemicals, electricity and water from other data
NOT_MFG = {"Exploration and Production of Oil and Natural Gas", "Oil refining", "Natural gas refining", "Amonia", "Urea", "Methanol", "Electricity", "Water"}
mfg_lines = [k for k in leaf if k not in NOT_MFG]
assert len(mfg_lines) == len(leaf) - len(NOT_MFG)
mfg_w = sum(W[k] for k in mfg_lines)
def mfg_share(i, n):
    return 100 * sum(W[k] for k in mfg_lines if run[k][i] >= n) / mfg_w
END = QS.index("2026Q1")
d("rep_mfg_now", mfg_share(END, 2), "% of manufacturing weight", f"Weight of the {len(mfg_lines)} manufacturing industries (energy, electricity and water left out) whose year-on-year growth rate in the first quarter of 2026 equals the previous quarter's to within 0.005 percentage points / their total weight of {mfg_w:.1f}", "cso_idp")
d("rep5_mfg", mfg_share(END, 5), "% of manufacturing weight", "Weight of manufacturing industries that have repeated the same growth rate for five quarters or longer, first quarter of 2026 / weight of all 36 manufacturing industries (energy, electricity and water left out)", "cso_idp")
d("rep_mfg_1319", mean(mfg_share(i, 2) for i, q in enumerate(QS) if "2013Q2" <= q <= "2019Q4"), "% of manufacturing weight", "Weight of manufacturing industries whose growth rate equals the previous quarter's / weight of all 36 manufacturing industries, average of the quarters from the second of 2013 to the end of 2019", "cso_idp")
alcg = gy["Alcoholic drinks"]
same = [q for i, q in enumerate(QS) if alcg[i] is not None and round(alcg[i], 2) == 18.39]
d("alc_rate", round(alcg[QS.index("2025Q1")], 2), "%", "Year-on-year growth recorded for alcoholic drinks in each quarter from " + same[0] + " to " + same[-1], "cso_idp")
d("alc_rate_n", float(len(same)), "quarters", "Number of consecutive quarters with that rate", "cso_idp")
d("alc_next", round(alcg[QS.index("2025Q2")], 2), "%", "Year-on-year growth recorded for alcoholic drinks in the second quarter of 2025", "cso_idp")

# what a 25% dearer dollar costs at once
d("move25_debt", .25 * 41095.5 / 1000, "TT$ bn", "25% of external public debt of TT$41,095.5m", "roe26")
d("move25_debt_gdp", 100 * OUT["move25_debt"]["value"] * 1000 / FYGDP[2026], "% of GDP", "25% of external public debt / fiscal 2026 GDP (TT$179,597.1m)", "roe26")
d("move25_imports", .25 * A["imports_gs"][2025] * FX / 1000, "TT$ bn", "25% of 2025 imports of goods and services (US$9,597m) at TT$6.75", "wb")

# ================================================================ 11. the same numbers worked out other ways
import itertools
from statistics import median
d("fx_buy_2025", buy[2025], "US$ m", "US$ sold to banks by the public in 2025", "cbtt_mpr26")
d("fx_sell_2025", sell[2025], "US$ m", "US$ sold to the public by authorised dealers in 2025", "cbtt_mpr26")
d("fx_buy_2023", buy[2023], "US$ m", "US$ sold to banks by the public in 2023", "cbtt_mpr26")
d("phi_crit", 100 * (1 - ENSHARE) * .3 / ENSHARE, "%", "(1 - energy companies' share of supply) x response of other sellers / energy companies' share = 0.386 x 0.3 / 0.614: the fixed share of local bills above which total supply falls when the dollar gets dearer", "cbar25")
def dearer(eps, up=1.25, fixed=.4, sig=.3):
    """US$ bn that the public's shortfall would have been smaller over 2016 to 2025 had the dollar cost more throughout."""
    return sum(sell[y] * (1 - up ** -eps) + buy[y] * (ENSHARE * (fixed / up + 1 - fixed) + (1 - ENSHARE) * up ** sig - 1) for y in TEN) / 1000


for k, v, t in (("mid", .8, "0.8%, as in the simulation"), ("lo", .25, "0.25%, the IMF's response of imports"), ("hi", 1, "1%")):
    d(f"since16_{k}", dearer(v), "US$ bn", f"Sum over 2016 to 2025 of the fall in the gap between dollars sold to and bought from the public had a dollar cost 25% more, with buyers cutting back by {t} for each 1%, 40% of energy companies' local bills fixed in TT dollars and other sellers bringing 0.3% more", "cbtt_mpr26 cbtt_mpr21 cbar25" + (" ebalite" if k == "lo" else ""))
d("cbtt_ten", sum(cb[y] for y in TEN) / 1000, "US$ bn", "US$ sold by the Central Bank to dealers, 2016 to 2025", "cbtt_mpr26 cbtt_mpr21")
d("fx_sales_yoy", pct(sell[2025], sell[2024]), "%", "US$ sold to the public by authorised dealers, 2025 against 2024", "cbtt_mpr26")
d("moodys_room", 4.0 - 3.5, "US$ bn", "Reserves as Moody's counts them in October 2026 (US$4.0bn) less the level it names as pressure on its rating (US$3.5bn)", "moodys_dec roe26")
d("ext_avg", mean(f["external"] for f in flow), "US$ m a year", "Government net external financing, including fund withdrawals, average of fiscal 2021 to 2026, at TT$6.75", "roe26")
d("cpi_util", cu[-1], "Jan 2015 = 100", "Water, electricity, gas and fuels section of the retail price index, June 2026", "cso_cpi")
d("imf_erev25", float(IM[2025]["imf_energy_revenue_ttm"]) / 1000, "TT$ bn", "Energy revenue in fiscal 2025 on the IMF's wider definition", "imf26120")
d("weo_sets", float(len(V)), "sets", "April and October forecasts read, April 2008 to April 2025; October 2011 was not available", "weo_2025_04")
eog = lambda y, ms: gas("eog_production", y, ms)
d("gas_ex_eog", pct(gas("production", 2026, H1) - eog(2026, H1), gas("production", 2025, H1) - eog(2025, H1)), "%", "Gas output of every company except EOG, January-June 2026 against January-June 2025, Table 3A", "meei")
for u_ in ("lng", "ammonia"):
    d(f"use_{u_}_yoy", pct(gas(u_, 2026, H1), gas(u_, 2025, H1)), "%", f"Gas used for {u_}, January-June 2026 against January-June 2025, Table 3B", "meei")
own = fund
d("und_own_fund", -(und + own) / 1000, "US$ bn", "The underlying loss of reserves over fiscal 2021 to 2026 if withdrawals from the Heritage and Stabilisation Fund are counted as the country's own money and not as outside money", "cbtt_eb24 cbtt_dp26 roe26")
d("und26_own_fund", flow[-1]["underlying"] + F["hsf_withdrawal"][2026] / FX, "US$ m", "The underlying flow in fiscal 2026 on the same basis: the published flow plus the withdrawal from the fund", "cbtt_dp26 roe26")

LX = {y: math.log(XF[y]) for y in Y}; LB = {y: math.log(BANK[y]) for y in Y}; LT = {y: math.log(TAXD[y]) for y in Y}
SITC = defaultdict(float)                      # customs data by quarter, so these fiscal years are exact
for r in read("exports_sitc.csv"):
    if r["section"][0] in "35" and r["ttd"]:
        q = r["quarter"]; SITC[int(q[:4]) + (q[-1] == "4")] += float(r["ttd"])
LS, L2 = {y: math.log(SITC[y]) for y in Y}, {y: math.log((XF[y] + (.25 * X[y - 2] + .75 * X[y - 1])) / 2) for y in Y}


def others(L):
    """Other estimates of how a flow responds to exports."""
    fit_ = lambda ys, x=LX: ols([x[y] for y in ys], [L[y] for y in ys])["b"]
    z = [(LX[y] - mean(LX.values()), y - 2020, L[y] - mean(L.values())) for y in Y]     # the years 2015 to 2025 average 2020
    s11, s12, s22 = sum(a * a for a, _, _ in z), sum(a * t for a, t, _ in z), sum(t * t for _, t, _ in z)
    s1y, s2y = sum(a * c for a, _, c in z), sum(t * c for _, t, c in z)
    return [[fit_([k for k in Y if k != y]), f"fiscal {y} left out"] for y in Y] + [
        [ols([LX[y] - LX[y - 1] for y in Y[1:]], [L[y] - L[y - 1] for y in Y[1:]])["b"], "year-on-year changes"],
        [median((L[q] - L[p]) / (LX[q] - LX[p]) for p, q in itertools.combinations(Y, 2)), "median of all pairwise slopes"],
        [(s22 * s1y - s12 * s2y) / (s11 * s22 - s12 ** 2), "with a time trend"], [fit_(Y, LS), "fuel and chemical exports only, in TT dollars"], [fit_(Y, L2), "exports averaged over two years"]]


alt_fx = others(LB) + [[OUT["fx_elast_cal"]["value"], "calendar years"], [1 / ols([LB[y] for y in Y], [LX[y] for y in Y])["b"], "exports fitted to dollar sales, the upper limit"]]
alt_tax = others(LT)
share = lambda a, z: -100 * sum(NEO[y] for y in range(a, z + 1)) / sum(CA[y] for y in range(a, z + 1))
alt_neo = [[share(a, 2025), f"{a} to 2025"] for a in range(2012, 2022)] + [[share(2011, z), f"2011 to {z}"] for z in range(2016, 2025)]
alt_neo.append([100 * (OUT["pre11_other"]["value"] + OUT["neo_sum"]["value"]) / (OUT["pre11_ca"]["value"] + OUT["ca_sum"]["value"]), "2005 to 2025, with the estimated outflows of 2005–10"])
loans, sdr = sum(f["external"] for f in flow) - own, SDR[2021]
alt_und = [[-(und + s) / 1000, t] for s, t in ((sdr, "IMF allocation counted as own money"), (own, "fund withdrawals counted as own money"), (own + sdr, "both counted as own money"),
           (.25 * loans, "a quarter of foreign loans spent abroad"), (.5 * loans, "half of foreign loans spent abroad"), (.5 * loans + own + sdr, "all of these together"))]
def breakeven(rows):
    q = ols([f["energy_rev"] for f in rows], [f["underlying"] for f in rows]); return -q["a"] / q["b"] / 1000
pw = median((q["underlying"] - p["underlying"]) / (q["energy_rev"] - p["energy_rev"]) for p, q in itertools.combinations(flow, 2))
alt_be = [[breakeven([g for g in flow if g is not f]), f"fiscal {f['fy']} left out"] for f in flow] + [[-median(f["underlying"] - pw * f["energy_rev"] for f in flow) / pw / 1000, "median of all pairwise slopes"],
          [breakeven([dict(f, underlying=f["underlying"] + F["hsf_withdrawal"][f["fy"]] / FX) for f in flow]), "fund withdrawals counted as own money"], [breakeven([dict(f, underlying=f["underlying"] + f["sdr"]) for f in flow]), "IMF allocation counted as own money"]]
def ageing(y0, y1, w=.5):
    a, z = sum(pa(k, y0) for k in B), sum(pa(k, y1) for k in B)
    mix = sum((pa(k, y1) / z - pa(k, y0) / a) * ((1 - w) * ra(k, y0) + w * ra(k, y1)) for k in B)
    return 100 * mix / sum(pa(k, y1) / z * ra(k, y1) - pa(k, y0) / a * ra(k, y0) for k in B)
alt_age = [[ageing(2014, 2025, 0), "participation rates of 2014"], [ageing(2014, 2025, 1), "participation rates of 2025"]] + [[ageing(y, 2025), f"{y} to 2025"] for y in range(2012, 2020) if y != 2014] + [[ageing(2014, y), f"2014 to {y}"] for y in (2019, 2021, 2022, 2023, 2024)]
assert abs(ageing(2014, 2025) - OUT["part_ageing_share"]["value"]) < 1e-9
MD = json.load(open(os.path.join(DATA, "model_defaults.json")))
# the IMF's own test of the currency, and its trade responses used to price a dollar
FA = {r["key"]: float(r["value"]) for r in read("facts.csv")}
reer = lambda ca: (ca - FA["imf_ca_cycle"] - FA["imf_ca_norm"]) / FA["imf_ca_eta"]
d("reer_new", reer(FA["imf_ca25_later"]), "%", "The IMF's formula on the later figure for the 2025 surplus: (4.8 - 0.3 - 3.9) / -0.3. Below zero means the currency is too cheap", "imf26120")
d("reer_untraced", reer(FA["imf_ca25_later"] + FA["imf_neo25"]), "%", "The same with errors and omissions counted as imports: (4.8 - 2.2 - 0.3 - 3.9) / -0.3", "imf26120")
GU = A["gdp_usd"]; EX = A["bop_energy_exports"][2025]
d("eba_eta", mean(FA["eba_x"] * X[y] / GU[y] - FA["eba_m"] * A["imports_gs"][y] / GU[y] for y in Y), "% of GDP for 1%", "Response of exports (-0.46) x exports / GDP less response of imports (0.25) x imports / GDP, average of 2015 to 2025", "ebalite wb")
d("energy_x_share", 100 * EX / X[2025], "%", "Energy exports / exports of goods and services, 2025", "roe26 wb")
def imf_price(exports):
    """TT$ price at which extra exports and fewer imports replace what the public bought in 2025 beyond what it sold."""
    lo, hi = 1.0, 9.0
    for _ in range(200):
        p = (lo + hi) / 2
        got = exports * (p ** -FA["eba_x"] - 1) + A["imports_gs"][2025] * (1 - p ** -FA["eba_m"])
        lo, hi = (lo, p) if got > sell[2025] - buy[2025] else (p, hi)
    return FA["rate_now"] * p
d("fx_imf_all", imf_price(X[2025]), "TT$ per US$", "Price at which exports x (r^0.46 - 1) + imports x (1 - r^-0.25) equals the 2025 gap of US$1,432m between dollars sold to and bought from the public; r is the price of a dollar relative to today's", "ebalite wb cbtt_mpr26")
d("fx_imf_fixed", imf_price(X[2025] - EX), "TT$ per US$", "The same with energy exports of US$8,528m held fixed", "ebalite wb roe26 cbtt_mpr26")
bench_all = [v for v, _ in MD["bench_alternatives"]] + [OUT["fx_imf_all"]["value"], OUT["fx_imf_fixed"]["value"]]
d("und_alt_lo", min(v for v, _ in alt_und), "US$ bn", "Smallest loss before outside money among the other ways of counting tried", "cbtt_eb24 cbtt_dp25 cbtt_dp26 roe26")
d("risk_alt_lo", min(v for v, _ in MD["alternatives"]), "%", "Lowest simulated risk among the settings tried, everything held", "cbtt_dp26 hansard roe26")
d("risk_alt_hi", max(v for v, _ in MD["alternatives"]), "%", "Highest simulated risk among the settings tried, everything held", "cbtt_dp26 hansard roe26")
d("bench_alt_lo", min(bench_all), "TT$ per US$", "Lowest clearing price among the other settings and methods tried (js/models.js and the IMF's trade responses)", "ebalite wb cbtt_mpr26")
d("bench_alt_hi", max(bench_all), "TT$ per US$", "Highest clearing price among the other settings and methods tried (js/models.js and the IMF's trade responses)", "cbtt_mpr26")
d("tob_air_fall", pct(FA["tob_air25"], FA["tob_air19"]), "%", "International air arrivals to Tobago, 2025 against 2019", "roe26 roe23")
d("tri_air_fall", pct(FA["tri_air25"], FA["tri_air19"]), "%", "International air arrivals to Trinidad, 2025 against 2019", "roe26 roe23")
d("tob_air_5m", pct(FA["tob_air_5m26"], FA["tob_air_5m25"]), "%", "International air arrivals to Tobago, January-May 2026 against January-May 2025", "roe26")
d("fx_alt_lo", 10 * min(v for v, _ in alt_fx), "%", "Lowest response of dollars sold to banks to a 10% rise in exports among the other samples and methods tried", "cbar cbar25 cbtt_mpr26 cbtt_mpr21 wb cso_trade")
d("fx_alt_hi", 10 * max(v for v, _ in alt_fx), "%", "Highest response of dollars sold to banks to a 10% rise in exports among the other samples and methods tried", "cbar cbar25 cbtt_mpr26 cbtt_mpr21 wb cso_trade")
d("tax_alt_lo", 10 * min(v for v, _ in alt_tax), "%", "Lowest response of energy tax paid in dollars to a 10% rise in exports among the other samples and methods tried", "cbar cbar25 wb cso_trade")
d("tax_alt_hi", 10 * max(v for v, _ in alt_tax), "%", "Highest response of energy tax paid in dollars to a 10% rise in exports among the other samples and methods tried", "cbar cbar25 wb cso_trade")
robust = [
    {"n": "Dollars sold to banks per 10% rise in exports", "u": "%", "lo": 0, "hi": 32, "p": 1, "base": 10 * OUT["fx_elast"]["value"], "fail": 10, "t": "one for one", "alts": [[10 * v, t] for v, t in alt_fx]},
    {"n": "Tax paid in dollars per 10% rise in exports", "u": "%", "lo": 0, "hi": 32, "p": 1, "base": 10 * OUT["tax_elast"]["value"], "fail": 10, "t": "one for one", "alts": [[10 * v, t] for v, t in alt_tax]},
    {"n": "Price of a dollar that would clear the market", "u": "TT$", "lo": 5, "hi": 25, "p": 2, "base": MD["bench_rate"]["value"], "fail": FA["rate_now"], "t": "today's price",
     "alts": MD["bench_alternatives"] + [[OUT["fx_imf_all"]["value"], "IMF trade responses"], [OUT["fx_imf_fixed"]["value"], "IMF trade responses, energy exports fixed"]]},
    {"n": "Share of surplus since 2011 that is untraced", "u": "%", "lo": 0, "hi": 110, "p": 0, "base": OUT["neo_share"]["value"], "fail": 0, "t": "errors cancel out", "alts": alt_neo},
    {"n": "Reserves lost before outside money, 2020–26", "u": "US$ bn", "lo": 0, "hi": 7, "p": 1, "base": OUT["und_sum"]["value"], "fail": 0, "t": "no loss", "alts": alt_und},
    {"n": "Yearly energy revenue that would stop the loss", "u": "US$ bn", "lo": 0, "hi": 7, "p": 1, "base": OUT["und_breakeven"]["value"], "fail": OUT["erev_fy26_usd"]["value"], "t": "fiscal 2026 level", "alts": alt_be},
    {"n": "Fall in participation explained by ageing", "u": "%", "lo": 0, "hi": 110, "p": 0, "base": OUT["part_ageing_share"]["value"], "fail": 50, "t": "half", "alts": alt_age},
    {"n": "Simulated chance of thin reserves if all is held", "u": "%", "lo": 0, "hi": 110, "p": 0, "base": MD["sim_hold_risk"]["value"], "fail": 10, "t": "one in ten", "alts": MD["alternatives"]},
]

# ================================================================ write
json.dump(OUT, open(os.path.join(DATA, "derived.json"), "w"), indent=1)
months = sorted(G["production"])
USES = ["lng", "ammonia", "methanol", "power", "steel", "refinery"]
plant_rows = {}
for n in ("LNG Train 1", "LNG Train 2", "LNG Train 3", "LNG Train 4", "Atlas", "Titan", "CMC", "TTMC II", "Methanol IV", "M5000", "CGCL", "Yara", "Tringen I", "Tringen II", "Nutrien 1-4", "Point Lisas Nitrogen", "Caribbean Nitrogen", "Nitrogen 2000", "AUM ammonia"):
    ms = [m for m in months if m >= "2016"]
    v = [round(PLANT[n].get(m, 0)) for m in ms]; plant_rows[n] = v
ppi = []
NAMES = {"electronic items)": "Electrical and electronic goods", "construction": "Other construction materials", "processors of fruits and vegetables": "Fruit and vegetable processors",
         "Spinnning, weaving and knitting mills": "Spinning, weaving and knitting", "Vegetable oils, animal fats and fats": "Vegetable oils and fats", "Pharmaceuticals and other products": "Pharmaceuticals",
         "All other miscellaneous food processors": "Other food", "Ice cream,milk and milk products": "Milk products", "Meat, poultry and fish processors": "Meat, poultry and fish"}
for k, s in pleaf.items():
    k0 = k; k = NAMES.get(k, k)
    v = list(s.values()); ppi.append([k, PW[k0], [1 if i and abs(v[i] - v[i - 1]) > 1e-9 else 0 for i in range(len(v))]])
CPI = defaultdict(list)
for r in read("cpi_monthly.csv"):
    CPI[r["section"]].append([r["month"], float(r["index_jan2015_100"])])
# The bulletins report LNG Trains 2 and 3 as one figure from October 2024 (note 2 to Table 5E), so they are one row throughout.
merged = {}
for k, v in plant_rows.items():
    if k == "LNG Train 2":
        merged["LNG Trains 2 and 3"] = [a + b for a, b in zip(v, plant_rows["LNG Train 3"])]
    elif k != "LNG Train 3":
        merged[k] = v
IDP_NAMES = {"Glass and palstic products for construction": "Glass and plastic products for construction", "Amonia": "Ammonia", "Vegetable oils, animal fats/fats": "Vegetable oils and animal fats",
             "Dairy Products": "Dairy products", "Exploration and Production of Oil and Natural Gas": "Oil and gas production", "Miscellaneous": "Other food", "All other": "Other manufacturing",
             "Pharmaceuticals, cosmetics and other household chemicals": "Pharmaceuticals, cosmetics, household chemicals", "Sawmills and other wooden building materials": "Sawmills and wooden building materials"}  # spelling and length, for display
js = {
    "pop": {y: round(offT[y]) for y in offT},
    "v": {k: round(x["value"], 5) for k, x in OUT.items()} | {r["key"]: float(r["value"]) for r in read("facts.csv")},
    "neighbour": {c: {k: [[y, v[k]] for y, v in sorted(NB[c].items()) if k in v] for k in ("reserves_usm", "lcu_per_usd", "gdp_real_2015usm")} for c in ("JAM", "TTO")},
    "lfs65": [[int(r["year"]), float(r["population_15plus"])] for r in read("labour_force_age.csv") if r["age"] == "65+"],
    "gas": {"months": months, "production": [G["production"][m] for m in months], "use": {u_: [round(G[u_].get(m, 0), 1) for m in months] for u_ in USES}, "total": [G["total_use"][m] for m in months]},
    "plants": {"months": [m for m in months if m >= "2016"], "rows": merged},
    "annual": {k: [[y, v] for y, v in sorted(A[k].items())] for k in ("reserves_total", "current_account", "net_errors_omissions", "exports_gs", "imports_gs", "gdp_real_2015usd", "exchange_rate", "fx_purchases_public", "fx_sales_public", "fx_cbtt_sales", "share_65plus_un", "birth_rate", "death_rate", "imf_reserves", "imf_import_cover", "imf_govt_deposits_fincorps", "imf_govt_deposits_cbtt", "gdp_const", "gdp_const_fbt", "mof_public_debt_pct", "mof_debt_service")},
    "bop": {k[4:]: [[y, v] for y, v in sorted(A[k].items())] for k in A if k.startswith("bop_")},
    "fiscal": {k: [[y, v] for y, v in sorted(s.items())] for k, s in F.items()},
    "flow": flow, "fit": b,
    "routes": [[y, round(XF[y], 1), TAXD[y], BANK[y], DEAL[y]] for y in Y],
    "gap": [[int(r["year"]), float(r["current_account_usm"]), -float(r["other_private_capital_usm"]), 0] for r in OLD] + [[y, ca[y], -neo[y], 1] for y in range(2011, 2026)],
    "reserves_m": [[m, v] for m, v in sorted(Rm.items())], "reserves_q": [[q, v] for q, v in sorted(Rq.items())],
    "prices": {k: {"name": n, "q2_25": CP[n, "2025Q2"], "q2_26": CP[n, "2026Q2"]} for k, n in PRICE.items()},
    "idp": {"q": QS[4:], "rows": [[IDP_NAMES.get(k, k), W[k], [None if g is None else round(g, 2) for g in gy[k][4:]], run[k][4:]] for k in leaf], "rep": [round(x, 2) for x in rep[4:]], "rep5": [round(x, 2) for x in rep5[4:]]},
    "ppi": {"q": list(next(iter(PP.values()))), "rows": ppi},
    "fbt": {"q": qq, "actual": [round(v, 2) for v in yv], "fit": [round(v, 2) for v in fit], "gdp": [round(GQ[TOT][q], 2) for q in qq], "deflator": [[y, round(v, 2)] for y, v in defl.items()]},
    "qgrowth": [[q, round(a, 3), round(c, 3)] for q, (a, c) in qg.items()],
    "ages": {"bands": AGES, "official": {str(y): [round(POP[y][a]) for a in AGES] for y in (2011, 2025)}, "lfs_bands": B, "lfs": {str(y): [pa(a, y) for a in B] for y in (2014, 2025)},
             "share_official": [[y, round(100 * off65[y] / offT[y], 4)] for y in sorted(POP)], "share_un": [[y, v] for y, v in sorted(A["share_65plus_un"].items()) if y >= 2005]},
    "cohorts": coh, "jobs": [[y, T[y]["with_jobs"], round(u(y), 2), round(pr(y), 2)] for y in sorted(T)],
    "weo": {v: [[y, g_[0]] for y, g_ in sorted(s.items()) if y >= int(v[:4]) - 1] for v, s in sorted(V.items())}, "outturn": sorted(ACT.items()),
    "weo_bias": {str(h): round(mean(x for x, _ in err[h]), 3) for h in sorted(err)},
    "projects": [[r["project"], r["operator"], r["official_first_gas"], float(r["peak_mmscfd"])] for r in PR],
    "cpi": {k: CPI[k] for k in CPI},
    "activity": [[r["measure"], r["sector"], r["quarter"], float(r["yoy_pct"])] for r in read("activity_indices.csv")],
    "deposits": [[r["size"], int(r["accounts"]), int(r["usd"])] for r in dep],
    "robust": [dict(r, base=round(r["base"], 4), fail=round(r["fail"], 4), alts=[[round(v, 4), t] for v, t in sorted(r["alts"])]) for r in robust],
    "births": {str(y): round(births[y]) for y in births}, "deaths": {str(y): round(deaths[y]) for y in deaths},
}
with open(os.path.join(HERE, "..", "js", "data.js"), "w") as f:
    f.write("// Written by analysis/compute.py from the files in data/. Do not edit by hand.\nwindow.TT = {\n")
    f.write(",\n".join(f"{json.dumps(k)}: {json.dumps(v, separators=(',', ':'))}" for k, v in js.items()))
    f.write("\n};\n")
if __name__ == "__main__":
    print(len(OUT), "derived figures")
