# FuelGuard: Prediction-Market Fuel Hedging for Small Truckers

FuelGuard is for owner-operators who get no fuel surcharge and haul on the spot
market. Each January it buys a ladder of Kalshi "how high will diesel get this year"
contracts (KXDIESELMAXY) within the trucker's budget. FuelGuard pays Kalshi up front
and the trucker repays the premium in equal monthly instalments to December, at 10% APR.
Payouts load onto a fuel card that pays the part of every fill-up above a capped price.
Anything left on 31 December is paid out in cash.

- **Platform (interactive demo):** open `docs/index.html` (or `dashboard/index.html`) in a browser.
  It has three parts: your truck → your cover plan → a replay of real spikes. Below them are the improvement pipeline, the stress tests and the market limits.
  All data is embedded, so it works offline. To serve it on the web, enable GitHub Pages from `/docs` on `main`.
- **Paper (4 pages):** `paper/fuelguard.pdf`
- **All numbers:** `results/study.json`, written by `src/study.py`

## The finding

Results are out of sample, Jan 2022 – Nov 2026. The pricing model was fitted on 2005–2021. The trucker uses 308 gal/week, takes home $64.5k a year, and has no surcharge. Cover is bought each January within a 5% budget.

| | No cover | FuelGuard |
|---|---|---|
| Worst month of take-home | $2,634 | **$3,941** |
| Worst 5% of months (avg) | $3,018 | $3,958 |
| Bad months (≥25% below normal) | 18.6% | **5.1%** |
| Fuel-spike losses paid back | – | **74%** |
| Premium | – | $260/mo (5.4%), including $14 of financing; $34 is expected cost |

Over 21 years (2006–2026) the trucker paid $64.7k in premiums (including $3.4k of financing) and received $38.4k in payouts, a net cost of $105 a month. Payouts came in 6 of 21 years (2006–08, 2021, 2022, 2026), with the largest in 2022 and 2026.

## The improvement pipeline: what we tried and what each change fixed

All runs use the same prices, the same trucker and the same trading costs. The baseline is the same trucker with no cover.

| Step | Worst month | Bad months | Paid back | What it taught us |
|---|---|---|---|---|
| No cover | $2,634 | 19% | – | Baseline |
| 1 diesel futures contract | −$59,391 | 39% | 231% | Dropped: 42,000 gal is 2.6 years of fuel, so margin calls |
| Weekly Kalshi ladder | $2,676 | 17% | 8% | Dropped: it resets weekly, but losses come from prices *staying* high |
| Monthly Kalshi ladder | $2,685 | 19% | 22% | Dropped: same problem, monthly |
| Gas contracts for diesel | $2,757 | 17% | 11% | Dropped: gas and diesel split apart in spikes |
| Annual cover, payouts as lump sums | $2,823 | 17% | 74% | The right contract, but most of the cash lands before the worst months |
| + card paying above January's price | $2,823 | 10% | 74% | Halves bad months, but runs dry by summer |
| **+ card paying above the cap = FuelGuard** | **$3,941** | **5%** | **74%** | **Kept: the money lasts through the spike, and no hindsight is needed** |
| Same, best of the 15 trigger rules with hindsight (2× volatility) | $4,020 | 3% | 79% | Upper bound we do not claim |

## How the trucker pays, and how sensitive the result is

The premium is the same ladder however it is paid; only the timing changes (`results/study.json` → `stress.payment`, `stress.budget_share`).

| Payment | Worst month | Bad months | Cost per month |
|---|---|---|---|
| **Monthly instalments at 10% APR (FuelGuard)** | **$3,941** | **5%** | $260, of which $14 is interest |
| Whole premium in January (buying the contracts yourself) | $1,859 | 8% | $251 |
| Spread evenly with no interest (check only) | $3,975 | 5% | $251 |

Paying the whole premium in January makes January the worst month of the year: $1,859 in January 2025, lower than having no cover ($2,634). Spreading it is what makes the product work, and the financing costs about $14 a month.

The headline rests on a 20-cent step in the trigger. The 5% budget rule picks +80¢ in 2022 and 2026; a slightly larger budget picks +60¢, and the card then runs dry in October 2026:

| Budget (share of take-home) | 4% | 4.5% | **5%** | 5.5% | 6% |
|---|---|---|---|---|---|
| Worst month | $3,766 | $3,963 | **$3,941** | $3,215 | $3,215 |
| Month it falls in | Mar 2022 | Sep 2023 | **Sep 2023** | Oct 2026 | Oct 2026 |

Every budget from 4% to 6% beats no cover ($2,634) by at least $580 in the worst month, but the exact headline figure should be read with this range in mind.

## Reference point: a surcharge paid on time

A trucker whose surcharge is paid on time does better than FuelGuard: worst month $4,098, 0% bad months, and no premium. Our client cannot get one, so we report it next to the headline numbers as a **reference, not a rival**. FuelGuard closes 89% of the gap to it in the worst month, 76% in the worst 5% of months and 73% in bad months. Truckers who already have an on-time surcharge are told not to buy, because cover would pay 2.3× their losses.

**Next step: surcharges paid late.** In a first run, a 60-day payment delay drops a surcharge trucker's worst month to $2,673, no better than having none. FuelGuard lifts it to $3,738. That second client is future work (`results/study.json` → `surcharge.by_delay`).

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
cd ../src && python build_platform.py   # 7. 24 precomputed profiles -> dashboard/index.html, docs/index.html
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
- Every annual ladder is priced to settle on 31 December. Price data ends in November 2026, so the 2026 December instalment falls outside the evaluation window.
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
