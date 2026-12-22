# Holding still

An interactive study of the economy of Trinidad and Tobago, dated 22 December 2026. The argument: the country holds its main prices still, so the economy adjusts in quantities, and the energy boom of 2026 is the test.

Open `index.html` through any web server, for example `python3 -m http.server` in this folder. Nothing needs installing.

## Rebuild

```
node analysis/model_defaults.js      # simulated figures at the opening settings
python3 analysis/compute.py          # every calculated figure, with formula and source
python3 analysis/build_site.py       # fills the numbers into src/article.html
python3 analysis/check.py            # recomputes the main results with separate code
```

Only the Python standard library and Node are used. A number in the text that has no record in `data/` stops the build, and `check.py` exits with an error if anything disagrees.

`analysis/extract_workbooks.py` reads the official Excel files into `data/` and needs `openpyxl`. The workbooks themselves are not stored here; `data/raw_files.csv` has the address of each.

## Where things are

| Path | Holds |
| --- | --- |
| `src/article.html` | The text, with a reference in place of every number |
| `js/models.js` | The exchange-rate model and the gas-against-reserves simulation |
| `js/figures.js`, `js/charts.js` | The charts and the kit that draws them |
| `data/derived.json` | Calculated figures: value, unit, formula, source |
| `data/facts.csv` | Published figures quoted directly, with the place in the source |
| `data/sources.csv` | All sources |

## Known limits

Reserves data end in August 2026. The clearing price of the dollar runs from TT$8.12 to TT$15.03 across the settings tried. The relationship between energy revenue and reserves rests on six observations. The page's own section "The case against this argument" lists the rest.
