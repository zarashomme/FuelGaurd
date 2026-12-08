# FuelGuard: Evaluation Metrics

## The question the metrics answer

A one-truck owner-operator with no fuel surcharge sets aside $269 a month (5% of a normal month's
take-home). **Does FuelGuard protect them from diesel spikes better than what they could do with the
same money on their own?** FuelGuard buys Kalshi's yearly diesel contract in January, has the trucker
repay it in monthly instalments, and pays out through a fuel card that caps the pump price.

Every metric below follows from that question. Every number is produced by the code in the repo
(`src/metrics.py`, `src/savings_fair.py`, `src/recent.py`, `src/product.py`, `src/robust_extra.py`).

## 1. Unit of analysis

**One representative trucker**, compared with themselves: the same truck, in the same months, with
FuelGuard and without it.

| Input | Value | Source |
|---|---|---|
| Fuel use | 2,000 miles a week at 6.5 mpg = 308 gallons | OOIDA Foundation; UMTRI |
| Non-fuel costs | ATRI 2026 update | ATRI |
| Revenue | spot rate set so 2025 net income = $64,524, the owner-operator average | ATBS; checked against DAT 2025 spot rates |
| Rate pass-through | 40% of a fuel rise reaches the trucker's rates after 4 weeks | **Assumption**, tested at 0% and 60% |
| Diesel price | EIA weekly national retail price | EIA |

**Outcome: monthly take-home** = revenue − fuel − other costs − cost of cover + payouts.

- **A normal month** is the 2025 average: $5,377 of take-home, with diesel at $3.66.
- **Every month is put on the same length.** Prices are weekly, so a calendar month holds 4 or 5 weeks
  of driving. The trucker's operating take-home is scaled to an average-length month (52/12 weeks).
  The cover's own cash flows (instalments, payouts) are counted exactly as paid. Without this, a
  4-week month starts 8% below normal before fuel moves at all: 18 of no cover's 20 "bad months" were
  4-week months.

## 2. Test periods (reported separately)

| | Main evaluation | Real-world check |
|---|---|---|
| Prices | 2001–2026: each year's real weekly price moves, rescaled so January sits at today's level | January 2022 – November 2026, actual prices, no rescaling |
| Size | 311 months, 7 spike years | 59 months, 2 spikes (2022, 2026) |
| Why | Many spikes, so results don't rest on one or two events | Checks that the rescaling doesn't flatter FuelGuard |

- **A spike year** is one in which diesel rises 30% or more above its January price. It is defined on
  prices alone, so it doesn't depend on any strategy's result. The next-highest year rose 28%.
- **No hindsight.** FuelGuard has one setting: how far above January's price its strikes start. Each
  year it is picked using only earlier years. 1996–2000 are used only for that.
- **One modelled input.** Kalshi first listed the yearly diesel contract in September 2026, so its
  January price comes from a fair-value model plus the markup measured on real Kalshi quotes, plus
  Kalshi's fee. Against 1,222 real quotes the correlation is 0.91 and the median gap is 0.9¢.

## 3. Primary metrics: protection

Each is reported against no cover, in both periods.

| Metric | Definition | Why it matters to the trucker |
|---|---|---|
| **Bad-month rate (headline)** | Share of months with take-home 25%+ below normal, also given as a count of months | How often they face a month they can't cover |
| Worst-5% average | Average of the lowest 5% of months (16 of 311; 3 of 59) | The bad tail, and more stable than a single month |
| Worst month | Lowest monthly take-home | The month most likely to sink a one-truck business |

The bad-month rate is also reported **in spike years only**, where the protection matters.

## 4. Secondary metrics: cost and efficiency

| Metric | Definition | Why it matters to the trucker |
|---|---|---|
| Premium | (Kalshi premium + fees + financing) ÷ months; also as a share of a normal month | The monthly bill |
| Load | (premium − model fair value of the contracts) ÷ months | What they pay above expected payouts: markup, fees, financing |
| Net cost | (premium − payouts) ÷ months, for all years and for calm years | The long-run price, as with any insurance |
| Payback | Kalshi payouts ÷ take-home lost to diesel rising above January's price | How much of a spike comes back |
| Hedge effectiveness | 1 − variance of take-home with cover ÷ variance without | How much month-to-month swing is removed |
| Protection per dollar | Gain in worst month (and worst-5% average) ÷ monthly premium | Protection each dollar buys, so options with different costs compare fairly |

## 5. Supporting measures: what separates FuelGuard from saving

Over a long run, a disciplined saver can come close to FuelGuard's bad-month rate. These measures show
the difference a trucker would actually feel. They are reported, not ranked.

| Measure | Definition |
|---|---|
| Spike-year payout multiple | Payouts in a spike year ÷ what the trucker paid that year. Savings can never pay back more than was put in |
| First-year protection | Bad-month rate in a trucker's first year, averaged over every start year, with no head start |
| Credit needed | Money borrowed to keep every month at 75% of normal, and its interest at 24% APR (a business card or fuel advance) |

## 6. Benchmarks

Every option that costs money gets the same $269 a month.

| Benchmark | Role |
|---|---|
| **No cover** | The realistic baseline. Surveys show most owner-operators absorb a spike and borrow (factoring, fuel advances, cards). Every difference is measured from here |
| **Saving $269 a month** | The strongest thing a trucker can do alone, though few do. The main saver starts the same day as FuelGuard, with no head start, and is scored over the full period and over a new trucker's first 1, 3 and 5 years. A saver who started in 1996 is shown as a best case |
| Kalshi weekly and monthly contracts, as listed | What a trucker could buy on Kalshi without FuelGuard |
| Kalshi yearly contract, bought when listed (September) | Whether buying in January adds value |
| Futures price lock (reference) | Shows the size and cash at which futures become the better tool: about 3+ trucks and $20–40k of cash. Our customer is too small |
| On-time fuel surcharge (reference) | What larger fleets get; not available to our customer |

Late-paid surcharges and gasoline contracts used for diesel were tested only in the earlier 2022–2026
study and are not part of this evaluation.

## 7. Robustness checks

| Check | Values | What it rules out |
|---|---|---|
| FuelGuard's setting | strikes starting 25¢ to $1.25 above January | That results depend on one lucky setting |
| Budget | 3% to 8% of a normal month | That $269 is a sweet spot |
| Region | National, California, Gulf Coast, East Coast pump prices | That it only works at the national price the contract settles on |
| Truck size | 200, 308, 400 gallons a week | That it only fits one size of truck |
| Payment | Monthly instalments vs one January payment | That the instalments don't matter |
| Payout delivery | Fuel card vs cash when contracts pay, everything else the same | That the card doesn't matter |
| Purchase timing | Each January vs once a spike has started | That a trucker could wait and buy later |
| Contract prices | 20% cheaper, 30% dearer than modelled | That the one modelled input drives the result |
| Rate pass-through | 0% and 60% (base 40%) | That the result depends on our assumption |
| Rescaling | Old years shifted by a fixed dollar amount instead of scaled | That rescaling inflates old spikes |
| Sample | Tune on 1996–2010, test on 2011–2026; drop each spike year in turn; 4,000 resampled histories for 90% intervals | That a few years drive everything |

## 8. Initial results under these metrics

**Main evaluation, 2001–2026** (311 months, 7 spike years)

| | No cover | Save $269/mo from 2001 | Kalshi monthly, as listed | Kalshi yearly, Sept | **FuelGuard** |
|---|---|---|---|---|---|
| Bad months | 4.8% (15) | 1.6% (5) | 6.4% (20) | 5.8% (18) | **0.3% (1)** |
| … in spike years | 18.1% | 6.0% | 24.1% | 21.7% | **1.2%** |
| Worst-5% average | $3,573 | $4,125 | $3,372 | $3,476 | **$4,502** |
| Worst month | $2,566 | $3,071 | $2,856 | $2,802 | **$3,814** |
| Load / month | – | – | $33 | $104 | **$37** |
| Net cost / month, all; calm | – | – | $87; $112 | $183; $261 | **−$24; $169** |
| Payback | – | – | 54% | 26% | **87%** |
| Hedge effectiveness | – | – | −0.19 | −0.22 | **0.52** |
| Protection per $: worst; worst-5% | – | – | 1.08; −0.75 | 0.88; −0.36 | **4.64; 3.45** |

- 90% intervals from 4,000 resampled histories: FuelGuard's bad months 0.3% [0.0–1.0], no cover 4.5%
  [0.6–9.7]. Worst-5% gain over no cover +$872 [+351, +1,303]; over the 1996 saver +$307 [−219, +855].
- FuelGuard beat no cover, every as-listed Kalshi option and yearly saving in 98–100% of resampled
  histories, and the 1996 saver in 84%.

**Real-world check, January 2022 – November 2026** (59 months)

| | No cover | Save from Jan 2022 | Kalshi monthly, as listed | **FuelGuard** |
|---|---|---|---|---|
| Bad months | 11 | 7 | 11 | **3** |
| Worst-5% average | $3,269 | $3,269 | $3,007 | **$3,740** |
| Worst month | $2,853 | $2,853 | $2,807 | **$3,608** |
| Payback (of a $32,536 fuel-cost rise) | – | – | 36% | **74%** |
| Load / month | – | – | $26 | **$31** |
| Hedge effectiveness | – | – | −0.33 | **0.64** |
| Borrowed at 24% APR | $4,453 | $3,277 | $6,731 | **$879** |

**Supporting measures (2001–2026)**

- Spike-year payout multiple: **3.1×** on average (1.9× to 5.9×).
- First-year protection: **0.3%** bad months, against 5.0% for both no cover and a new saver.
- Credit needed: **$219** borrowed in 26 years, against $7,399 with no cover and $2,903 for a saver
  starting in 2001.

**Robustness (bad months, 2001–2026; no cover 4.8%)**

| Check | FuelGuard | Notes |
|---|---|---|
| Strike start 25¢ / 50¢ / 75¢ / $1.00 / $1.25 | 2.3% / 1.3% / 0.0% / 0.3% / 1.9% | Worst month ranges $2,297–4,266 across these settings |
| Budget 3% / 8% | 1.0% / 0.3% | |
| California / Gulf / East Coast pump | 1.0% / 0.3% / 0.3% | no cover 4.5% / 6.4% / 4.5% |
| 200 / 400 gallons a week | 0.3% / 0.3% | each against its own normal month |
| One January payment instead of instalments | 8.7% | worse than no cover |
| Cash payouts instead of the card | 5.1% | about the same as no cover |
| Bought once a spike has started | 6.1% | worse than no cover |
| Contract prices 20% cheaper / 30% dearer | 1.3% / 1.3% | setting re-picked for each |
| Pass-through 0% / 60% | 1.9% / 1.0% | 1996 saver 8.4% / 0.0% |
| Old years shifted, not scaled | 1.6% | no cover 3.9%, 1996 saver 0.0% |
| Tuned on 1996–2010, tested on 2011–2026 | 3.7% | no cover 6.3%, 1996 saver 1.6% |
| Drop any one spike year | 0.0–0.3% | |

## 9. What to read carefully

- **The headline rests on small counts.** FuelGuard's 0.3% is one month out of 311, so we report
  counts and intervals next to every rate.
- **The worst month depends on the setting.** Across strike starts from 25¢ to $1.25 it ranges from
  $2,297 to $4,266. When the strikes start low, the card runs dry before a long spike ends. We report
  the range, and lean on the worst-5% average for the tail.
- **All three design choices are needed.** Without the instalments, the card or the January purchase,
  FuelGuard does no better than no cover.
- **Saving is a real competitor.** A trucker who has saved for years matches FuelGuard. FuelGuard's
  edge is protection from the first year and in back-to-back spikes. A long-run saver also wins when
  most of a fuel rise reaches the trucker's rates (60% pass-through) and when old years are shifted
  rather than scaled.
- **Calm years cost money:** $169 a month net. The long-run gain (−$24 a month) depends on a period
  with 7 spikes in 26 years.
