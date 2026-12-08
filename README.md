# FuelGuard: Diesel-Price Protection for Owner-Operators on Kalshi's New Yearly Diesel Contract

**Customer.** A one-truck owner-operator who cannot charge a fuel surcharge and is too small for
futures. Today they absorb diesel spikes, float them on credit (business cards, factoring fuel
advances), or draw down savings.

**Question.** With the same $269 a month, does FuelGuard protect this trucker from diesel spikes better
than buying Kalshi's contracts as listed, or simply saving the money?

**Product.** FuelGuard is built on Kalshi's yearly "how high will diesel get" contract
(`KXDIESELMAXY`), first listed on 4 September 2026. It adds three layers:

1. **Buy early.** Each January it buys a ladder of 8 strikes, $0.20 apart, starting a set amount above
   January's price. That amount is re-picked each year from past years only.
2. **Finance.** FuelGuard pays Kalshi upfront (about $3,060). The trucker repays in 12 monthly
   instalments at 10% APR, which comes to **$269 a month** (5% of take-home) with interest included.
3. **Deliver at the pump.** Payouts load a fuel card that pays the part of every fill-up above the
   strike start. Whatever is left on 31 December is paid out in cash.

**Result (2001–2026, every year replayed at today's prices; 311 months).**
- Bad months (take-home 25% or more below normal) fall from **4.8% to 0.3%**: from 15 months to 1. In
  spike years they fall from 18% to 1.2%.
- Credit borrowed to get through spikes falls from **$7,399 to $219** (interest from $680 to $9).
- Saving the same $269 a month from the same start gets 1.6% bad months, and only after years of
  building up. Over a new trucker's first five years: saving 3.0%, FuelGuard 0.4%.
- On actual prices, January 2022 – November 2026: bad months fall from **11 to 3**, and borrowing from
  $4,453 to $879.
- The most a trucker can lose in a year is the $3,227 they paid in, known in advance. That happened in
  9 of 26 years.

- **Paper:** `paper/fuelguard.pdf`. **Metrics:** `paper/metrics.md`.
- **Platform:** open `docs/index.html`. It works offline.
- **Numbers:** `results/metrics.json` (every metric, both test periods), `results/compare.json` (the
  study), `results/product.json` (product metrics), `results/savings_fair.json` (saving),
  `results/recent.json` (actual prices), `results/robust_extra.json` (intervals and other checks).

## How it is scored

- **Trucker:** 308 gallons a week; ATRI 2026 costs; income set to the ATBS 2025 average ($64,524);
  40% of a fuel rise reaches their rates after 4 weeks (an assumption, tested at 0% and 60%).
- **Outcome:** monthly take-home. A normal month is the 2025 average, $5,377. Prices are weekly, so
  every month is put on an average-length basis (52/12 weeks); payments for cover count as paid.
- **Two test periods:** a 2001–2026 replay (each year's real price moves, rescaled so January sits at
  today's $3.66), and actual prices from January 2022 to November 2026.
- **Spike year:** diesel rises 30% or more above its January price: 2004, 2005, 2007, 2008, 2021, 2022
  and 2026.
- **No hindsight in the setting:** each year's strike start is picked from earlier years only. It
  picked 25¢ for 2001–2021, 50¢ for 2022 and 75¢ for 2023–2026.
- Full definitions, benchmarks and robustness checks: `paper/metrics.md`.

## What is real and what is modelled

| Input | Status |
|---|---|
| Contract rules: $1 if the AAA national diesel average goes above the strike at any time in the year, $0.20 strikes, settles 31 Dec, Kalshi fee formula | **Real**, taken from the live contract |
| Diesel prices, 1994–2026 (EIA weekly retail; NY Harbor ULSD spot, heating-oil futures before 2006) | **Real** |
| Payouts | Real rules applied to real prices. They match all 16 real 2026 strikes: the 3 Kalshi has paid and the 13 it has not |
| January purchase price | **Modelled.** The contract did not exist in January. We use a fair-value model fitted on 2005–2021 (so in-sample for those replay years), plus the median markup of 1,289 real Kalshi yearly-contract asks (diesel and gasoline pooled, which is dearer than diesel alone), plus the fee. Against all 1,167 real quotes on the diesel contract the correlation is 0.91, and real asks sit a median 0.9¢ above the model |

## What owner-operators do today (evidence)

No survey measures owner-operators' savings or borrowing directly. The closest evidence:

| Finding | Source |
|---|---|
| Only **52%** of OOIDA members could add a fuel surcharge to their rates in 2024 (1,023 responses); 48% of 149 in 2023 | OOIDA Freight Rate Surveys 2024, 2023 |
| **44%** of 644 carriers (mostly one-truck owner-operators) could not keep operating beyond 30 days if payments stopped | Truckstop/Bloomberg Intelligence Q2 2026 |
| Factoring (selling invoices for cash now, average fee 3%): **28–36%** of OOIDA members with their own authority; **51–79%** in Truckstop's surveys | OOIDA 2022 member survey, 2023 FRS; Truckstop 2023 (n=500), Q2 2026 |
| Factoring fuel advances cost 1–5% per advance | FreightWaves, Altline |
| Among U.S. small firms under financial strain: 36% took on debt, 24% paid late, about half used personal funds or reserves | Federal Reserve Small Business Credit Survey 2026 (all industries) |
| In the 2026 spike: pickier about loads, sold or parked trucks, skipped home time, added surcharges where possible, left the industry | AP (Nov 2026), OPIS (Jun 2026) |
| 66% of 500 owner-operators look for fuel-efficient routes | Truckstop/Censuswide 2023 |
| Hedging is almost absent: smallest NYMEX ULSD contract is 42,000 gal (2.6 truck-years) with $14–28k margin; K-Ratio's small-carrier program collapsed in 2021; newest small-fleet offer is a buying group (Jul 2026), not a price cap | CME/Barchart; FreightWaves; LRG GPO |

**What this means for the baselines.**
- The typical trucker is the "no cover" case: little cash, so they absorb the spike and borrow. Our
  credit model costs that borrowing at 24% APR.
- Saving the same $269 a month is the stronger baseline, though few do it. The saver starts the same
  day as FuelGuard and never spends the money on anything else, so it is a best case.
- FuelGuard beats both.
- **To verify:** trucker interviews and a short survey (next step).

## Results (2001–2026, $269 a month)

| Strategy | Bad months | Spike years | Worst month | Worst 5% of months | Borrowed on credit | Interest |
|---|---|---|---|---|---|---|
| No cover | 4.8% | 18.1% | $2,566 | $3,573 | $7,399 | $680 |
| Savings, spent each year | 4.8% | 18.1% | $2,566 | $3,583 | $7,240 | $682 |
| Saving from 2001, kept (best case) | 1.6% | 6.0% | $3,071 | $4,125 | $2,903 | $107 |
| Kalshi weekly, as listed | 6.1% | 22.9% | $2,749 | $3,529 | – | – |
| Kalshi monthly, as listed | 6.4% | 24.1% | $2,856 | $3,372 | – | – |
| Kalshi yearly, bought in September | 5.8% | 21.7% | $2,802 | $3,476 | – | – |
| **FuelGuard** | **0.3%** | **1.2%** | **$3,814** | **$4,502** | **$219** | **$9** |
| *Reference: futures lock, no margin calls* | 0.0% | 0.0% | $4,279 | $4,614 | – | – |
| *Reference: on-time surcharge* | 0.0% | 0.0% | $4,324 | $4,780 | – | – |

**Actual prices, January 2022 – November 2026 (59 months).** Bad months: no cover 11, saving from
January 2022 7, Kalshi monthly 11, FuelGuard **3**. FuelGuard's worst month was $3,608 (no cover
$2,853). The trucker paid $15,858; the contracts paid $24,032, 74% of the $32,536 of take-home lost to
higher diesel.

## How we got there (same $269 a month at every step)

| Version | Bad months | Spike years | What it fixed |
|---|---|---|---|
| v0 Weekly / monthly contracts, as listed | 6.1% / 6.4% | 22.9% / 24.1% | They reset before the worst months |
| v1 Yearly contract, bought in September when listed | 5.8% | 21.7% | By then the spike is priced in: 32¢ back per $1 |
| v2 Bought in January, paid upfront, lump-sum payouts | 10.3% | 15.7% | Cheaper protection, but the $3,000 January bill makes every January a bad month |
| v3 + capped fuel card | 8.4% | 8.4% | Money arrives at the pump when prices are high |
| v4 + strike start tuned walk-forward | 8.7% | 9.6% | No hindsight |
| **v5 + monthly instalments (FuelGuard)** | **0.3%** | **1.2%** | Removes the January hit |

## Product metrics (the pitch numbers)

- **Cost:** $269 a month, fixed, including $14 of interest. $37 a month of it is load (above the
  contracts' fair value).
- **Worst case:** $3,227 in a year with no payout. That happened in 9 of 26 years.
- **How often it pays:** in 17 of 26 years, including all 7 spike years.
- **Spike years:** average payout $9,762, net +$6,576; payouts were 3.1× what the trucker paid that year
  (1.9× to 5.9×).
- **Calm years:** average payout $1,203, net −$2,023 ($169 a month).
- **Payback:** payouts returned 87% of the take-home lost to diesel rising above January's price.
- **Back per $1:** $1.09 over all years, at modelled prices.
- **90% intervals** (4,000 resampled histories):
  - bad months 0.3% [0.0–1.0];
  - improvement over no cover 4.2 points [0.6–9.1]; worst 5% of months +$872 [351–1,303];
  - against saving from the same start, 1.3 points [−0.3, +3.5] and +$353 [−165, +869]. FuelGuard had
    fewer bad months in 82% of histories, tied in 7%.
- **FuelGuard as a lender:** it advances about $3,200 per trucker per year and earns about $168 in
  interest. Payouts alone repay the advance in 9 of 26 years.
- **Market capacity:** one trucker needs about 1,000 contracts per strike, against a median of 19,375
  traded per strike in 2026. Taking 10–25% of that volume is room for 2–5 truckers today.

## Who should use futures instead

A futures price lock sized exactly to one truck beats FuelGuard only with cash on hand for margin
calls: about **$15,000** to match it ($10,000 gets 0.6% bad months). With no buffer it gets 8.4%, worse
than no cover. That size can't actually be bought. One real contract on one truck gives 8–9% bad months,
even with the full initial margin in hand. Futures make sense from **about three trucks and $20–40k of
liquid cash**. Below that, FuelGuard is the better tool.

## Kalshi's fuel markets (Kalshi API, to 5 Dec 2026)

| Market | Listed | Size |
|---|---|---|
| Diesel weekly / monthly | 2022 pilot (36 markets); relaunched Aug 2026 | 628 markets, 4.4M contracts |
| Gasoline weekly / monthly / daily (national) | from Oct 2023 | 169M contracts |
| Gasoline yearly high | 18 Sep 2023, 5 Jan 2024, 5 Nov 2024 (for 2025), 24 Mar 2026 | 2.3M contracts (2026) |
| **Diesel yearly high (`KXDIESELMAXY`)** | **4 Sep 2026** | 16 strikes, 318,607 contracts, open interest peak 121k, median spread 3¢ |

Traded diesel contracts went from 0.6M in September 2026 to 2.0M in November. Kalshi has listed its
yearly gasoline contract before the year started (Nov 2024 for 2025), so a December listing for diesel
is plausible.

## Robustness (bad months, 2001–2026; no cover 4.8%, saving 1.6%, FuelGuard 0.3%)

- **The setting.** Held fixed at 25¢ / 50¢ / 75¢ / $1.00 / $1.25: 2.3% / 1.3% / 0.0% / 0.3% / 1.9%. The
  worst month ranges from $2,297 to $4,266: at 25¢, 2026's long spike empties the card by September.
  At $1.50 and above the cover pays too rarely (5.1–8.4%); the rule never picks those.
- **Budget** 3–8% of take-home: 0.3–1.0%.
- **Region.** California / Gulf Coast / East Coast pump: 1.0% / 0.3% / 0.3% (no cover 4.5% / 6.4% / 4.5%).
- **Truck size.** 200 and 400 gallons a week: 0.3% each.
- **Each design choice is needed.** One January payment: 8.7%. Cash payouts instead of the card: 5.1%.
  Buying only once a spike has started: 6.1%.
- **Cheaper or dearer contracts.** 20% cheaper / 30% dearer: 1.3% / 1.3%.
- **Pass-through.** If no fuel rise reaches rates: FuelGuard 1.9%, saving 8.4%, no cover 11.3%. If 60%
  does: 1.0% / 0.3% / 2.6%.
- **Shifting instead of scaling.** Past years moved by a fixed dollar amount: FuelGuard 1.6%, saving
  0.0%, no cover 3.9%.
- **One split.** Tuned on 1996–2010 and tested on 2011–2026: FuelGuard 3.7% (walk-forward 0.5%), saving
  1.6%, no cover 6.3%.
- **Drop any one spike year.** FuelGuard stays at 0.0–0.3%; no cover at 2.7–5.0%.
- **Resampled histories.** FuelGuard has fewer bad months than no cover, every as-listed Kalshi strategy
  and yearly saving in 99–100% of them.

## 2027, priced today

On 30 Nov 2026 diesel was $5.47, with trailing volatility of 31% against a median of 9.6%. With the
strike start the rule picks for 2027 (75¢), $269 a month buys:
- strikes from $6.40 to $7.80, 1,005 contracts each, at asks of 44¢ down to 30¢;
- a 43% to 29% chance of each strike paying;
- a maximum payout of $8,040, and an expected payout at fair value of $2,849, against a $3,058 advance.

**Forward test.** If Kalshi lists the 2027 contract by January, record the real January asks against
the model, and paper-trade the whole product through 2027.

## Limits

- **No 2027 contract is listed yet.** The product only works if the contract is bought in January.
- **January prices are modelled,** and in-sample for 2005–2021. Long-shot strikes on Kalshi tend to be
  overpriced (Bürgi, Deng & Whelan).
- **Small counts.** FuelGuard's headline is 1 bad month in 311 (3 in 59 on actual prices).
- **The setting matters in long spikes.** At a 25¢ strike start the card would have run dry in
  September 2026 (worst month $2,297, below no cover's $2,566).
- **Calm decades cost money:** 2013–2020 paid back $5,008 of $25,808.
- **Region:** the contract settles on the national average. California is the weakest region.
- **Settlement data:** we use EIA weekly prices; Kalshi settles on AAA daily prices.
- **Simulation only.** No money was traded.

## Pipeline

```bash
pip install -r requirements.txt
python src/fetch_eia.py        # 1. EIA prices -> data/raw/
python src/fetch_kalshi.py     # 2. Kalshi markets and quotes -> data/raw/kalshi/
cd src
python calibrate.py            # 3. markup of real Kalshi asks over the model; model check -> results/calibration.json
python compare.py              # 4. the equal-budget study -> results/compare.json (~2 min)
python product.py              # 5. product metrics, iterations, credit, futures, Kalshi market, 2027 quote -> results/product.json
python savings_fair.py         # 6. saving from the same start; a new trucker's first 1/3/5 years -> results/savings_fair.json
python recent.py               # 7. actual 2022-2026 prices in dollars -> results/recent.json (needs compare.json)
python metrics.py              # 8. every metric, both test periods, robustness sweeps -> results/metrics.json (needs product.json)
python robust_extra.py         # 9. bootstrap intervals, rescaling and severity checks -> results/robust_extra.json
python compare_figures.py && python product_figures.py && python metrics_figure.py   # 10. figures -> paper/figures/
cd ../paper && tectonic fuelguard.tex                    # 11. paper (or pdflatex)
cd ../src && python build_platform.py                    # 12. platform -> docs/index.html
```

| File | Role |
|---|---|
| `src/data.py` | EIA weekly prices; `weekly_long()` extends spot back to 1994 with heating-oil futures |
| `src/model.py`, `src/backtest.py` | fair-value pricer (fitted 2005–2021), Kalshi fee, strike grids, weekly/monthly ladders |
| `src/calibrate.py` | markup of real Kalshi asks over the model, and the check against real yearly-diesel quotes |
| `src/clients.py` | the trucker: costs, income, fuel pass-through, optional surcharge |
| `src/cover.py` | yearly ladder, monthly instalments, capped fuel card |
| `src/compare.py` | the study: every strategy on one budget, walk-forward setting, scoring, spike years, robustness |
| `src/product.py` | iterations, credit model, futures threshold, term sheet, Kalshi market, 2027 quote and capacity |
| `src/savings_fair.py`, `src/recent.py` | saving from the same start, and the actual-price check |
| `src/metrics.py` | the evaluation metrics (see `paper/metrics.md`) for every benchmark, both test periods |
| `src/robust_extra.py` | bootstrap intervals, rescaling and severity checks |
| `archive/` | earlier phases (2022–2026 study, phase-1/2 dashboards, the $260/month contest); kept for reference, not part of these results |

## Sources

- AP, "Small US trucking firms are scrambling to survive mounting diesel costs," Nov 2026 ([ADN](https://www.adn.com/business-economy/2026/11/24/small-us-trucking-firms-are-scrambling-to-survive-mounting-diesel-costs/))
- OPIS, "[Iran-related diesel spikes squeeze independent truckers](https://www.opis.com/resources/energy-market-news-from-opis/iran-related-diesel-spikes-squeeze-independent-truckers/)," Jun 2026
- Transport Topics, [small trucking bankruptcies 2026](https://www.ttnews.com/articles/small-trucking-bankruptcies)
- ATRI, [Operational Costs of Trucking, 2026 update](https://truckingresearch.org/2026/07/new-atri-report-details-accelerating-costs-and-low-profitability-despite-cuts/); OOIDA Foundation; ATBS; DAT; UMTRI SWT-2016-12
- Fuel cards and advances: [Truckstop](https://truckstop.com/blog/impact-of-fuel-pricing/), [FreightWaves](https://www.freightwaves.com/news/diesel-price-shock-futures-soar-16-cents-amid-market-chaos), [FreightWaves on factoring costs](https://www.freightwaves.com/checkpoint/cost-of-factoring/), [Altline](https://altline.sobanco.com/fuel-advances/)
- Reserves: [RMS Truckers emergency fund guide](https://rmstruckers.com/blog/emergency-fund-guide/)
- Futures: [CME NY Harbor ULSD](https://www.cmegroup.com/misc/iframes/activetrader/etrade/products/energy/ny-harbor-ulsd-ho.html), [Barchart HO](https://www.barchart.com/futures/quotes/HO*0/profile); [K-Ratio collapse, FreightWaves](https://www.freightwaves.com/news/abrupt-closure-of-k-ratios-fuel-hedging-program-stuns-trucking-companies)
- Kalshi: [commodities volume hits $400M in 7 months](https://news.kalshi.com/p/kalshi-commodities-trading-volume-400-million); Bürgi, Deng & Whelan, "Makers and Takers," UCD WP25/19
- EIA weekly retail and daily spot prices; Kalshi public API
- Owner-operator evidence: [OOIDA 2024 Freight Rate Survey](https://www.ooida.com/wp-content/uploads/2025/01/2024-Freight-Rate-Survey-Final-Report.pdf), [OOIDA 2023 Freight Rate Survey](https://www.ooida.com/wp-content/uploads/2024/02/2023-Freight-Rate-Survey-FINAL.pdf), [OOIDA 2022 Owner-Operator Survey](https://www.ooida.com/wp-content/uploads/2022/05/2022-Owner-Operator-Survey.pdf), [Truckstop Q2 2026 carrier survey](https://truckstop.com/blog/owner-operator-freight-market-outlook-q2-2026/), [Truckstop/Censuswide 2023](https://truckstop.com/press-releases/truckstop-survey-reveals-high-job-satisfaction-by-owner-operators-despite-industry-challenges/), [Fed SBCS 2026](https://www.fedsmallbusiness.org/-/media/project/clevelandfedtenant/fsbsite/reports/2026/2026-report-on-employer-firms/2026-report-on-employer-firms.pdf), [Fuel Purchasing Alliance](https://www.transportationindustrynews.com/article/923657526-fuel-purchasing-alliance-launches-to-bring-actively-managed-fuel-procurement-to-small-and-mid-sized-fleets-lrg-gpo)
