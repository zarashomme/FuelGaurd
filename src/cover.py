"""FuelGuard annual cover: the product engine.

Each January the trucker buys a ladder of Kalshi "how high will diesel get this year"
contracts (KXDIESELMAXY). A contract pays $1 as soon as the national average touches
its strike (Kalshi settles these early, on the touch). Strikes run from
January's price + trigger up to + trigger + $1.50, every 20 cents (Kalshi's grid).
Each strike holds enough contracts to cover 26 weeks of fuel per 20-cent step, so a
rise of X cents above the trigger pays roughly X cents on half a year of gallons.

Payouts go onto a FuelGuard fuel card that works as a price cap: each week it pays the
part of the pump price above the trucker's capped price (January's pump price + the
trigger) on the week's gallons, until the balance runs out. The card sees only the pump
price, never the trucker's revenue, so a real card could run this rule. Whatever is left
on 31 December is paid out to the trucker in cash, so each year's cover stands alone. Checks: card="jan" pays everything above January's price (no
deductible); release="lump" books payouts the week they arrive.

Premiums: FuelGuard pays Kalshi for the whole ladder when it is bought (January) and the
trucker repays it in equal monthly instalments to December, with interest at FINANCE_APR on
the amount still owed (pay="monthly", the product). Checks: pay="upfront" charges the whole
premium in the purchase week, the way a trucker buying the contracts themselves would pay;
pay="accrual" spreads it evenly over the weeks (the phase-2 accounting, no financing cost).
Missed instalments can be taken from the card balance, so the advance is secured in any year
that pays out.

Every contract is priced to settle on 31 December of its year, even in the year the price
data ends early.

Trigger rules (how far above January's price cover starts):
  fixed   a fixed number of cents
  pct     a percentage of January's price
  vol     k x the trailing 52-week volatility of the price, in $ over a year
  budget  the lowest trigger (10-cent steps) whose premium fits the trucker's yearly budget;
          uses no past outcomes at all, only today's contract prices
"""
import math

import numpy as np
import pandas as pd

import backtest as B
import clients as C

GRID = 0.20                     # KXDIESELMAXY strike spacing
WIDTH = 1.50                    # ladder covers $1.50 of rise above the trigger
COVER_WEEKS = 26
FINANCE_APR = 0.10              # interest FuelGuard charges on the premium it advances
MARKET = B.MARKETS["diesel_annual"]


def trailing_vol(df, t, series="diesel_us"):
    """Annualised $ volatility of the price over the 52 weeks before t."""
    x = np.log(df[series].loc[:t]).diff().dropna().iloc[-52:]
    return float(x.std() * math.sqrt(52) * df.loc[t, series])


def quote(df, pricer, t0, ded, gal_wk, cover_weeks=COVER_WEEKS, width=WIDTH, coverage=1.0, h=None, ref=None):
    """Strikes, contracts per strike, fair value, ask and fee of one annual ladder bought at t0."""
    S = df["diesel_us"]
    ref = S.loc[t0] if ref is None else ref
    yend = pd.Timestamp(year=t0.year, month=12, day=31)   # contracts settle at year end
    h = max((yend - t0).days / 7.0, 1.0) if h is None else h
    strikes = B.ladder_strikes(ref, ded, width, GRID)
    q = max(1, int(round(coverage * gal_wk * cover_weeks * GRID)))
    fv = pricer.fair("diesel_us")
    p_fair = fv.p_max_above(t0, h, strikes)
    p_ask = pricer.ask(MARKET["group"], p_fair)
    fee = float(sum(B.kalshi_fee(q, p) for p in p_ask))
    return dict(strikes=strikes, q=q, fair=float((p_fair * q).sum()), cost=float((p_ask * q).sum()), fee=fee,
                p_ask=p_ask, p_fair=p_fair)


def trigger(df, pricer, t0, rule, gal_wk, h=None):
    k = rule["kind"]
    if k == "fixed":
        return rule["x"]
    if k == "pct":
        return round(rule["x"] * df.loc[t0, "diesel_us"], 2)
    if k == "vol":
        return round(rule["x"] * trailing_vol(df, t0), 2)
    if k == "budget":
        budget = rule["x"] * C.TAKEHOME_2025_WK * 52 * gal_wk / C.GAL_WK
        for d in np.arange(0.30, 2.51, 0.10):
            qq = quote(df, pricer, t0, round(d, 2), gal_wk, h=h)
            if qq["cost"] + qq["fee"] <= budget:
                return round(d, 2)
        return 2.50
    raise ValueError(k)


def rule_name(rule):
    k, x = rule["kind"], rule["x"]
    return {"fixed": f"Fixed +{int(round(x*100))}¢", "pct": f"+{int(round(x*100))}% of Jan price",
            "vol": f"{x:g}× volatility", "budget": f"Budget {x*100:g}% of take-home"}[k]


def run_cover(df, pricer, client, pump=None, rule=None, start_year=2006, end=None, release="card",
              cover_weeks=COVER_WEEKS, width=WIDTH, coverage=1.0, buy="jan", card="cap", pay="monthly",
              apr=FINANCE_APR):
    """Weekly frame for one client holding FuelGuard annual cover every year from start_year.

    buy="jan"   buy each January (the product).
    buy="spike" buy only once diesel has risen 50 cents in 8 weeks, for the rest of that year,
                with the trigger measured from the price on the buy date (the "wait and see" test).
    pay         "monthly" (instalments with interest, the product), "upfront" or "accrual".
    """
    c = client
    pump = pump or c["index"]
    prof, fuel = C.weekly_profit(c, df, pump)
    idx = df.index[(df.index >= f"{start_year}-01-01") & ((end is None) | (df.index <= (end or df.index[-1])))]
    out = pd.DataFrame(0.0, index=idx, columns=["premium", "fees", "finance", "fair", "payout", "payout_raw", "card",
                                                 "contracts", "max_per_strike", "trigger"])
    out["unhedged"] = prof.reindex(idx)
    out["fuel"] = fuel.reindex(idx)
    frozen = df.copy()
    for col in {pump, c["index"]}:
        frozen[col] = df[col].groupby(df.index.year).transform("first")
    prof0, _ = C.weekly_profit(c, frozen, pump)
    out["shortfall"] = (prof0 - prof).reindex(idx).clip(lower=0)
    out.attrs["normal"] = C.TAKEHOME_2025_WK * 52 / 12 * c["gal_wk"] / C.GAL_WK
    if rule is None:
        out["hedged"] = out.unhedged
        return out
    S = df["diesel_us"]
    years = []
    for y in sorted(set(idx.year)):
        wk = idx[idx.year == y]
        if len(wk) < 2:
            continue
        if buy == "jan":
            t0 = wk[0]
        else:
            rise = S.loc[wk] - S.shift(8).loc[wk]
            hit = wk[(rise >= 0.50).values]
            if not len(hit):
                continue
            t0 = hit[0]
        ded = trigger(df, pricer, t0, rule, c["gal_wk"])
        qt = quote(df, pricer, t0, ded, c["gal_wk"], cover_weeks, width, coverage)
        billed = wk[wk >= t0]
        n = len(billed)
        out.loc[billed, "fair"] += qt["fair"] / n
        if pay == "accrual":
            out.loc[billed, "premium"] += qt["cost"] / n
            out.loc[billed, "fees"] += qt["fee"] / n
        elif pay == "upfront":
            out.loc[t0, "premium"] += qt["cost"]
            out.loc[t0, "fees"] += qt["fee"]
        elif pay == "monthly":
            nm = 12 - t0.month + 1                       # instalments from the purchase month to December
            P = qt["cost"] + qt["fee"]
            r = apr / 12
            inst = P * r / (1 - (1 + r) ** -nm) if r > 0 else P / nm
            first = billed.to_series().groupby(billed.to_period("M")).first()   # first week of each month
            out.loc[first.values, "premium"] += qt["cost"] / nm
            out.loc[first.values, "fees"] += qt["fee"] / nm
            out.loc[first.values, "finance"] += inst - P / nm
        else:
            raise ValueError(pay)
        out.loc[t0, "contracts"] += qt["q"] * len(qt["strikes"])
        out.loc[t0, "max_per_strike"] = qt["q"]
        out.loc[wk, "trigger"] = ded
        path = S.loc[t0:wk[-1]]
        touched = []
        for k in qt["strikes"]:
            hit = path[path > k]
            if len(hit):
                out.loc[hit.index[0], "payout_raw"] += qt["q"]
                touched.append(float(k))
        years.append(dict(year=int(y), buy=str(t0.date()), ref=float(S.loc[t0]), trigger=float(ded),
                          strikes=[float(k) for k in qt["strikes"]], q=qt["q"], cost=qt["cost"] + qt["fee"],
                          fair=qt["fair"], touched=touched, payout=qt["q"] * len(touched)))
    if release == "lump":
        out["payout"] = out.payout_raw
    else:  # fuel card: pays the pump price above the capped price, on the week's gallons
        P = df[pump].reindex(idx)
        pjan = df[pump].groupby(df.index.year).transform("first").reindex(idx)
        lock = pjan + (out.trigger if card == "cap" else 0.0)
        due = (c["gal_wk"] * (P - lock).clip(lower=0)).values
        out["cap_price"] = lock
        bal = 0.0
        pay = np.zeros(len(out))
        card_bal = np.zeros(len(out))
        raw = out.payout_raw.values
        last_wk = pd.Series(idx.year, index=idx)
        year_end = (last_wk != last_wk.shift(-1)).values & (idx.month == 12)
        for i in range(len(out)):
            bal += raw[i]
            d = min(bal, due[i])
            if year_end[i]:          # cash out the leftover balance at year end
                d = bal
            pay[i] = d
            bal -= d
            card_bal[i] = bal
        out["payout"] = pay
        out["card"] = card_bal
    out["hedged"] = out.unhedged - out.premium - out.fees - out.finance + out.payout
    out.attrs["years"] = years
    return out


# ---------------------------------------------------------------- metrics

def monthly(o):
    if "finance" not in o:
        o = o.assign(finance=0.0)
    return o.groupby(o.index.to_period("M"))[["unhedged", "hedged", "premium", "fees", "finance", "fair", "payout",
                                              "payout_raw", "fuel", "shortfall"]].sum()


def metrics(o, start, end):
    o = o[(o.index >= start) & (o.index <= end)]
    m = monthly(o)
    n = len(m)
    k = max(1, int(math.ceil(0.05 * n)))
    u, h = m.unhedged, m.hedged
    prem = (m.premium + m.fees + m.finance).sum()       # everything the trucker pays for cover
    short = o.shortfall.sum()
    normal = o.attrs.get("normal", C.TAKEHOME_2025_WK * 52 / 12)
    worst_u, worst_h = float(u.min()), float(h.min())
    return dict(
        months=n,
        avg_unhedged=float(u.mean()), avg_hedged=float(h.mean()),
        worst_unhedged=worst_u, worst_hedged=worst_h, worst_gain=worst_h - worst_u,
        cvar_unhedged=float(u.nsmallest(k).mean()), cvar_hedged=float(h.nsmallest(k).mean()),
        bad_unhedged=float((u < 0.75 * normal).mean()), bad_hedged=float((h < 0.75 * normal).mean()),
        he=float(1 - h.var() / u.var()) if u.var() > 0 else 0.0,
        premium_month=float(prem / n), finance_month=float(m.finance.sum() / n), premium_share=float(prem / u.sum()) if u.sum() > 0 else np.nan,
        payout_raw=float(o.payout_raw.sum()), premium_total=float(prem), fair_total=float(m.fair.sum()),
        shortfall_total=float(short),
        payback=float(o.payout_raw.sum() / short) if short > 0 else np.nan,
        net_cost_month=float((prem - o.payout_raw.sum()) / n),
        load_month=float((prem - m.fair.sum()) / n),
        worst_gain_per_premium=(worst_h - worst_u) / (prem / n) if prem > 0 else np.nan,
        cvar_gain_per_premium=(float(h.nsmallest(k).mean()) - float(u.nsmallest(k).mean())) / (prem / n)
        if prem > 0 else np.nan,
    )
