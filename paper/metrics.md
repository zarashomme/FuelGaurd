# FuelGuard: Proposed Evaluation Metrics

FuelGuard promises a one-truck owner-operator two things:

1. Diesel spikes shouldn't cause months they can't cover.
2. Protection should cost a fixed, affordable amount each month ($269, 5% of take-home), with no lump sum.

The evaluation tests that promise in four parts: the unit and test periods, protection metrics, cost
and efficiency metrics, and benchmarks and robustness. Every metric below is computed by the code in
the repo (`src/compare.py`, `src/metrics.py`, `src/savings_fair.py`, `src/product.py`,
`src/robust_extra.py`).

## 1. Unit of analysis and test periods

Every metric compares the same trucker in the same months, with FuelGuard and without it. The
trucker owns one truck, is paid spot rates and has no fuel surcharge.

| Input | Value | Source |
|---|---|---|
| Fuel use | about 2,000 miles a week at 6.5 mpg, or 308 gallons | OOIDA Foundation; UMTRI |
| Non-fuel costs | ATRI's 2026 update | ATRI |
| Revenue | a spot rate set so 2025 net income matches the owner-operator average ($64,524) | ATBS; checked against DAT 2025 spot rates |
| Rate pass-through | 40% of a fuel-price rise reaches rates after 4 weeks | **Assumption**, tested from 0% to 60% |
| Diesel price | EIA weekly national retail price | EIA |

**Outcome:** monthly take-home = revenue − fuel − other costs − cost of cover + payouts.

**A normal month** is the 2025 average: $5,377, with diesel at $3.66.

**Test periods, reported separately:**

- **Main evaluation: a 2001–2026 replay.** Each year's real weekly price path is rescaled so January
  sits at today's price. That gives 26 years, including 7 spike years. Strikes are chosen using only
  earlier years; 1996–2000 are used only for that.
- **Real-world check: actual prices, January 2022 – November 2026.** No rescaling. That gives 59
  months, including 2 real spikes (2022 and 2026).

Every primary and secondary metric is reported for both periods, side by side. The replay is the main
result, because it covers many spikes. The actual prices check that the replay's rescaling doesn't
flatter FuelGuard.

The January price of Kalshi's yearly diesel contract is modelled, because the contract was first listed
in September 2026. We check the model against 1,222 real quotes on the contract (correlation 0.91,
median gap 0.9¢).

## 2. Primary metrics: protection

Each is reported against no cover.

| Metric | Definition | Why it matters to the trucker |
|---|---|---|
| **Bad-month rate (headline)** | Share of months with take-home 25%+ below normal | How often they face a month they can't cover |
| Worst month | Lowest monthly take-home | The month most likely to sink a one-truck business |
| Worst-5% average | Average of the lowest 5% of months, rounded up to whole months (16 of 311) | The bad tail, not just one unusual month |

The bad-month rate is also reported at a 15% bar, to show whether the monthly bill makes milder bad
months more common.

## 3. Secondary metrics: cost and efficiency

| Metric | Definition | Why it matters to the trucker |
|---|---|---|
| Premium | (Kalshi premium + fees + financing) ÷ months; also as a share of a normal month | The monthly bill |
| Load | (premium − model fair value of the contracts) ÷ months | What they pay above expected payouts: markup, fees and financing |
| Net cost | (premium − payouts) ÷ months, for calm years and all years | The long-run price, as with any insurance |
| Payback | Kalshi payouts ÷ take-home lost to diesel rising above January's price | How much of a spike comes back |
| Hedge effectiveness | 1 − variance of take-home with cover ÷ variance without | Month-to-month swing removed. It penalises lump payouts, so read with care |
| Protection per dollar | Worst-month (and worst-5%) gain ÷ monthly premium | Protection bought by each dollar, so designs with different premiums compare fairly |

**Supporting measures, reported but not ranked:**

- **Spike-year payout multiple:** payouts in a spike year ÷ what the trucker paid that year. This is
  cash when it's needed; savings can never pay back more than has been put in.
- **First-year protection:** the bad-month rate in a trucker's first year, with no head start.
- **Credit needed:** how much the trucker has to borrow to get through shortfalls, and the interest
  it costs (priced at 24% APR, like a business card or fuel advance).

These separate FuelGuard from saving. Over the long run, a disciplined saver and FuelGuard can reach
similar bad-month rates. But FuelGuard pays more than was put in when a spike hits, and it protects
from the first year.

## 4. Benchmarks and robustness

**Benchmarks.** Each uses the same trucker, and every paid option gets the same $269 a month.

Most owner-operators have no cover at all. Surveys show that when diesel spikes, they absorb the cost
and borrow, often by selling invoices for cash (factoring) or using fuel advances and business cards.
So **no cover, with the borrowing it forces, is the realistic baseline**. Because that baseline is
weak, we also compare FuelGuard with **saving the same $269 a month**. Few truckers do this, but it is
the strongest option a trucker has on their own.

| Benchmark | What it tests |
|---|---|
| No cover | The baseline: what most owner-operators do today (absorb the rise and borrow) |
| Savings | The stronger baseline: put the same $269 aside and draw on it in spikes. The saver starts on the same day as FuelGuard, with no head start, and is scored over a trucker's first 1, 3 and 5 years. Saving kept up for all 26 years is shown as a best case only |
| Kalshi weekly and monthly ladders, as listed | What a trucker could buy on Kalshi without FuelGuard |
| Kalshi yearly contract, bought when listed (September) | Whether FuelGuard's January purchase adds value |
| Diesel futures (reference) | A traditional-finance reference. It shows the size and cash at which futures become the better tool (about 3+ trucks and $20–40k of cash). Our customer is too small to use them |
| On-time fuel surcharge (reference) | What larger fleets get; not available to our trucker |

Dropped from earlier drafts: late-paid surcharges (30/60/90 days) and gasoline contracts used for
diesel. Both were tested only in the earlier 2022–2026 study, and neither applies to our customer.

**Robustness checks.**

| Check | Values tested |
|---|---|
| Budget | 3% to 8% of a normal month |
| Region | National, California, Gulf Coast and East Coast pump prices |
| Truck size | 200, 308 and 400 gallons a week |
| Payment | Monthly instalments vs one January lump |
| Payout delivery | Price-cap fuel card vs cash when contracts pay |
| Purchase timing | Each January vs once a spike has started |
| Contract prices | 20% cheaper and 30% dearer than modelled |
| Rate pass-through | 0% and 60% (base case 40%) |
| Sample | Tune on 1996–2010 and test on 2011–2026; drop each spike year in turn; resampled histories for 90% intervals |

**Open question for Niusha:** is the 25% bad-month rate the right headline, or should we lead with the
worst-5% average?
