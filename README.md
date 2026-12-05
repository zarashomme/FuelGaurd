# FuelGuard: prediction-market fuel cover for small truckers

FuelGuard is for owner-operators who get no fuel surcharge and haul on the spot
market. Each January it buys a ladder of Kalshi "how high will diesel get this year"
contracts (KXDIESELMAXY) within the trucker's budget. Payouts load onto a fuel card
that pays the part of every fill-up above a capped price. Anything left on 31 December
is paid out in cash.

- **Platform (interactive demo):** open `docs/index.html` (or `dashboard/index.html`) in a browser.
  It has three parts: your truck → your cover plan → a replay of real spikes. The evidence follows below.
  All data is embedded, so it works offline. To serve it on the web, enable GitHub Pages from `/docs` on `main`.
- **Paper (4 pages):** `paper/fuelguard.pdf`
- **All numbers:** `results/study.json`, written by `src/study.py`

## The finding

Results are out of sample, Jan 2022 – Nov 2026. The pricing model was fitted on 2005–2021. The trucker uses 308 gal/week, takes home $64.5k a year, and has no surcharge. Cover is bought each January within a 5% budget.

| | No cover | FuelGuard |
|---|---|---|
| Worst month of take-home | $2,634 | **$3,248** |
| Worst 5% of months (avg) | $3,018 | $3,737 |
| Bad months (≥25% below normal) | 18.6% | **5.1%** |
| Fuel-spike losses paid back | – | **79%** |
| Premium | – | $260/mo (5.4%), of which $24 is expected cost |

Over 21 years (2006–2026) the trucker paid $61.9k in premiums and received $40.1k in payouts, a net cost of $87 a month. Payouts came in 6 of 21 years (2006–08, 2021, 2022, 2026), with the largest in 2022 and 2026.

## What worked and what didn't (same prices, same trucker, same trading costs)

| Design | Worst month | Paid back | Verdict |
|---|---|---|---|
| 1 diesel futures contract | −$59,391 | 231% | Dropped: 42,000 gal is 2.6 years of fuel, so margin calls |
| Weekly Kalshi ladder | $2,676 | 8% | Dropped: it resets weekly, but the losses come from prices *staying* high |
| Monthly Kalshi ladder | $2,685 | 22% | Dropped: same problem |
| Gas contracts for diesel | $2,757 | 11% | Dropped: gas and diesel split apart in spikes |
| Annual cover, +100¢ trigger | $3,796 | 69% | Works, but the trigger was picked with hindsight |
| **Annual cover, budget rule + card** | **$3,248** | **79%** | **Kept: needs no past data, and a card could run it** |

## Can it be poked?

These are the stress tests (worst-month change vs no cover).

- **All 15 pre-declared trigger rules** improve the worst month, by +$74 to +$1,411. A walk-forward pick that uses only earlier years gives +$670.
- **Crises:** 2008 paid back 84%, 2022 94%, 2026 78%. **Calm years 2006–21:** net cost $167/mo, with payouts in 4 of 16 years.
- **Pass-through of fuel into spot rates**, 0/20/40/60%: +$219 / +$416 / +$614 / +$811.
- **Premiums 30% above the model:** +$540.
- **Region:** Gulf +$809, East +$947. **California −$260**, because its local spike outran the national contract and emptied the card.
- **Things that break it, which become product rules:** paying lump sums with no card (−$260); buying only after a spike starts (−$315, and the cover never paid in the five years it was bought).
- **Against a real surcharge:** a surcharge paid on time beats FuelGuard (worst month $4,098), so the app tells those truckers not to buy. Paid 60 days late, the surcharge leaves a worst month of $2,673; with FuelGuard it is $3,663.
- **Real market:** on 1,167 daily KXDIESELMAXY quotes, the model and market correlate at 0.91. The median ask is 0.9¢ above the model; that markup is in every premium.
- **Capacity (the real limit):** one plan needs 1,602 contracts on each of 8 strikes. Today's annual diesel market serves about 1.2 truckers at 10% of volume. Serving 1,000 truckers needs a market about 827× larger. The annual gas market is already 6.6× deeper per strike.

## Pipeline

```bash
pip install -r requirements.txt
# 1. data (public sources, no keys)
python src/fetch_eia.py
python src/fetch_kalshi.py
python -c "import sys; sys.path.insert(0,'src'); import fetch_kalshi as f; f.pull_history(); f.pull_candles()"
cd src
python calibrate.py        # 2. markup of real Kalshi asks over the fair-value model -> results/calibration.json
python realreplay.py       # 3. replay on real Kalshi quotes where they exist
python study.py            # 4. every iteration + stress test -> results/study.json  (~5 min)
python figures.py          # 5. paper figures -> paper/figures/
cd ../paper && pdflatex fuelguard.tex && pdflatex fuelguard.tex   # 6. paper
cd ../src && python build_platform.py   # 7. 60 precomputed profiles -> dashboard/index.html, docs/index.html
```

| File | Role |
|---|---|
| `src/data.py` | EIA weekly prices (national diesel, CA/Gulf/East diesel, gasoline) |
| `src/backtest.py` | fair-value pricer (fitted 2005–2021), Kalshi fee, strike grids, short-term ladder backtests |
| `src/clients.py` | calibrated trucker: 2,000 mi/wk, 6.5 mpg, ATRI costs, ATBS income, spot-rate catch-up or DOE surcharge |
| `src/cover.py` | **the product**: annual ladder, trigger rules, price-cap fuel card, metrics |
| `src/study.py` | design path, rules, walk-forward, surcharge benchmark, stress tests, real market, capacity, 2027 quote |
| `src/figures.py`, `paper/` | paper figures and LaTeX |
| `src/build_platform.py`, `dashboard/template.html` | the platform page |
| `dashboard/phase1/`, `src/run_all.py`, `src/build_dashboard.py` | archived phase-1 screen (V0–V6, all four clients from the first proposal) |

## Limits

- Kalshi settles on AAA daily prices. We use EIA weekly prices, which miss touches between Mondays, so payouts are understated.
- Kalshi first listed the annual diesel market on 4 Sep 2026. Every January purchase is priced by the model plus the markup measured on real quotes.
- Revenue is calibrated to 2025 averages. The 40% pass-through into spot rates is an assumption, tested from 0% to 60%.
- This is a simulation on historical prices. No money was traded.

## Sources

- AP, "Small US trucking firms are scrambling to survive mounting diesel costs," Nov 2026 ([ADN](https://www.adn.com/business-economy/2026/11/24/small-us-trucking-firms-are-scrambling-to-survive-mounting-diesel-costs/))
- OPIS, "[Iran-related diesel spikes squeeze independent truckers](https://www.opis.com/resources/energy-market-news-from-opis/iran-related-diesel-spikes-squeeze-independent-truckers/)," Jun 2026
- Transport Topics, [small trucking bankruptcies 2026](https://www.ttnews.com/articles/small-trucking-bankruptcies)
- ATRI, [Operational Costs of Trucking, 2026 update](https://truckingresearch.org/2026/07/new-atri-report-details-accelerating-costs-and-low-profitability-despite-cuts/)
- OOIDA Foundation, [owner-operator facts](https://www.ooida.com/foundation/research/owner-operator-and-professional-employee-driver-facts/); ATBS owner-operator income 2025; DAT spot rates 2025; UMTRI SWT-2016-12 fuel economy
- EIA weekly retail and daily spot prices; Kalshi public API
