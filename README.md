# FuelGuard: feasibility study

Can small prediction-market contracts (Kalshi) work as fuel-price insurance for
owner-operator truckers and gig drivers? This repo backtests every hedge in the
proposal (V0 to V6) on real 2022-2026 prices, prices the contracts against real Kalshi
quotes, and builds an interactive dashboard that simulates the platform.

Open `dashboard/index.html` in a browser. All data is embedded in the page.

## Findings (Jan 2022 to Nov 2026)

| Iteration | Verdict | Evidence (owner-operator without surcharge unless stated) |
|---|---|---|
| V0 Exposure | Real money at stake for truckers only | Fuel took $17.7k (2022) and $21.4k (2026) of take-home. Surcharge trucker: $226/mo avg; full-time gig: $76/mo; part-time: $17/mo |
| V1 Simple hedge | Fails | 1 futures contract = 42,000 gal: worst month -$59,983. A single strike paid back 6% |
| V2 Ladders | Cheap, too short | Weekly/monthly ladders paid back 8-22%; they reset every period while losses come from prices staying high |
| V3 Duration | Works for the most exposed client | Annual "how high" cover (+100c trigger): 64% paid back, worst month $1,689 -> $2,653, bad months 25% -> 10%, HE 0.38, $334/mo premium (8% of take-home), $31/mo expected cost. Sensitive to the trigger level |
| V4 Substitutes | Lose protection | Gas contracts for diesel paid back 11% vs 22%; futures lose when prices fall (-$1,876, Nov 2026) |
| V5 Tailoring | Helps mostly by saying "don't hedge" | Surcharge truckers: no hedge. Walk-forward picks match or beat one plan for all, but history picks triggers poorly (no-surcharge trucker 1.186 vs 1.205 unhedged) |
| V6 Crisis | Holds | Annual cover paid back 56% (2008), 71% (2022), 64% (2026). California pump: 51% |
| Real market | Thin for the useful product | Spreads 2-3c (18c Texas state gas). Monthly diesel cost 31% more at real asks during the 2026 spike. Annual diesel market can absorb ~0.9 trucker at 10% of volume |

Proposal hypotheses: (1) worst month cut substantially at a small cost: only for the no-surcharge
trucker; (2) per-client beats one plan: weakly, mainly via "no hedge" advice; (3) gig drivers get the
most protection per dollar: yes (3.5x), but their stakes are small and income barely steadies; (4) diesel
vs gas contracts for truckers: diesel, as gas pays back half as much.

## Reproduce

```bash
pip install pandas numpy xlrd requests
# 1. data (public sources, no keys)
#    EIA weekly retail + daily spot prices: downloaded as .xls into data/raw/
python src/fetch_kalshi.py                       # live Kalshi fuel markets
python -c "import sys; sys.path.insert(0,'src'); import fetch_kalshi as f; f.pull_history(); f.pull_candles()"
# 2. calibrate trading costs on real Kalshi quotes
cd src && python calibrate.py
# 3. real-price replay where Kalshi quotes exist
python realreplay.py
# 4. all iterations V0-V6 (about 2-3 minutes)
python run_all.py
# 5. dashboard
python build_dashboard.py
```

## Data

| Source | What | Period |
|---|---|---|
| EIA weekly retail (Monday survey) | US diesel; CA, Gulf Coast, East Coast diesel; US, TX, CA, NY, FL regular gasoline | 2005 to 2026-11-30 |
| EIA daily spot | NY Harbor ULSD, NY Harbor conventional gasoline (stand-in for front-month futures; EIA stopped publishing NYMEX futures in April 2024) | 2005 to 2026-12-01 |
| Kalshi public API | Every listed and archived market in the diesel weekly/monthly/annual, US gas weekly/monthly/annual, Texas monthly and state daily series: strikes, volumes, settlement values | 2022 pilot; gas from Oct 2023; diesel from Aug 2026 |
| Kalshi candlesticks | Daily bid/ask/last for ~2,400 of those markets | as above |

## Method in one page

**Clients** (`src/clients.py`). Four profiles from the proposal. Weekly take-home =
revenue - non-fuel costs - gallons x pump price. Revenue reacts to fuel in three
ways: a DOE-style surcharge lagging 2 weeks (trucker with surcharge), 40% of a rise
reaching spot rates after 4 weeks (trucker without surcharge), or not at all (gig
drivers). Revenue and cost levels are placeholders to be recalibrated on ATRI and
gig-driver survey data; the hedge results depend mainly on gallons, pass-through and lag.

**Fuel shortfall**. Take-home lost compared with a year in which prices stayed at
their January level. This is the "money at stake" (V0) and the denominator of payback.

**Fair-value model** (`src/model.py`). Pump prices follow wholesale with a lag, so
they are partly predictable. A contract priced as a coin toss would make hedges look
artificially profitable. The model forecasts the 1-52 week retail change from wholesale
moves, retail momentum and retail-margin reversion, fitted on 2005-2021 only. Out of
sample (2022-2026) it explains 32% (diesel) to 52% (gas) of next-week moves.
Uncertainty is the empirical residual distribution, scaled by current volatility with
an 8-week decay. "Highest price this year" contracts use 1.2 x the terminal tail
probability, fitted to 1,222 real Kalshi annual quotes.

**Trading costs** (`src/calibrate.py`). Ask = model fair value + the median gap
between real Kalshi asks and the model on buy days, by market group and moneyness,
plus Kalshi's taker fee (7% x P x (1-P), rounded up to the cent per order). Whole
contracts on Kalshi's real strike grids.

**Real-price replay** (`src/realreplay.py`). Where real quotes exist, ladders are
bought at the real day-close ask and settled on Kalshi's real result. This checks
that the model-priced backtest is not flattering the hedge.

**Metrics** (`src/backtest.py`), on monthly take-home Jan 2022 to Nov 2026:
worst month, CVaR95 (average of the worst 5% of months), share of bad months
(more than 20% below a normal month), hedge effectiveness
HE = 1 - Var(hedged)/Var(unhedged), premium, expected cost ("load" = premium + fees -
fair value), payback share (payouts / fuel shortfall), and the headline
**tail relief per dollar of premium** = (CVaR95 hedged - CVaR95 unhedged) / monthly premium.

**V5 tailoring**. Walk-forward: for each year 2022-2026, each client's plan is chosen
from ~30 candidates using only earlier data (2006 onward), maximising mean + CVaR95
of monthly take-home within a budget of 6% of a normal month. It is compared with the
single plan that scores best across all clients on the same past data.

## Known limits

- Kalshi diesel markets exist only since Aug 2026 (plus a small 2022 pilot); state gas
  markets since Sep 2026. Earlier years use model prices with real-quote-calibrated costs.
- Kalshi settles on AAA, the backtest on EIA. For gas they track within about 1.5 cents;
  for diesel the gap averaged 4 cents and reached 17 cents in 2026. This is basis risk
  on top of the pump-vs-index mismatch measured in V6.
- The annual-max factor (1.2) was fitted on 2026 quotes, inside the test window.
- The 2008 crisis test uses prices the pricing model was trained on (in-sample).
- Daily candles, not hourly: costs assume buying at the day-close ask.
- Client revenue and cost levels are placeholders (see above).
