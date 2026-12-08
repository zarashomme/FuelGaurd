# FuelGuard: Diesel-Price Protection for Owner-Operators on Kalshi's New Yearly Diesel Contract

**Customer.** A one-truck owner-operator who cannot charge a fuel surcharge and is too small for
futures. Today they absorb diesel spikes, float them on credit (business cards, factoring fuel
advances), or draw down savings.

**Product.** FuelGuard is built on Kalshi's yearly "how high will diesel get" contract
(`KXDIESELMAXY`), first listed on 4 September 2026. It adds three layers:

1. **Buy early.** Each January it buys a ladder of 8 strikes, $0.20 apart, starting a set amount above
   January's price. That amount is re-picked each year from past years only.
2. **Finance.** FuelGuard pays Kalshi upfront (about $3,060). The trucker repays in 12 monthly
   instalments at 10% APR, which comes to **$269 a month** (5% of take-home) with interest included.
3. **Deliver at the pump.** Payouts load a fuel card that pays the part of every fill-up above the
   strike start. Whatever is left on 31 December is paid out in cash.

**Result (2001–2026, every year replayed at today's prices).**
- Bad months (take-home 25% or more below normal) fall from **6.4% to 1.9%**. In spike years they fall
  from 24% to 7%.
- Credit borrowed to get through spikes falls by **60%** ($8,606 to $3,431, interest from $772 to $93).
- It ties a savings reserve built up over 25 years. In spike years it beats a reserve started up to
  5 years earlier (7.2% bad months against 12–25%).
- The most a trucker can lose in a year is the $3,227 they paid in, known in advance. That happened in
  9 of 26 years.

- **Paper (5 pages):** `paper/fuelguard.pdf`
- **Platform:** open `docs/index.html`. It works offline.
- **Numbers:** `results/compare.json` (the study), `results/product.json` (product metrics),
  `results/robust_extra.json` (bootstrap and other checks).

## What is real and what is modelled

| Input | Status |
|---|---|
| Contract rules: $1 if the AAA national diesel average goes above the strike at any time in the year, $0.20 strikes, settles 31 Dec, Kalshi fee formula | **Real**, taken from the live contract |
| Diesel prices, 1994–2026 (EIA weekly retail; NY Harbor ULSD spot, heating-oil futures before 2006) | **Real** |
| Payouts | Real rules applied to real prices. They match the status of all 16 real 2026 strikes |
| January purchase price | **Modelled.** The contract did not exist in January. We use a fair-value model fitted on 2005–2021, plus the median markup of real Kalshi asks, plus the fee. Against 1,222 real quotes the correlation is 0.91 and the median gap is 0.9¢ |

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
- The typical trucker is the "no cover" case: little cash, so they absorb the spike and borrow. Our credit model costs that borrowing at 24% APR.
- The 25-year savings reserve is a **best case** for a disciplined minority.
- FuelGuard beats the typical case and ties the best case.
- **To verify:** trucker interviews and a short survey (next step).

## Results (2001–2026, $269 a month)

| Strategy | Bad months | Spike years | Worst 5% of months | Borrowed on credit | Interest |
|---|---|---|---|---|---|
| No cover | 6.4% | 24.1% | $3,505 | $8,606 | $772 |
| Savings, spent each year | 6.4% | 24.1% | $3,507 | $8,574 | $813 |
| Savings reserve kept since 1996 (best case) | 1.9% | 7.2% | $4,030 | $2,827 | $115 |
| Kalshi as listed (monthly, renewed) | 6.1% | 21.7% | $3,295 | – | – |
| **FuelGuard** | **1.9%** | **7.2%** | **$3,956** | **$3,431** | **$93** |
| *Reference: on-time surcharge* | 0.3% | 1.2% | $4,505 | – | – |

## How we got there (same $269 a month at every step)

| Version | Bad months | Spike years | What it fixed |
|---|---|---|---|
| v0 Weekly / monthly contracts, as listed | 6.1% | 22.9% / 21.7% | They reset before the worst months |
| v1 Yearly contract, bought in September when listed | 6.4% | 22.9% | By then the spike is priced in: 32¢ back per $1 |
| v2 Bought in January, paid upfront, lump-sum payouts | 11.6% | 20.5% | Cheaper protection, but the $3,000 January bill makes every January a bad month |
| v3 + capped fuel card | 8.4% | 8.4% | Money arrives at the pump when prices are high |
| v4 + strike start tuned walk-forward | 8.7% | 9.6% | No hindsight; 25–75¢ above January is best |
| **v5 + monthly instalments (FuelGuard)** | **1.9%** | **7.2%** | Removes the January hit |

## Product metrics (the pitch numbers)

- **Cost:** $269 a month, fixed, including $14 of interest.
- **Worst case:** $3,227 in a year with no payout. That happened in 9 of 26 years.
- **How often it pays:** in 17 of 26 years, including all 7 spike years.
- **Spike years:** average payout $9,040, net +$5,854.
- **Calm years:** average payout $1,203, net −$2,023 ($169 a month).
- **Fuel rise covered:** 60% of a spike year's fuel-cost rise, after cost.
- **Back per $1:** $1.03 over all years, at modelled prices.
- **90% intervals** (4,000 resampled histories):
  - bad months 1.9% [0.3–3.9];
  - improvement over no cover 4.2 points [1.6–8.1];
  - worst 5% of months +$430 [206–556];
  - against the reserve, a tie (0.0 points [−1.9, +1.9]).
- **FuelGuard as a lender:** it advances about $3,200 per trucker per year and earns about $168 in
  interest. Payouts alone repay the advance in 9 of 26 years.
- **Market capacity:** one trucker needs about 900 contracts per strike, against a median of 19,375
  traded per strike in 2026. That is room for 2–5 truckers today.

## Who should use futures instead

A futures price lock sized exactly to one truck beats FuelGuard only with cash on hand for margin
calls: about **$5,000** to match it, and $10,000 to reach 0.6% bad months. With no buffer it gets 10.3%.
That size can't actually be bought. One real contract on one truck gives 10–11% bad months, even with
the full initial margin in hand. Futures make sense from **about three trucks and $20–40k of liquid
cash**. Below that, FuelGuard is the better tool.

## Kalshi's fuel markets (Kalshi API, to 5 Dec 2026)

| Market | Listed | Size |
|---|---|---|
| Diesel weekly / monthly | 2022 pilot (36 markets); relaunched Aug 2026 | 628 markets, 4.4M contracts |
| Gasoline weekly / monthly / daily | from Oct 2023 | 169M contracts |
| Gasoline yearly high | 18 Sep 2023, 5 Jan 2024, 5 Nov 2024 (for 2025), 24 Mar 2026 | 2.3M contracts (2026) |
| **Diesel yearly high (`KXDIESELMAXY`)** | **4 Sep 2026** | 16 strikes, 318,607 contracts, open interest peak 121k, median spread 3¢ |

Traded diesel contracts went from 0.6M in September 2026 to 2.0M in November. Kalshi has listed its
yearly gasoline contract before the year started (Nov 2024 for 2025), so a December listing for diesel
is plausible.

## Robustness

- **Cheaper or dearer contracts.** With contract prices 20% cheaper / 30% dearer, FuelGuard has 1.0% /
  1.9% bad months. At 30% dearer, mild bad months (15% bar) rise to 26%, against 19% with no cover.
- **Pass-through.** If no fuel rise reaches rates: FuelGuard 1.9%, reserve 9.3%, no cover 13.8%. If 60%
  does: 1.3% / 0.0% / 2.6%.
- **Shifting instead of scaling.** Past years moved by a fixed dollar amount: FuelGuard 1.3%, reserve
  0.0%, no cover 4.2%.
- **One split.** Tuned on 1996–2010 and tested on 2011–2026: FuelGuard 4.2% (walk-forward 3.1%), reserve
  1.0%, no cover 7.3%.
- **Drop any one spike year.** FuelGuard stays at 1.0–2.0%; no cover at 4.7–6.4%.
- **Resampled histories.** FuelGuard beats every as-listed Kalshi strategy and yearly saving in 98.5–100%
  of them.

## 2027, priced today

On 30 Nov 2026 diesel was $5.47, with trailing volatility of 31% against a median of 9.6%. At that
price, $269 a month buys:
- strikes from $6.00 to $7.40, 882 contracts each, at asks of 56¢ down to 34¢;
- a 51% to 33% chance of each strike paying;
- a maximum payout of $7,056, and an expected payout at fair value of $2,829, against a $3,057 advance.

**Forward test.** If Kalshi lists the 2027 contract by January, record the real January asks against
the model, and paper-trade the whole product through 2027.

## Limits

- **No 2027 contract is listed yet.** The product only works if the contract is bought in January.
- **January prices are modelled.** Long-shot strikes on Kalshi tend to be overpriced (Bürgi, Deng &
  Whelan).
- **Long spikes** can empty the card (2021, 2026). FuelGuard's worst month, October 2026 at $2,566, is
  close to no cover's $2,368.
- **Calm decades cost money:** 2013–2020 paid back little.
- **Region:** the contract settles on the national average. California is poorly covered.
- **Settlement data:** we use EIA weekly prices; Kalshi settles on AAA daily prices.
- **Simulation only.** No money was traded.

## Pipeline

```bash
pip install -r requirements.txt
python src/fetch_eia.py        # 1. EIA prices -> data/raw/
python src/fetch_kalshi.py     # 2. Kalshi markets and quotes -> data/raw/kalshi/
cd src
python calibrate.py            # 3. markup of real Kalshi asks over the model
python compare.py              # 4. the equal-budget study -> results/compare.json (~1 min)
python product.py              # 5. product metrics, baselines, futures, Kalshi market, 2027 quote -> results/product.json
python savings_fair.py         # 6. savings started the same day as FuelGuard; credit needed -> results/savings_fair.json
python recent.py               # 7. actual 2022-2026 prices in dollars -> results/recent.json
python metrics.py              # 8. every metric, both test periods, robustness sweeps -> results/metrics.json (needs product.json)
python robust_extra.py         # 9. bootstrap intervals, rescaling and severity checks -> results/robust_extra.json
python compare_figures.py && python product_figures.py && python metrics_figure.py   # 10. figures -> paper/figures/
cd ../paper && pdflatex fuelguard.tex                     # 11. paper
cd ../src && python build_platform.py                     # 12. platform -> docs/index.html
```

| File | Role |
|---|---|
| `src/data.py` | EIA weekly prices; `weekly_long()` extends spot back to 1994 with heating-oil futures |
| `src/model.py`, `src/backtest.py` | fair-value pricer (fitted 2005–2021), Kalshi fee, strike grids |
| `src/clients.py` | the trucker: costs, income, fuel pass-through, optional surcharge |
| `src/cover.py` | yearly ladder, monthly instalments (`pay=`), capped fuel card |
| `src/compare.py` | the study: every strategy on one budget, walk-forward, savings, robustness |
| `src/product.py` | iterations, current-practice baselines incl. credit, futures threshold, term sheet, Kalshi market, 2027 quote |
| `src/metrics.py`, `src/savings_fair.py`, `src/recent.py` | the evaluation metrics (see `paper/metrics.md`), fair savings baseline, actual-price check |
| `src/robust_extra.py` | bootstrap intervals, rescaling and severity checks |
| `src/compare_check.py` | earlier 2022–2026 contest ($260/month, tuned on 2006–2021); superseded, kept for reference |
| `src/study.py`, `src/figures.py` | earlier phase (2022–2026 only); kept for reference |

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
