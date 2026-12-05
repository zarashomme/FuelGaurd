# FuelGuard: Buying Diesel Protection on Kalshi for Truckers Without a Fuel Surcharge

**Question.** An owner-operator with no fuel surcharge sets aside the same budget every month
(5% of take-home, about $269). What is the best way to spend it on diesel protection? Does a smarter
way of buying Kalshi's own contracts beat buying them the way Kalshi lists them, and beat simply
saving the money?

**Hypothesis.** With the same contracts and the same prices anyone gets, a smarter buying rule gives
more protection per dollar.

**Answer.** Yes. FuelGuard buys Kalshi's yearly "how high will diesel get" contracts in **January**
instead of when they are listed, and pays them out through a **fuel card that caps the pump price**
instead of as lump sums. On the same budget it cut bad months from 6.4% to **1.3%** over 2001–2026,
and beat every way of buying Kalshi contracts as listed in 98–100% of resampled histories. It also beat
saving the money each year. Against a savings reserve built up since 1996 it roughly ties overall. It
wins when spikes come back to back (2005, 2008, 2022) and when there is no head start. The reserve
wins after a long calm stretch (2021).

- **Paper (4 pages):** `paper/fuelguard.pdf`
- **Platform:** open `docs/index.html` (or `dashboard/index.html`) in a browser. It works offline.
- **All numbers:** `results/compare.json`, written by `src/compare.py`

## The client

One owner-operator with no fuel surcharge, built from published figures: 2,000 miles a week at
6.5 mpg (308 gallons a week), ATRI's 2025 non-fuel costs, and a spot rate that reproduces ATBS's
2025 average owner-operator income ($64,524 a year). 40% of a fuel rise reaches the trucker's rates
after four weeks (tested from 0% to 60%). A **normal month** of take-home is $5,377. A **bad month** is
take-home 25% or more below that.

## Data

- EIA weekly retail diesel (national), 1994–2026.
- NY Harbor ULSD spot from June 2006. Before that, NY Harbor heating-oil futures, scaled to ULSD over
  their first 26 weeks of overlap (`data.weekly_long`).
- Kalshi public API: every fuel market, settlement and daily quote. These give the markup of real
  asks over the fair-value model and the market's depth.

## Method

1. **Every year 1996–2026, replayed at today's prices.** Each year's price path is rescaled so
   January sits at $3.66, the 2025 average. The moves are real; only the level changes. Without this,
   2025 pay makes every pre-2022 year look harmless. That gives 31 years and 8 spike years
   (1999, 2004, 2005, 2007, 2008, 2021, 2022, 2026).
2. **One budget for everything.** Every contract strategy spends exactly $269 a month, paid in equal
   weekly installments. Savings puts the same amount aside.
3. **One way to price contracts.** A fair-value model fitted on 2005–2021 only, plus the markup
   measured on real Kalshi quotes, plus Kalshi's fee formula.
4. **One setting, tuned without hindsight.** FuelGuard's only setting is how far above January's
   price its strikes start. Each year it is picked using only earlier years (walk-forward) by the
   headline measure. 1996–2000 are training only; results are for 2001–2026.
5. **Scoring.** Share of bad months (headline), the average of the worst 5% of months, and the same
   at 15/20/30% bars.

## Results (2001–2026, same $269 a month)

| Strategy | Bad months | Worst 5% of months | Back per $1 spent |
|---|---|---|---|
| No hedge | 6.4% | $3,505 | – |
| Weekly Kalshi contracts, renewed | 6.1% | $3,508 | $0.86 |
| Monthly Kalshi contracts, renewed | 6.1% | $3,295 | $0.68 |
| Yearly contract bought in September (as Kalshi listed it) | 6.4% | $3,427 | $0.32 |
| Yearly contract bought in January, paid as lump sums | 4.8% | $3,633 | $0.96 |
| Savings, spent each year | 6.4% | $3,507 | – |
| Savings reserve kept since 1996 | 1.9% | $4,030 | – |
| **FuelGuard: yearly contract bought in January, paid through the capped card** | **1.3%** | **$4,112** | **$1.10** |
| *Benchmark: futures price lock, no margin calls* | 0.6% | $4,429 | – |
| *Benchmark: futures price lock, with margin calls* | 23% | −$786 | – |
| *Reference: on-time surcharge (our client can't get one)* | 0.3% | $4,505 | – |

In spike years only, bad months fall from 24% (no hedge) to **4.8%** with FuelGuard. The other
contract strategies land at 17–23%, and the reserve at 7.2%.

**Why it works.** There are two parts.

- **Timing.** A yearly contract bought in January offset 56% of a spike year's fuel loss after its
  cost. Bought in September, when Kalshi actually listed it, it offset 3%, and in November it lost
  money. By September the spike is already priced in.
- **Payout.** Lump-sum payouts land in the months before the worst ones. The card pays the part of
  every fill-up above January's price plus a set amount, so the money arrives when the pump price is
  high. Whatever is left on 31 December is paid out in cash.

**Where the strikes start.** The best starting point is 25–75¢ above January's price. Far strikes
pay too rarely to help: at $2.50 above January, $1 of premium came back as $0.02. The walk-forward
picked 25¢ through 2021 and 50¢ from 2022. Lower strikes run the card dry before long spikes end.

**Savings.** Saving the budget year by year does nothing, because the money goes out as fast as it
comes in. A reserve needs years of calm to build up: it was drained in 2004, 2005, 2007, 2009 and
2011. It reached $18,700 by 2020 and was empty again by 2026. A capped fund never matched FuelGuard;
the closest was a 5–6 year fund ($16–19k sitting unused). Against the reserve, FuelGuard won 61% of
resampled histories on bad months and 67% on the worst 5% of months, so this is a rough tie.

**Futures.** A price lock sized to the trucker's fuel is the best protection *if* the trucker never
has to post margin. With weekly margin calls, months when prices fall turn deeply negative. It is a
benchmark here, not a recommendation.

## Robustness

- **Resampled years (2,000 draws).** FuelGuard beats no hedge, every as-listed Kalshi strategy and
  yearly savings in 98.6–100% of draws.
- **Drop any one spike year.** FuelGuard stays at 0.7–1.3% bad months, ahead of no hedge and every
  as-listed strategy, and level with or ahead of the reserve.
- **Single train/test split (train 1996–2010, test 2011–2026).** Picks 25¢. On the test years
  FuelGuard has 3.7% bad months vs 7.3% unhedged. The reserve, which had 15 years to build, gets 1.0%.
- **Premiums 20% cheaper / 30% dearer.** FuelGuard: 0.6% / 1.9% bad months. It still beats no hedge
  and every as-listed strategy. At 30% dearer it ties the reserve on bad months.
- **Pass-through 0% / 60%.** At 0%, FuelGuard 1.9% vs reserve 9.3% vs no hedge 13.8%. At 60%,
  the reserve wins (0% vs 1.0%).
- **Trucker size (250 / 400 gal a week).** Each is scored against its own normal month, and the
  results are the same as the base case.
- **Tradeoff.** The premium makes some ordinary months a little worse. FuelGuard has 13.8% of months
  15% below normal against 19.3% unhedged, but the reserve has 7.1%.

## Conclusion

A smarter buying rule does give more protection per dollar. Bought in January and paid out through a
capped fuel card, Kalshi's own yearly contracts cut bad months by about four-fifths on a 5% budget.
Buying the same contracts as listed barely helps. Saving the money only matches FuelGuard after many
calm years, and it fails when spikes come back to back.

## Limits

- **The market.** Kalshi listed its yearly diesel contract only on 4 September 2026, so every January
  purchase here is priced by the model plus the measured markup. At today's volume the market has room
  for about one trucker. The ask to Kalshi: list next year's contract in December.
- **Fractional contracts.** Strategies are scaled exactly to the budget.
- **Settlement.** Kalshi settles on AAA daily prices; we use EIA weekly prices, which miss touches
  between Mondays.
- **8 spike years.** That is a small number, which is why we resample and drop years.
- **Futures** are priced from spot, so contango and roll costs are ignored.
- **Payback above $1.** FuelGuard's $1.10 back per $1 over 2001–2026 reflects modeled prices and a
  period with many spikes. Expect it to cost money in calm decades.
- This is a simulation on historical prices. No money was traded.

## Pipeline

```bash
pip install -r requirements.txt
python src/fetch_eia.py        # 1. EIA prices -> data/raw/
python src/fetch_kalshi.py     # 2. Kalshi markets and quotes -> data/raw/kalshi/
cd src
python calibrate.py            # 3. markup of real Kalshi asks over the model -> results/calibration.json
python compare.py              # 4. the study -> results/compare.json (~40 s)
python compare_figures.py      # 5. paper figures -> paper/figures/c*.pdf
cd ../paper && tectonic fuelguard.tex   # 6. paper
cd ../src && python build_platform.py   # 7. platform -> dashboard/index.html, docs/index.html
```

Note: `data/raw/kalshi/markets_all.csv` and `candles.jsonl` are not yet written by a script in this
repo. Copy them from the shared data folder until `fetch_kalshi.py` produces them.

| File | Role |
|---|---|
| `src/data.py` | EIA weekly prices; `weekly_long()` extends spot back to 1994 with heating-oil futures |
| `src/model.py`, `src/backtest.py` | fair-value pricer (fitted 2005–2021), Kalshi fee, strike grids, weekly/monthly ladders |
| `src/clients.py` | the trucker: costs, income, fuel pass-through, optional surcharge |
| `src/cover.py` | yearly ladder and the capped fuel card |
| `src/compare.py` | **the study**: every strategy on one budget, walk-forward, savings, robustness |
| `src/compare_figures.py`, `paper/` | paper figures and LaTeX |
| `src/build_platform.py`, `dashboard/template.html` | the platform page |
| `src/study.py`, `src/figures.py` | earlier phase (2022–2026 only, budget rules); kept for reference |
| `dashboard/phase1/`, `src/run_all.py`, `src/build_dashboard.py` | archived phase-1 screen |

## Sources

- AP, "Small US trucking firms are scrambling to survive mounting diesel costs," Nov 2026 ([ADN](https://www.adn.com/business-economy/2026/11/24/small-us-trucking-firms-are-scrambling-to-survive-mounting-diesel-costs/))
- OPIS, "[Iran-related diesel spikes squeeze independent truckers](https://www.opis.com/resources/energy-market-news-from-opis/iran-related-diesel-spikes-squeeze-independent-truckers/)," Jun 2026
- Transport Topics, [small trucking bankruptcies 2026](https://www.ttnews.com/articles/small-trucking-bankruptcies)
- ATRI, [Operational Costs of Trucking, 2026 update](https://truckingresearch.org/2026/07/new-atri-report-details-accelerating-costs-and-low-profitability-despite-cuts/)
- OOIDA Foundation, [owner-operator facts](https://www.ooida.com/foundation/research/owner-operator-and-professional-employee-driver-facts/); ATBS owner-operator income 2025; DAT spot rates 2025; UMTRI SWT-2016-12 fuel economy
- Bürgi, Deng & Whelan, "Makers and Takers: The Economics of the Kalshi Prediction Market," UCD WP25/19
- EIA weekly retail and daily spot prices; Kalshi public API
