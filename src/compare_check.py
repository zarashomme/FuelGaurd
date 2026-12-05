"""Equal-budget contest: which way of protecting a no-surcharge owner-operator works best?

Every strategy gets the same trucker, the same weekly prices and the same budget, $260 a month
($3,120 a year). Any free setting is tuned on 2006-2021 only (best average of the worst 5% of
months, within budget) and then scored on Jan 2022 - Nov 2026, which it never saw.

  1 No hedge
  2 Savings      put $260/month into a fuel reserve (capped at one year of deposits, the same cash
                 FuelGuard ties up); withdraw at the pump when diesel is above a trigger over
                 January's price. Money left in the account is still the trucker's.
  3 Futures      a January strip of diesel futures (NY Harbor ULSD) on part of the year's gallons,
                 settled week by week; sized as if fractional contracts existed. No premium, but
                 losses when prices fall, and margin calls.
  4 Kalshi today the weekly / monthly diesel contracts Kalshi lists, renewed each period, sized to
                 spend the budget.
  5 Kalshi annual the proposed contract: annual "how high" ladder bought in January + price-cap card
                 (synthetic: Kalshi has never listed it before the year starts).

Also: purchase-timing curve (buy the annual cover in Dec .. Jul), drop-a-spike-year checks,
a year-block bootstrap, and expected vs realised payouts (how much of the loss was a surprise).
Writes results/compare.json.
"""
import json
import math
import os
import time

import numpy as np
import pandas as pd

import backtest as B
import clients as C
import cover as V
import data

ROOT = os.path.join(os.path.dirname(__file__), "..")
BUDGET_M = 260.0
BUDGET_Y = BUDGET_M * 12
TRAIN = ("2006-01-01", "2021-12-31")
TEST = ("2022-01-01", "2026-11-30")
FULL = ("2006-01-01", "2026-11-30")
X_BUDGET = BUDGET_Y / (C.TAKEHOME_2025_WK * 52)          # budget rule share giving $3,120 a year
NORMAL = C.TAKEHOME_2025_WK * 52 / 12


# ------------------------------------------------------------------ scoring

def score(o, start, end, drop_years=()):
    o = o[(o.index >= start) & (o.index <= end)]
    if drop_years:
        o = o[~o.index.year.isin(drop_years)]
    m = o.groupby(o.index.to_period("M"))[["unhedged", "hedged", "spend", "received", "shortfall"]].sum()
    n = len(m)
    k = max(1, math.ceil(0.05 * n))
    end_bal = float(o["balance"].iloc[-1]) if "balance" in o else 0.0
    return dict(
        worst=float(m.hedged.min()), worst_none=float(m.unhedged.min()),
        cvar=float(m.hedged.nsmallest(k).mean()), cvar_none=float(m.unhedged.nsmallest(k).mean()),
        bad=float((m.hedged < 0.75 * NORMAL).mean()), bad_none=float((m.unhedged < 0.75 * NORMAL).mean()),
        spend_m=float(m.spend.sum() / n),
        received=float(m.received.sum()),
        covered=float(m.received.sum() / m.shortfall.sum()) if m.shortfall.sum() > 0 else float("nan"),
        # net cost per month: what the strategy took out of take-home on average, counting money
        # still sitting in a savings account at the end as the trucker's
        net_cost_m=float((m.unhedged.sum() - m.hedged.sum() - end_bal) / n),
        end_balance=end_bal,
        months=n,
    )


def base_frame(df, c):
    o = V.run_cover(df, None, c, rule=None)
    o["spend"] = 0.0
    o["received"] = 0.0
    return o


# ------------------------------------------------------------------ strategies

def s_savings(df, c, start_year=2006, trigger=0.0, cap_years=1.0, pump="diesel_us", base=None):
    o = (base if base is not None else base_frame(df, c)).copy()
    o = o[o.index.year >= start_year]
    idx = o.index
    P = df[pump].reindex(idx)
    pjan = df[pump].groupby(df.index.year).transform("first").reindex(idx)
    due = (c["gal_wk"] * (P - pjan - trigger).clip(lower=0)).values
    dep_wk = BUDGET_Y / 52
    cap = cap_years * BUDGET_Y if cap_years else np.inf
    bal = 0.0
    spend, rec, bals = np.zeros(len(o)), np.zeros(len(o)), np.zeros(len(o))
    for i in range(len(o)):
        d = min(dep_wk, max(0.0, cap - bal))        # stop depositing once the reserve is full
        bal += d
        w = min(bal, due[i])
        bal -= w
        spend[i], rec[i], bals[i] = d, w, bal
    o["spend"], o["received"], o["balance"] = spend, rec, bals
    o["hedged"] = o.unhedged - o.spend + o.received
    return o


def s_futures(df, c, ratio=0.5, base=None):
    """January strip on `ratio` of each week's gallons, each week's slice settling that week."""
    o = (base if base is not None else base_frame(df, c)).copy()
    F = df["ulsd_nyh"].reindex(o.index)
    f0 = df["ulsd_nyh"].groupby(df.index.year).transform("first").reindex(o.index)
    g = ratio * c["gal_wk"]
    live = F.notna()                                # NY Harbor ULSD spot starts June 2006
    pnl = (g * (F - f0)).where(live, 0.0)
    fees = g * B.FUT_COST_PER_GAL * live.astype(float).values
    o["spend"] = fees
    o["received"] = pnl
    o["hedged"] = o.unhedged - o.spend + o.received
    # margin: open mark-to-market loss on the rest of the year's strip, per year (worst point)
    margin = []
    for y, wk in o.groupby(o.index.year):
        Fy = F.loc[wk.index].dropna().values
        n = len(Fy)
        if not n:
            continue
        open_loss = [min(0.0, g * (Fy[i] - Fy[0]) * (n - i)) for i in range(n)]
        margin.append(dict(year=int(y), worst_call=float(-min(open_loss))))
    o.attrs["margin"] = margin
    return o


def s_kalshi_short(df, pr, c, market, deductible, width, coverage):
    spec = dict(kind="ladder", market=market, deductible=deductible, width=width, coverage=coverage)
    o = B.run_strategy(df, pr, c, c["index"], spec, start="2005-12-01")
    o = o[o.index >= "2006-01-01"].copy()
    o["spend"] = o.premium + o.fees
    o["received"] = o.payout
    return o


def s_annual(df, pr, c, x=X_BUDGET, pump=None):
    o = V.run_cover(df, pr, c, pump=pump, rule=dict(kind="budget", x=x))
    o["spend"] = o.premium + o.fees
    o["received"] = o.payout_raw
    return o


def s_annual_buy(df, pr, c, month, x=X_BUDGET):
    """Annual cover for calendar year Y bought at the first week of `month` (0 = early December of
    Y-1). Strikes and the card's cap are set from the price on the buy date; weeks before the buy
    date are unprotected; the full year's budget is spent on the buy date."""
    S = df["diesel_us"]
    o = base_frame(df, c)
    o = o[o.index >= "2006-01-01"].copy()
    idx = o.index
    raw = np.zeros(len(o))
    lock = np.full(len(o), np.inf)
    spend = np.zeros(len(o))
    fair_rows = []
    for y in sorted(set(idx.year)):
        wk = idx[idx.year == y]
        if month == 0:
            prev = df.index[(df.index.year == y - 1) & (df.index.month == 12)]
            if not len(prev):
                continue
            t0 = prev[0]
        else:
            cand = wk[wk.month == month]
            if not len(cand):
                continue
            t0 = cand[0]
        h = max((wk[-1] - t0).days / 7.0, 1.0)
        rule = dict(kind="budget", x=x)
        ded = V.trigger(df, pr, t0, rule, c["gal_wk"], h=h)
        q = V.quote(df, pr, t0, ded, c["gal_wk"], h=h)
        live = wk[wk >= t0]
        spend[idx.get_indexer(live)] += (q["cost"] + q["fee"]) / len(live)
        path = S.loc[max(t0, wk[0]):wk[-1]]
        for k in q["strikes"]:
            hit = path[path > k]
            if len(hit):
                raw[idx.get_loc(hit.index[0])] += q["q"]
        lock[idx.get_indexer(live)] = df.loc[t0, "diesel_us"] + ded
        fair_rows.append(dict(year=int(y), buy=str(t0.date()), trigger=float(ded), fair=q["fair"],
                              cost=q["cost"] + q["fee"]))
    P = df["diesel_us"].reindex(idx).values
    due = c["gal_wk"] * np.clip(P - lock, 0, None)
    yr = idx.year.values
    pay = np.zeros(len(o))
    bal = 0.0
    for i in range(len(o)):
        bal += raw[i]
        d = min(bal, due[i])
        if i == len(o) - 1 or yr[i + 1] != yr[i]:
            d = bal
        pay[i] = d
        bal -= d
    o["spend"] = spend
    o["received"] = raw
    o["payout"] = pay
    o["hedged"] = o.unhedged - o.spend + o.payout
    o.attrs["years"] = fair_rows
    return o


# ------------------------------------------------------------------ tuning on 2006-2021 only

def tune(cands, label):
    """cands: list of (params, frame). Pick best train CVaR among those within budget on train."""
    rows, best, best_s = [], None, -np.inf
    for p, o in cands:
        tr = score(o, *TRAIN)
        ok = tr["spend_m"] <= BUDGET_M * 1.02
        rows.append(dict(params=p, train_cvar=round(tr["cvar"]), train_spend=round(tr["spend_m"]), within=ok))
        if ok and tr["cvar"] > best_s:
            best, best_s = (p, o), tr["cvar"]
    print(label, "picked", best[0], flush=True)
    return best, rows


def r0(d):
    return {k: (round(v, 3) if isinstance(v, float) and abs(v) < 10 else (round(v) if isinstance(v, float) else v))
            for k, v in d.items()}


def main():
    t0 = time.time()
    df = data.weekly()
    pr = B.Pricer(df)
    c = C.TRUCKERS["trucker"]
    base = base_frame(df, c)
    base = base[base.index >= "2006-01-01"]
    R = dict(budget_m=BUDGET_M, train=TRAIN, test=TEST)
    S = {}

    # 1 no hedge
    S["No hedge"] = dict(frame=base, params={}, tuning=[])

    # 2 savings: tune withdrawal trigger; cap = 1 year of deposits (same cash as the cover)
    cands = [(dict(trigger=t), s_savings(df, c, trigger=t, base=base)) for t in (0.0, 0.3, 0.6, 1.0)]
    (p, o), rows = tune(cands, "savings")
    S["Savings ($260/mo reserve)"] = dict(frame=o, params=p, tuning=rows)

    # 3 futures: tune hedge ratio (no premium; budget is the margin reserve)
    cands = [(dict(ratio=r), s_futures(df, c, r, base=base)) for r in (0.25, 0.5, 0.75, 1.0)]
    (p, o), rows = tune(cands, "futures")
    S["Diesel futures (sized to truck)"] = dict(frame=o, params=p, tuning=rows)

    # 4 Kalshi today: weekly and monthly ladders, sized to spend up to the budget
    cands = []
    for ded in (0.0, 0.05):
        for cov in (1, 3, 5):
            cands.append((dict(market="diesel_weekly", deductible=ded, width=0.20, coverage=cov),
                          s_kalshi_short(df, pr, c, "diesel_weekly", ded, 0.20, cov)))
    print("weekly done", round(time.time() - t0), flush=True)
    for ded in (0.0, 0.10):
        for wid, cov in ((0.60, 1), (0.60, 2), (1.00, 1), (1.00, 2)):
            cands.append((dict(market="diesel_monthly", deductible=ded, width=wid, coverage=cov),
                          s_kalshi_short(df, pr, c, "diesel_monthly", ded, wid, cov)))
    print("monthly done", round(time.time() - t0), flush=True)
    (p, o), rows = tune(cands, "kalshi today")
    S["Kalshi weekly/monthly (listed today)"] = dict(frame=o, params=p, tuning=rows)

    # 5 proposed annual contract (budget rule: no tuning needed)
    fg = s_annual(df, pr, c)
    S["Kalshi annual in January (proposed)"] = dict(frame=fg, params=dict(rule="budget $3,120/yr"), tuning=[])

    res = {}
    for n, s in S.items():
        o = s["frame"]
        res[n] = dict(params=s["params"], tuning=s["tuning"],
                      test=r0(score(o, *TEST)), train=r0(score(o, *TRAIN)), full=r0(score(o, *FULL)),
                      drop={str(y): r0(score(o, *FULL, drop_years=(y,))) for y in (2008, 2022, 2026)})
        if "margin" in o.attrs:
            res[n]["margin"] = o.attrs["margin"]
    R["contest"] = res
    print("contest", round(time.time() - t0), flush=True)

    # savings variants: cap and start year (the same cash vs a bigger pot; fresh starts)
    sv = {}
    tr = S["Savings ($260/mo reserve)"]["params"]["trigger"]
    for cap in (1, 2, 3, None):
        for sy in (2006, 2021):
            o = s_savings(df, c, start_year=sy, trigger=tr, cap_years=cap, base=base)
            sv[f"cap {cap if cap else 'none'} yr, start {sy}"] = r0(score(o, *TEST))
    R["savings_variants"] = sv

    # timing: buy the annual cover in Dec (prior year) .. Jul
    tm = {}
    for mth in (0, 1, 2, 3, 4, 5, 6, 7):
        o = s_annual_buy(df, pr, c, mth)
        lab = "Dec (year before)" if mth == 0 else pd.Timestamp(2026, mth, 1).strftime("%b")
        sc_t, sc_f = score(o, *TEST), score(o, *FULL)
        yrs = {r["year"]: r for r in o.attrs["years"]}
        rec = o.groupby(o.index.year).received.sum()
        tm[lab] = dict(test=r0(sc_t), full=r0(sc_f),
                       spike_payouts={str(y): round(float(rec.get(y, 0))) for y in (2008, 2022, 2026)},
                       spike_triggers={str(y): yrs[y]["trigger"] for y in (2008, 2022, 2026) if y in yrs})
        print("timing", lab, round(sc_t["worst"]), flush=True)
    R["timing"] = tm

    # expected vs realised: how much of each year's payout was a surprise at purchase
    ev = []
    for y in fg.attrs["years"]:
        ev.append(dict(year=y["year"], expected=round(y["fair"]), paid=round(y["payout"]), cost=round(y["cost"]),
                       jan=round(y["ref"], 2)))
    R["expected_vs_paid"] = ev

    # year-block bootstrap over 2006-2026: resample 21 years with replacement
    rng = np.random.default_rng(7)
    years = list(range(2006, 2027))
    keys = ["No hedge", "Diesel futures (sized to truck)", "Kalshi weekly/monthly (listed today)",
            "Kalshi annual in January (proposed)"]
    mon = {}
    for kname in keys:
        o = S[kname]["frame"]
        o = o[o.index <= FULL[1]]
        mon[kname] = {y: g.groupby(g.index.month).hedged.sum().values for y, g in o.groupby(o.index.year)}
    # savings needs the path: per year weekly arrays
    ob = base[base.index <= FULL[1]]
    P = df["diesel_us"].reindex(ob.index)
    pj = df["diesel_us"].groupby(df.index.year).transform("first").reindex(ob.index)
    due = (c["gal_wk"] * (P - pj - tr).clip(lower=0))
    wk = {y: (g.unhedged.values, due.loc[g.index].values, g.index.month.values) for y, g in ob.groupby(ob.index.year)}
    stats = {k: dict(worst=[], bad=[], mean=[]) for k in keys + ["Savings ($260/mo reserve)"]}
    beats = dict(worst=0, bad=0)
    B_N = 2000
    for _ in range(B_N):
        seq = rng.choice(years, size=len(years), replace=True)
        out = {}
        for kname in keys:
            mm = np.concatenate([mon[kname][y] for y in seq])
            out[kname] = mm
        bal, months = 0.0, []
        for y in seq:
            u, d, mo = wk[y]
            h = np.zeros(len(u))
            for i in range(len(u)):
                dep = min(BUDGET_Y / 52, max(0.0, BUDGET_Y - bal))
                bal += dep
                w = min(bal, d[i])
                bal -= w
                h[i] = u[i] - dep + w
            months.append(pd.Series(h).groupby(mo).sum().values)
        out["Savings ($260/mo reserve)"] = np.concatenate(months)
        for kname, mm in out.items():
            stats[kname]["worst"].append(mm.min())
            stats[kname]["bad"].append((mm < 0.75 * NORMAL).mean())
            stats[kname]["mean"].append(mm.mean())
        a, s_ = out["Kalshi annual in January (proposed)"], out["Savings ($260/mo reserve)"]
        beats["worst"] += a.min() > s_.min()
        beats["bad"] += (a < 0.75 * NORMAL).mean() < (s_ < 0.75 * NORMAL).mean()
    R["bootstrap"] = dict(
        draws=B_N,
        summary={k: dict(worst_median=round(float(np.median(v["worst"]))),
                         worst_p10=round(float(np.percentile(v["worst"], 10))),
                         bad_median=round(float(np.median(v["bad"])), 3),
                         mean_month=round(float(np.mean(v["mean"])))) for k, v in stats.items()},
        annual_beats_savings=dict(worst=round(beats["worst"] / B_N, 3), bad=round(beats["bad"] / B_N, 3)))
    json.dump(R, open(os.path.join(ROOT, "results", "compare_check.json"), "w"), indent=1, default=float)
    print("done", round(time.time() - t0), flush=True)


if __name__ == "__main__":
    main()
