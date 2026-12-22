# Trinidad land forecast

An interactive map and model of where land in Trinidad may gain most over 5, 10 and 15 years from 22 December 2026, with an investment thesis on the same page.

Research only. Not investment, legal or valuation advice.

## Open it

The page loads data files, so it needs a web server:

```
cd trinidad-land
python3 -m http.server 8000
```

Then open http://localhost:8000. If GitHub Pages is on for this repository, the page appears at `/trinidad-land/` once this folder is on the published branch.

## What is where

| Path | Contents |
|---|---|
| `index.html`, `style.css`, `app.js`, `report.js` | The page. `index.html` is generated, so edit `model/index.src.html` instead |
| `engine.js` | The forecast engine, shared by the page and the tests |
| `data/cells.csv` | 13,220 buildable cells, 500 m each |
| `data/evidence.json` | The 177 dated prices used, each with its source link |
| `data/meta.json`, `data/backtest.json` | Areas, projects, default assumptions and test results |
| `model/` | Scripts and inputs that rebuild everything in `data/` |
| `model/features/` | Record of how satellite, road, flood and census data became the input tables. These need large public downloads and do not run from this folder |

## Rebuild

Needs Python 3 with pandas, numpy, scipy, geopandas and pyarrow, plus Node.

```
cd model
python3 build_model.py      # values, drivers, projects -> data/
python3 hindcast.py         # forecasts made from past dates
python3 drivers.py          # effect of each driver
python3 robust.py           # the same with districts dropped
python3 export_report.py    # test results -> data/backtest.json
node bake.js                # writes the figures into index.html
node engine.test.js         # engine checks
node ui.test.js             # browser checks, needs Playwright and a server; pass the page address
```

## Known limits

- Trinidad has no public land price index or sale register. The model rests on 177 prices, nearly half of them asking prices.
- The area ranking is weakly supported. Its main driver, land scarcity, depends heavily on seven prime sales around the Queen's Park Savannah.
- Project odds, approval odds, building costs and national growth are judgements. All can be changed on the page.
- Listing sites whose terms prohibit copying were not used. Licensed listing data would improve the model most.

## Data credits

Roads and places © OpenStreetMap contributors (ODbL). Google Open Buildings Temporal, ESA WorldCover, Copernicus DEM, WorldPop, Protected Planet, World Bank, IMF, the Central Bank and Central Statistical Office of Trinidad and Tobago, and the Judiciary of Trinidad and Tobago. Full links are on the page under Sources.
