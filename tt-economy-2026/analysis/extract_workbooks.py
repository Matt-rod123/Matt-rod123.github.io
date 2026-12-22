"""Turn the official Excel workbooks into the tidy CSV files in ../data.

Usage:  python3 -I extract_workbooks.py RAW_DIR OUT_DIR

RAW_DIR must hold the Excel files listed in data/raw_files.csv, saved under the names
given there: energy/2016.xlsx ... energy/2026.xlsx for the Ministry of Energy bulletins
and cso/*.xlsx for the Central Statistical Office.

Nothing here changes a published number. The only edits are plant names, which the
ministry spells differently from year to year.
"""
import csv, multiprocessing, os, sys, warnings
import openpyxl

warnings.filterwarnings("ignore")
RAW, OUT = sys.argv[1], sys.argv[2]
os.makedirs(OUT, exist_ok=True)


def rows(path, sheet=0):
    wb = openpyxl.load_workbook(path, data_only=True, read_only=True)
    ws = wb.worksheets[sheet] if isinstance(sheet, int) else wb[sheet]
    return [list(r) for r in ws.iter_rows(values_only=True)]


def num(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def write(name, header, data):
    with open(os.path.join(OUT, name), "w", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(data)
    print(f"{name:28s} {len(data):6d} rows")


def rnd(x, n=4):
    return "" if x is None else round(float(x), n)


# ---------------------------------------------------------------- energy
CANON = {
    "YARA": "Yara", "TRINGEN I": "Tringen I", "TRINGEN II": "Tringen II",
    "PCS (01,02,03,04)": "Nutrien 1-4", "NUTRIEN (1,2,3,4)": "Nutrien 1-4",
    "PLNL": "Point Lisas Nitrogen", "CNC": "Caribbean Nitrogen", "N2000": "Nitrogen 2000",
    "AUM-NH3": "AUM ammonia", "TTMC I": "TTMC I", "CMC": "CMC", "TTMC II": "TTMC II",
    "MIV": "Methanol IV", "TITAN": "Titan", "ATLAS": "Atlas", "M5000": "M5000", "CGCL": "CGCL",
    "TRAIN 1": "LNG Train 1", "TRAIN 2": "LNG Train 2", "TRAIN 3": "LNG Train 3", "TRAIN 4": "LNG Train 4",
}
USES = {
    "Power Generation": "power", "Ammonia Manufacture": "ammonia", "Methanol Manufacture": "methanol",
    "Refinery": "refinery", "Iron & Steel Manufacture": "steel", "Cement Manufacture": "cement",
    "Ammonia Derivatives": "ammonia_derivatives", "Gas Processing": "gas_processing",
    "Gas to Liquids": "gas_to_liquids", "Small Consumers": "small_consumers",
    'NGC 4" Sales to bpTT': "sales_to_bptt", "LNG": "lng", "TOTAL": "total_use",
}
# 2014 comes from the PDF bulletin (Tables 3A and 3B); it is typed in here because it is not a workbook.
Y2014 = {
    "production": [3998, 4403, 4362, 3979, 3977, 3912, 4143, 4097, 4125, 3893, 3885, 4074],
    "power": [298, 306, 300, 308, 303, 306, 308, 304, 300, 302, 289, 290],
    "ammonia": [597, 608, 560, 556, 579, 564, 519, 531, 529, 487, 496, 545],
    "methanol": [533, 549, 597, 549, 559, 505, 503, 526, 516, 582, 465, 504],
    "refinery": [64, 41, 44, 56, 60, 62, 64, 46, 50, 52, 61, 61],
    "steel": [113, 126, 124, 102, 104, 90, 98, 108, 105, 102, 97, 104],
    "cement": [12, 10, 10, 13, 14, 13, 14, 13, 14, 12, 13, 11],
    "ammonia_derivatives": [24, 26, 23, 27, 15, 12, 20, 20, 17, 8, 8, 21],
    "gas_processing": [27, 27, 27, 28, 28, 27, 26, 27, 26, 24, 24, 25],
    "small_consumers": [11, 11, 9, 10, 10, 9, 10, 10, 9, 10, 9, 10],
    "lng": [2005, 2385, 2355, 2024, 2021, 2059, 2310, 2207, 2266, 2022, 2223, 2280],
    "total_use": [3685, 4089, 4050, 3672, 3694, 3647, 3871, 3793, 3831, 3601, 3684, 3849],
}


def first_label(r):
    for i, x in enumerate(r):
        if isinstance(x, str) and x.strip():
            return x.strip(), i
    return None, None


LAST = {2026: 6}


def one_year(y):
    """Gas balance and plant output for one year. Each workbook is opened once."""
    wb = openpyxl.load_workbook(f"{RAW}/energy/{y}.xlsx", data_only=True, read_only=True)
    names, months = wb.sheetnames, LAST.get(y, 12)
    sheet_rows = lambda s: [list(r) for r in wb[s].iter_rows(values_only=True)]
    gas, plants, mode = [], [], None
    for r in sheet_rows("3A,3B"):
        t = " ".join(str(x) for x in r if isinstance(x, str)).upper()
        if "TABLE 3A" in t and "NOTE" not in t:
            mode = "p"; continue
        if "TABLE 3B" in t and "NOTE" not in t:
            mode = "u"; continue
        lab, i = first_label(r)
        if not mode or not lab:
            continue
        v = r[i + 1:i + 13]
        if sum(num(x) for x in v) < 3:
            continue
        key = {"TOTAL": "production", "EOG": "eog_production"}.get(lab.strip().upper()) if mode == "p" else USES.get(lab)
        if key:
            gas += [["%d-%02d" % (y, m + 1), key, rnd(v[m], 3)] for m in range(months) if num(v[m])]
    for sh, prod in (("5B", "ammonia"), ("5D", "methanol"), ("5E", "lng")):
        sheet = sh if sh in names else [n for n in names if n.replace(" ", "").startswith(sh)][0]
        on = False
        for r in sheet_rows(sheet):
            t = " ".join(str(x) for x in r if isinstance(x, str)).upper().strip()
            if prod == "lng":
                if "TABLE" in t and "(II)" in t:
                    on = False; continue
                if "TABLE" in t and "(I)" in t:
                    on = True; continue
            else:
                if t.startswith("PRODUCTION"):
                    on = True; continue
                if t.startswith("EXPORT"):
                    on = False; continue
            lab, i = first_label(r)
            if not on or not lab or lab.upper() not in CANON:
                continue
            v = r[i + 1:i + 13]
            for m in range(months):
                plants.append(["%d-%02d" % (y, m + 1), prod, CANON[lab.upper()], rnd(v[m], 1) if num(v[m]) else 0])
    return gas, plants


gas = [["2014-%02d" % (m + 1), k, v[m]] for k, v in Y2014.items() for m in range(12)]
plants = []
with multiprocessing.Pool() as pool:
    for g, p in pool.map(one_year, range(2016, 2027), chunksize=1):
        gas += g
        plants += p
write("gas_monthly.csv", ["month", "series", "mmscfd"], gas)
write("plants_monthly.csv", ["month", "product", "plant", "output"], plants)

# ---------------------------------------------------------------- national accounts
def gdp_table(path):
    R = rows(path); q = [h for h in R[3][2:] if h]; out = []
    for r in R[5:]:
        if r[0] and num(r[2]):
            out.append((str(r[0]).strip(), str(r[1] or "").strip(), dict(zip(q, r[2:2 + len(q)]))))
    return q, out


qk, K = gdp_table(f"{RAW}/cso/qgdp_const.xlsx")
qc, C = gdp_table(f"{RAW}/cso/qgdp_curr.xlsx")
Cd = {n: d for n, _, d in C}
write("gdp_quarterly.csv", ["quarter", "industry", "isic", "constant_2012_ttm", "current_ttm"],
      [[q.replace("-", "Q"), n, i, rnd(d[q], 3), rnd(Cd.get(n, {}).get(q), 3)] for n, i, d in K for q in qk])

# ---------------------------------------------------------------- CSO survey indices
def blocks(path, header_row, last_year=2026):
    R = rows(path); h = R[header_row]
    seq = [(c, str(h[c]).strip().lower()) for c in range(2, len(h)) if h[c]]
    bl, cur = [], []
    for c, t in seq:
        if t.startswith("1st") and cur:
            bl.append(cur); cur = []
        cur.append((c, t))
    bl.append(cur)
    y0 = last_year - len(bl) + 1
    return R, {c: (y0 + i, t[0]) for i, b in enumerate(bl) for c, t in b if "avg" not in t}


def index_table(path, header_row, start=2012):
    R, lab = blocks(path, header_row); out = []; seen = {}
    for r in R[header_row + 1:]:
        if not r[0]:
            continue
        name = " ".join(str(r[0]).split())
        vals = [(lab[c], r[c]) for c in lab if c < len(r) and num(r[c])]
        if len(vals) < 20:
            continue
        seen[name] = seen.get(name, 0) + 1
        if seen[name] > 1:
            name += f" ({seen[name]})"
        out += [[f"{y}Q{q}", name, r[1], round(float(v), 6)] for (y, q), v in vals if y >= start]
    return out


write("production_index.csv", ["quarter", "industry", "weight", "index_1995_100"], index_table(f"{RAW}/cso/idp.xlsx", 5))
write("hours_index.csv", ["quarter", "industry", "weight", "index_1995_100"], index_table(f"{RAW}/cso/ihours.xlsx", 5))
write("producer_prices.csv", ["quarter", "line", "weight", "index_oct1978_100"], index_table(f"{RAW}/cso/ppi.xlsx", 5, 2000))

# ---------------------------------------------------------------- population by age
R = rows(f"{RAW}/cso/pop_age.xlsx")
yc = [(c, int(str(v)[:4])) for c, v in enumerate(R[1]) if c and v]
write("population_age.csv", ["year", "age", "persons"],
      [[y, str(r[0]).strip(), round(float(r[c + 2]), 3)] for r in R[3:21] if r[0] for c, y in yc if num(r[c + 2])])

# ---------------------------------------------------------------- consumer prices, monthly from Jan 2024
R = rows(f"{RAW}/cso/cpi_jun26.xlsx")
SECT = ["All items", "Food and non-alcoholic beverages", "Alcoholic beverages and tobacco", "Clothing and footwear",
        "Housing and utilities", "Home-ownership", "Rent", "Water, electricity, gas and other fuels",
        "Furnishings", "Health", "Transport", "Communication", "Recreation and culture", "Education",
        "Hotels, cafes and restaurants", "Miscellaneous"]
MON = {m: i + 1 for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July", "August",
                                       "September", "October", "November", "December"])}
out, y = [], None
for r in R:
    if r[0] and str(r[0]).strip().isdigit():
        y = int(str(r[0]).strip())
    if y and isinstance(r[1], str) and r[1].strip() in MON:
        for s, v in zip(SECT, r[2:18]):
            if num(v):
                out.append(["%d-%02d" % (y, MON[r[1].strip()]), s, rnd(v, 3)])
write("cpi_monthly.csv", ["month", "section", "index_jan2015_100"], out)

# ---------------------------------------------------------------- merchandise trade by SITC section
def sitc(sheet, start):
    R = rows(f"{RAW}/cso/sitc_qd.xlsx", sheet); y, cols, out = None, [], []
    for c in range(3, len(R[5])):
        if c < len(R[4]) and R[4][c]:
            y = int(str(R[4][c]).strip())
        if R[5][c]:
            cols.append((c, y, str(R[5][c])[0]))
    for r in R[6:]:
        for j in (0, 1):
            if r[j] and ":" in str(r[j]) and (j == 0 or str(r[j]).startswith("11:")):
                out += [[f"{y}Q{q}", str(r[j]).strip(), rnd(r[c], 1)] for c, y, q in cols
                        if c < len(r) and num(r[c]) and y >= start]
    return out


write("exports_sitc.csv", ["quarter", "section", "ttd"], sitc("Exp 2007-2024", 2012) + sitc("exp 25-26", 2012))

# ---------------------------------------------------------------- labour force survey by age (both sexes)
R = rows(f"{RAW}/cso/lf_annual.xlsx", "AGE B")
band, out = None, []
for r in R:
    if r[0] and str(r[0]).strip() not in ("`", ""):
        band = " ".join(str(r[0]).split())
    if str(r[1]).strip().isdigit() and num(r[2]) and band and (band[0].isdigit() or band.startswith("Total")):
        # the bulletin prints hundreds of persons
        out.append([band.replace(" - ", "-"), int(r[1])] + [int(x * 100) if num(x) else 0 for x in r[2:6]])
write("labour_force_age.csv", ["age", "year", "population_15plus", "labour_force", "with_jobs", "unemployed"], out)
