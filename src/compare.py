"""The FuelGuard study: one budget, every way of spending it, 2001-2026.

Question  With the same monthly budget, does FuelGuard protect an owner-operator who cannot pass fuel
          costs on better than buying Kalshi's contracts as listed, or simply saving the money?
Trucker   the no-surcharge owner-operator in clients.py (308 gal/week, 2025 costs and income).
Budget    5% of 2025 take-home, $269 a month. FuelGuard: the trucker repays the January purchase in 12
          monthly instalments at 10% APR, interest included in the $269. Kalshi as listed: the same
          yearly amount spread over the year's weeks. Savings: the same amount put aside each week,
          starting the same day as FuelGuard (January 2001). Futures and an on-time surcharge cost
          nothing up front and are references only.
Years     every calendar year 1996-2026. Each year is replayed on today's trucker: the whole price
          history is rescaled so that January of that year sits at the 2025 average diesel price
          ($3.66). The year's price moves are real; only the level moves. (Without this, the
          trucker's 2025 pay makes every year before 2022 look harmless.)
Tuning    FuelGuard has one setting, how far above January's price its strikes start. Each year it
          is picked from earlier years only (walk-forward), by the headline measure (share of bad
          months, ties broken by the worst 5% of months). 1996-2000 are training only; results are
          reported for 2001-2026.
Prices    the fair-value model (fitted on 2005-2021, so in-sample for those replay years), plus the
          markup measured on real Kalshi quotes, plus Kalshi's fee formula.
Scoring   monthly take-home, every month put on an average-length (52/12-week) basis (see monthly()).
          A bad month is 15/20/25/30% below a normal 2025 month; the headline uses 25%. A spike year
          is one in which diesel rises 30%+ above its January price (see spike_years()).

Writes results/compare.json.
"""
import json
import os
import time

import numpy as np
import pandas as pd

import backtest as B
import clients as C
import cover as V
import data

ROOT = os.path.join(os.path.dirname(__file__), "..")
YEARS = list(range(1996, 2027))
EVAL_FROM = 2001
EVAL = list(range(EVAL_FROM, 2027))
HALVES = {"2001-2010": list(range(2001, 2011)), "2011-2026": list(range(2011, 2027))}
P_TODAY = C.P_2025
BUDGET_SHARE = 0.05
BARS = (0.30, 0.25, 0.20, 0.15)
HEAD_BAR = 0.25
STRIKES = (0.25, 0.50, 0.75, 1.00, 1.25, 1.50, 2.00, 2.50)
BUY_MONTHS = (1, 3, 5, 7, 9, 11)
FUND_YEARS = (0.5, 1, 1.5, 2, 3, 4, 5, 6, 8)
T = C.TRUCKERS["trucker"]

NAMES = {
    "none": "No hedge",
    "weekly": "Weekly Kalshi contracts, renewed weekly",
    "monthly": "Monthly Kalshi contracts, renewed monthly",
    "sept": "Yearly contract bought in September (when Kalshi listed it)",
    "jan_lump": "Yearly contract bought in January, paid as lump sums",
    "fuelguard": "FuelGuard: yearly contract bought in January, paid through the capped card",
    "save_yearly": "Savings, spent or cashed out each year",
    "save_reserve": "Savings, $269 a month from January 2001 (same start as FuelGuard), kept year to year",
    "futures": "Futures price lock, right-sized, no margin calls (benchmark)",
    "futures_margin": "Futures price lock, right-sized, daily margin (benchmark)",
    "surcharge": "On-time fuel surcharge (reference)",
}


def normal_month(c):
    return C.TAKEHOME_2025_WK * 52 / 12 * c["gal_wk"] / C.GAL_WK


def budget_year(c):
    return BUDGET_SHARE * C.TAKEHOME_2025_WK * 52 * c["gal_wk"] / C.GAL_WK


# ---------------------------------------------------------------- strategies (one year each)

def year_frame(raw, Y):
    """Full history rescaled so that January of year Y is at today's price."""
    return raw * (P_TODAY / raw.diesel_us[raw.index.year == Y].iloc[0])


def at_budget(o, bud):
    """Scale a lump-payout strategy to the budget (premiums and payouts are linear in contracts)."""
    spend = float((o.premium + o.fees).sum())
    if spend <= 0:
        return o
    o = o.copy()
    for col in ("premium", "fees", "fair", "payout"):
        o[col] *= bud / spend
    o["hedged"] = o.unhedged - o.premium - o.fees + o.payout
    return o


def yearly_lump(df, pr, c, Y, t0, d):
    """Yearly 'how high' contracts bought at t0, strikes from January's price + d, lump-sum payouts."""
    wk = df.index[df.index.year == Y]
    o = V.run_cover(df, pr, c, rule=None, start_year=Y, end=f"{Y}-12-31").copy()
    S = df.diesel_us
    qt = V.quote(df, pr, t0, d, c["gal_wk"], ref=S.loc[wk[0]])
    o["premium"], o["fees"], o["fair"] = qt["cost"] / len(wk), qt["fee"] / len(wk), qt["fair"] / len(wk)
    path = S.loc[t0:wk[-1]]
    for K in qt["strikes"]:
        hit = path[path > K]
        if len(hit):
            o.loc[hit.index[0], "payout"] += qt["q"]
    o["hedged"] = o.unhedged - o.premium - o.fees + o.payout
    return at_budget(o, budget_year(c))


FG_PAY = "monthly"     # how the trucker pays FuelGuard: "monthly" (the product), "upfront", "accrual"


def finance_factor(pay, apr=V.FINANCE_APR, n=12):
    """Total the trucker repays per $1 of premium FuelGuard advances in January."""
    if pay != "monthly" or apr <= 0:
        return 1.0
    r = apr / 12
    return n * r / (1 - (1 + r) ** -n)


def fuelguard(df, pr, c, Y, d, pay=None):
    """Yearly contracts bought in January, strikes from January + d, paid through the price-cap
    fuel card (pays the pump price above January + d, anything left is cashed out in December).
    FuelGuard pays Kalshi in January; the trucker repays in 12 monthly instalments at FINANCE_APR.
    The ladder is sized so that everything the trucker pays, interest included, equals the budget."""
    pay = pay or FG_PAY
    t0 = df.index[df.index.year == Y][0]
    qt = V.quote(df, pr, t0, d, c["gal_wk"])
    cov = budget_year(c) / ((qt["cost"] + qt["fee"]) * finance_factor(pay))
    return V.run_cover(df, pr, c, rule=dict(kind="fixed", x=d), start_year=Y, end=f"{Y}-12-31", coverage=cov,
                       pay=pay)


def ladder(df, pr, c, Y, market, width):
    spec = dict(kind="ladder", market=market, deductible=0.0, width=width)
    return at_budget(B.run_strategy(df, pr, c, c["index"], spec, start=f"{Y}-01-01", end=f"{Y}-12-31"), budget_year(c))


def futures(df, c, Y, margin):
    """Right-sized January price lock on NY Harbor ULSD; spot stands in for the futures curve."""
    o = V.run_cover(df, None, c, rule=None, start_year=Y, end=f"{Y}-12-31").copy()
    wk = o.index
    W = df.ulsd_nyh.loc[wk]
    if margin:     # whole remaining position marked to market weekly
        o["payout"] = c["gal_wk"] * np.arange(len(wk), 0, -1) * W.diff().fillna(0).values
    else:          # each week's slice settles when that week's fuel is bought
        o["payout"] = c["gal_wk"] * (W - W.iloc[0]).values
    o["premium"] = 0.0
    o["fees"] = 0.0
    o.iloc[0, o.columns.get_loc("fees")] = c["gal_wk"] * len(wk) * B.FUT_COST_PER_GAL
    o["hedged"] = o.unhedged - o.fees + o.payout
    return o


def savings(base, c, start_year, carry=True, cap=None):
    """Put the budget aside weekly and draw it to pay fuel cost above January's price.
    carry=False: spent or cashed out each December. cap: stop saving once the fund holds this much."""
    x = pd.concat([f for y, f in base.items() if y >= start_year])
    dep = budget_year(c) / 52
    yr = x.index.year.values
    year_end = np.r_[yr[1:] != yr[:-1], True]
    bal, pay, put_, bals = 0.0, np.zeros(len(x)), np.zeros(len(x)), np.zeros(len(x))
    for i, s in enumerate(x.shortfall.values):
        put = dep if (cap is None or bal + dep <= cap) else max(0.0, cap - bal)
        bal += put
        d = bal if (year_end[i] and not carry) else min(bal, s)
        bal -= d
        pay[i], put_[i], bals[i] = d, put, bal
    o = x.copy()
    o["premium"], o["fees"], o["payout"], o["balance"] = put_, 0.0, pay, bals
    o["hedged"] = o.unhedged - put_ + pay
    return {y: g for y, g in o.groupby(o.index.year)}


def simulate(raw, c=T, price_mult=1.0, extras=True):
    """Every strategy, every year, for trucker c. Returns {key: {year: weekly frame}}."""
    R = {k: {} for k in ("none", "weekly", "monthly", "sept", "jan_lump", "futures", "futures_margin", "surcharge")}
    R.update({f"fg{d:.2f}": {} for d in STRIKES})
    timing = []
    for Y in YEARS:
        df = year_frame(raw, Y)
        pr = B.Pricer(df)
        if price_mult != 1.0:
            ask = pr.ask
            pr.ask = lambda g, f, a=ask: np.clip(a(g, f) * price_mult, 0.01, 0.99)
        base = V.run_cover(df, pr, c, rule=None, start_year=Y, end=f"{Y}-12-31")
        R["none"][Y] = base
        for d in STRIKES:
            R[f"fg{d:.2f}"][Y] = fuelguard(df, pr, c, Y, d)
        if not extras:
            continue
        wk = base.index
        R["weekly"][Y] = ladder(df, pr, c, Y, "diesel_weekly", 0.20)
        R["monthly"][Y] = ladder(df, pr, c, Y, "diesel_monthly", 0.60)
        R["sept"][Y] = yearly_lump(df, pr, c, Y, wk[wk.month >= 9][0], 0.75)
        R["jan_lump"][Y] = yearly_lump(df, pr, c, Y, wk[0], 0.75)
        R["futures"][Y] = futures(df, c, Y, margin=False)
        R["futures_margin"][Y] = futures(df, c, Y, margin=True)
        R["surcharge"][Y] = V.run_cover(df, pr, C.trucker(surcharge=True), rule=None, start_year=Y, end=f"{Y}-12-31")
        for mth in BUY_MONTHS:      # the same yearly contract, bought later in the year
            t0 = wk[wk.month >= mth][0]
            qt = V.quote(df, pr, t0, 0.75, c["gal_wk"], ref=df.diesel_us.loc[wk[0]])
            path = df.diesel_us.loc[t0:wk[-1]]
            timing.append(dict(year=Y, buy_month=mth, cost=qt["cost"] + qt["fee"],
                               payout=qt["q"] * sum(1 for K in qt["strikes"] if (path > K).any()),
                               loss=float(base.shortfall.sum()), loss_after=float(base.shortfall.loc[t0:].sum())))
    R = {k: v for k, v in R.items() if v}
    R["save_yearly"] = savings(R["none"], c, YEARS[0], carry=False)
    R["save_reserve"] = savings(R["none"], c, EVAL_FROM, carry=True)     # same start as FuelGuard
    return R, timing


# ---------------------------------------------------------------- scoring

SCALE_MONTHS = True    # put every month on an average-length (52/12-week) basis; see monthly()


def monthly(o):
    """Monthly totals. Each weekly row is one week of driving, assigned to the month its week starts
    in, so a month holds 4 or 5 weeks. A normal month is an average-length month (52/12 weeks), so
    unscaled, every 4-week month starts 8% below normal before fuel does anything. With SCALE_MONTHS,
    the trucker's operating take-home is scaled to 52/12 weeks; the cover's own cash flows (premium,
    fees, financing, payouts) are kept exactly as paid."""
    cols = [k for k in ("unhedged", "hedged", "premium", "fees", "finance", "payout", "shortfall") if k in o]
    g = o.groupby(o.index.to_period("M"))
    m = g[cols].sum()
    if SCALE_MONTHS:
        op = m.unhedged * (52 / 12) / g.size()
        m["hedged"] = op + (m.hedged - m.unhedged)
        m["unhedged"] = op
    return m


def cat(runs, years):
    return pd.concat([runs[y] for y in years if y in runs])


def score(o, normal):
    m = monthly(o)
    n = len(m)
    k = max(1, int(np.ceil(0.05 * n)))
    spend = float((m.premium + m.fees + (m.finance if "finance" in m else 0.0)).sum())
    paid = float(m.payout.sum())
    r = dict(months=n, avg=float(m.hedged.mean()), worst=float(m.hedged.min()),
             worst5=float(m.hedged.nsmallest(k).mean()), spend_month=spend / n,
             net_cost_month=(spend - paid) / n, back_per_dollar=paid / spend if spend > 0 else None)
    for b in BARS:
        r[f"bad{int(round(b * 100))}"] = float((m.hedged < (1 - b) * normal).mean())
    return r


def walk_forward(R, normal, years=EVAL):
    """Each year, the strike setting with the fewest bad months (ties: best worst-5%) in earlier years."""
    picks = {}
    for Y in years:
        tr = [y for y in YEARS if y < Y]
        best = max(STRIKES, key=lambda d: (-round(score(cat(R[f"fg{d:.2f}"], tr), normal)[f"bad{int(HEAD_BAR * 100)}"], 6),
                                           score(cat(R[f"fg{d:.2f}"], tr), normal)["worst5"]))
        picks[Y] = best
    return picks, {Y: R[f"fg{picks[Y]:.2f}"][Y] for Y in years}


SPIKE_RISE = 0.30
_PRICES = None


def spike_years(R, normal, years):
    """A spike year: national diesel rises 30%+ above its January price at some point in the year.
    Defined on prices alone, so it does not depend on any strategy's outcome. 1996-2026 has 8
    (1999, 2004, 2005, 2007, 2008, 2021, 2022, 2026); the next-highest year rose 28%."""
    global _PRICES
    if _PRICES is None:
        _PRICES = data.weekly_long().diesel_us
    out = []
    for y in years:
        S = _PRICES[_PRICES.index.year == y]
        if len(S) and S.max() / S.iloc[0] - 1 >= SPIKE_RISE:
            out.append(y)
    return out


def rnd(x):
    if isinstance(x, dict):
        return {k: rnd(v) for k, v in x.items()}
    if isinstance(x, (list, tuple)):
        return [rnd(v) for v in x]
    if isinstance(x, (float, np.floating)):
        return None if not np.isfinite(x) else (round(float(x), 6) if abs(x) < 10 else round(float(x), 2))
    if isinstance(x, np.integer):
        return int(x)
    return x


# ---------------------------------------------------------------- main

def main():
    t0 = time.time()
    raw = data.weekly_long()
    R, timing = simulate(raw)
    nm = normal_month(T)
    picks, R["fuelguard"] = walk_forward(R, nm)
    spikes = spike_years(R, nm, EVAL)
    calm = [y for y in EVAL if y not in spikes]
    print("simulated", round(time.time() - t0), "s; spike years", spikes, flush=True)

    order = ["none", "weekly", "monthly", "sept", "jan_lump", "fuelguard", "save_yearly", "save_reserve",
             "futures", "futures_margin", "surcharge"]
    table = {}
    for k in order:
        e = {lbl: score(cat(R[k], ys), nm) for lbl, ys in (("all", EVAL), ("spike", spikes), ("calm", calm))}
        if k.startswith("futures"):
            for v in e.values():
                v.update(spend_month=None, back_per_dollar=None)
        if k.startswith("save"):    # the money is still the trucker's: no cost, no payback ratio
            for v in e.values():
                v.update(net_cost_month=None, back_per_dollar=None)
        table[k] = dict(name=NAMES[k], **e)

    # strike setting: the one design choice, in each half and in spike years
    strike_curve = []
    for d in STRIKES:
        row = dict(strike=d)
        for lbl, ys in (("all", EVAL), ("spike", spikes), *HALVES.items()):
            s = score(cat(R[f"fg{d:.2f}"], ys), nm)
            row[lbl] = dict(bad25=s["bad25"], bad15=s["bad15"], worst5=s["worst5"], back_per_dollar=s["back_per_dollar"])
        strike_curve.append(row)

    # why the best setting shifts: in each spike year, when is the worst month and is the card empty by then
    card_timing = []
    for Y in spike_years(R, nm, YEARS):
        row = dict(year=Y, no_hedge_worst_month=str(monthly(R["none"][Y]).unhedged.idxmin()))
        for d in (0.25, 0.50, 0.75):
            o = R[f"fg{d:.2f}"][Y]
            m = monthly(o)
            wm = m.hedged.idxmin()
            before = o.card[o.index.to_period("M") < wm]
            row[f"jan+{d:.2f}"] = dict(worst_month=str(wm), worst=float(m.hedged.min()),
                                      card_left_at_start_of_worst_month=float(before.iloc[-1]) if len(before) else 0.0)
        card_timing.append(row)

    # timing curve
    tm = pd.DataFrame(timing)
    curve = []
    for mth in BUY_MONTHS:
        row = dict(buy_month=mth)
        for lbl, ys in (("spike", spikes), ("calm", calm)):
            g = tm[(tm.buy_month == mth) & tm.year.isin(ys)]
            row[lbl] = dict(cost=float(g.cost.mean()), payout=float(g.payout.mean()),
                            share_of_loss_offset=float((g.payout - g.cost).sum() / g.loss.sum()),
                            loss_still_ahead=float(g.loss_after.sum() / g.loss.sum()))
        curve.append(row)

    # savings: how big a fund does it take to match FuelGuard; how the uncapped reserve behaves
    fg_all = score(cat(R["fuelguard"], EVAL), nm)
    fund = []
    for fy in FUND_YEARS:
        s = score(cat(savings(R["none"], T, EVAL_FROM, cap=fy * budget_year(T)), EVAL), nm)
        fund.append(dict(years_of_budget=fy, dollars=fy * budget_year(T), bad25=s["bad25"], worst5=s["worst5"],
                         matches_fuelguard=bool(s["bad25"] <= fg_all["bad25"] and s["worst5"] >= fg_all["worst5"])))
    res = cat(R["save_reserve"], EVAL)
    balance = {int(y): float(v) for y, v in res.balance.groupby(res.index.year).last().items()}
    per_spike = []
    for Y in spike_years(R, nm, YEARS):
        def bw(o):
            m = monthly(o)
            return dict(bad25=float((m.hedged < 0.75 * nm).mean()), worst=float(m.hedged.min()))
        row = dict(year=Y, no_hedge=bw(R["none"][Y]))
        for lead in (0, 2, 5):
            if Y - lead >= YEARS[0]:
                row[f"savings_started_{lead}y_before"] = bw(savings(R["none"], T, Y - lead)[Y])
        row["fuelguard"] = bw(R["fuelguard"][Y]) if Y in R["fuelguard"] else None
        row["fuelguard_jan+0.50"] = bw(R["fg0.50"][Y])
        per_spike.append(row)

    # robustness
    rob = {}
    rng = np.random.default_rng(1)        # same seed and draws as robust_extra.py, so the shares match
    rivals = ["none", "weekly", "monthly", "sept", "jan_lump", "save_yearly", "save_reserve"]
    by = {k: {y: monthly(R[k][y]) for y in EVAL} for k in ["fuelguard"] + rivals}
    wins = {r: [0, 0] for r in rivals}
    NB = 4000
    for _ in range(NB):
        ys = rng.choice(EVAL, len(EVAL))
        sc = {}
        for k in ["fuelguard"] + rivals:
            m = pd.concat([by[k][y] for y in ys])
            sc[k] = ((m.hedged < 0.75 * nm).mean(), m.hedged.nsmallest(max(1, int(np.ceil(0.05 * len(m))))).mean())
        for r in rivals:
            wins[r][0] += sc["fuelguard"][0] < sc[r][0]
            wins[r][1] += sc["fuelguard"][1] > sc[r][1]
    rob["resampled_years_share_fuelguard_better"] = {r: dict(bad25=a / NB, worst5=b / NB) for r, (a, b) in wins.items()}
    rob["drop_one_spike_year"] = {str(y): {k: {m: score(cat(R[k], [x for x in EVAL if x != y]), nm)[m] for m in ("bad25", "worst5")}
                                           for k in ["fuelguard"] + rivals} for y in spikes}
    # single split instead of walk-forward: tune on 1996-2010, test 2011-2026
    tr, te = list(range(1996, 2011)), HALVES["2011-2026"]
    d_split = max(STRIKES, key=lambda d: (-round(score(cat(R[f"fg{d:.2f}"], tr), nm)["bad25"], 6),
                                         score(cat(R[f"fg{d:.2f}"], tr), nm)["worst5"]))
    rob["train_test_split"] = dict(train=[1996, 2010], test=[2011, 2026], strike=d_split,
                                   test_scores={k: score(cat(R[k], te), nm) for k in
                                                ["none", "monthly", "sept", "jan_lump", "save_reserve", "fuelguard"]}
                                   | {"fuelguard_split": score(cat(R[f"fg{d_split:.2f}"], te), nm)})
    # pricing and trucker variations: re-run, re-tune, compare with no hedge and the reserve
    var = {}
    for lbl, kw in (("premiums x0.8", dict(price_mult=0.8)), ("premiums x1.3", dict(price_mult=1.3)),
                    ("no fuel pass-through into rates", dict(c=C.trucker(catchup_share=0.0))),
                    ("60% fuel pass-through", dict(c=C.trucker(catchup_share=0.6))),
                    ("250 gal/week", dict(c=C.trucker(gal_wk=250))), ("400 gal/week", dict(c=C.trucker(gal_wk=400)))):
        c = kw.get("c", T)
        Rx, _ = simulate(raw, extras=lbl.startswith("premiums"), **kw)
        n2 = normal_month(c)
        _, Rx["fuelguard"] = walk_forward(Rx, n2)
        keys = ["none", "fuelguard", "save_reserve"] + (["monthly", "jan_lump"] if "monthly" in Rx else [])
        var[lbl] = {k: {m: score(cat(Rx[k], EVAL), n2)[m] for m in ("bad25", "bad15", "worst5")} for k in keys}
        print("variation", lbl, round(time.time() - t0), "s", flush=True)
    rob["variations"] = var

    # monthly paths for the platform: every year, the main strategies, plus the price path
    plat = {}
    for k in ("none", "monthly", "sept", "fuelguard", "save_reserve", "surcharge"):
        plat[k] = {str(y): [round(float(v)) for v in monthly(R[k][y]).hedged] for y in R[k]}
    fgm = {str(y): dict(cost=round(float((R["fuelguard"][y].premium + R["fuelguard"][y].fees + R["fuelguard"][y].finance).sum())),
                        payout=round(float(R["fuelguard"][y].payout_raw.sum())),
                        card=[round(float(v)) for v in R["fuelguard"][y].card.groupby(R["fuelguard"][y].index.to_period("M")).last()])
           for y in R["fuelguard"]}
    price = {}
    for y in YEARS:
        p = year_frame(raw, y).diesel_us
        p = p[p.index.year == y]
        price[str(y)] = [round(float(v), 3) for v in p.groupby(p.index.month).mean()]

    out = dict(meta=dict(generated=time.strftime("%Y-%m-%d"), results_years=[EVAL_FROM, 2026], training_only=[1996, EVAL_FROM - 1],
                         budget_month=budget_year(T) / 12, budget_year=budget_year(T), normal_month=nm,
                         price_level=P_TODAY, bars=BARS, headline_bar=HEAD_BAR, spike_years=spikes,
                         spike_years_all=spike_years(R, nm, YEARS), gal_wk=T["gal_wk"], strikes=STRIKES,
                         names=NAMES),
               table=table, fuelguard_strike_by_year={str(k): v for k, v in picks.items()},
               strike_curve=strike_curve, card_timing=card_timing, timing_curve=curve,
               savings=dict(fund_size=fund, reserve_balance_end_of_year=balance, per_spike_year=per_spike),
               robustness=rob, platform=dict(hedged=plat, fuelguard=fgm, price=price))
    json.dump(rnd(out), open(os.path.join(ROOT, "results", "compare.json"), "w"), indent=1)
    print("done", round(time.time() - t0), "s")
    return out


if __name__ == "__main__":
    main()
