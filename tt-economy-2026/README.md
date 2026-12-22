# Holding still

An interactive study of the economy of Trinidad and Tobago, dated 22 December 2026. The argument: gas output has fallen by two-fifths since 2014 while the price of a US dollar, of water and of electricity has hardly moved, so the loss has landed on the foreign reserves, the state's savings, unpaid bills between state companies and closed plants.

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
| `data/dollar_flows.csv` | Energy tax paid in dollars and dollars sold to banks, by fiscal year, from the Central Bank's annual reports |

## Known limits

Reserves data end in August 2026. The clearing price of the dollar runs from TT$8.12 to TT$23.03 across the settings tried, because nobody has measured how far buyers would cut back. The simulated risk of thin reserves runs from 14% to 69%. The relationship between energy revenue and reserves rests on six observations. External accounts from before 2011 are not strictly comparable with later ones. The page's own section "The case against this argument" lists the rest.
