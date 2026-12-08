"""FuelGuard as a product: the numbers a buyer, a partner or an investor would ask for.

Runs on top of the equal-budget study (compare.py: every year 1996-2026 replayed at today's price,
$269 a month, walk-forward strike, results 2001-2026). Writes results/product.json.

1  Iterations      the path from "buy Kalshi's contracts as listed" to the final product, one change
                   at a time, every step on the same $269 a month.
2  Current practice what an owner-operator without a surcharge does today, scored on the same years:
                   no cover, a savings reserve, and floating the gap on credit (business card /
                   factoring fuel advance). The credit model turns bad months into dollars borrowed
                   and interest paid.
3  Futures         who futures are for: (a) the smallest exchange contract (NYMEX ULSD, 42,000 gal)
                   against one truck's ~16,000 gal a year, (b) how much cash a right-sized hedge needs
                   on hand to ride out margin calls before it beats FuelGuard.
4  Term sheet      what $269 a month buys, how often it pays, what it pays in a spike year, the
                   most the trucker can lose in a calm year, and FuelGuard's own exposure.
5  Kalshi market   the fuel markets Kalshi has listed since 2022, their volume, the yearly diesel
                   contract's depth and spreads, and how many truckers it can carry today.
6  2027 quote      the ladder priced today (latest EIA week) with the model and today's volatility:
                   strikes, touch odds, cost, expected and maximum payout.
"""
import json
import math
import os
import time

import numpy as np
import pandas as pd

import backtest as B
import clients as C
import compare as K
import cover as V
import data

ROOT = os.path.join(os.path.dirname(__file__), "..")
HO_GAL = 42_000                         # NYMEX NY Harbor ULSD (HO): 1,000 barrels per contract
HO_MARGIN = (14_026, 27_662)            # initial margin quoted Oct 2026 (Barchart; E*TRADE)
CARD_APR = 0.24                         # business credit card / merchant advance, a typical rate
FLOOR = 0.75                            # a bad month: below 75% of normal take-home
LIVE_ON = 0.90                          # while in debt, the trucker lives on 90% of a normal month
CASH_YIELD = 0.04                       # what idle cash could earn (cost of holding a margin buffer)


def sc(R, k, ys, nm):
    return K.score(K.cat(R[k], ys), nm)


def brief(s):
    return {m: s[m] for m in ("bad25", "bad15", "worst5", "worst", "avg", "net_cost_month", "back_per_dollar")}


def upfront(o):
    """The same frame with the whole year's premium paid in the first week (a trucker buying direct)."""
    o = o.copy()
    tot_p, tot_f = float(o.premium.sum()), float(o.fees.sum())
    o["premium"], o["fees"] = 0.0, 0.0
    o.iloc[0, o.columns.get_loc("premium")] = tot_p
    o.iloc[0, o.columns.get_loc("fees")] = tot_f
    fin = o["finance"] if "finance" in o else 0.0
    o["hedged"] = o.unhedged - o.premium - o.fees - fin + o.payout
    return o


def credit(R, k, ys, nm):
    """Float every bad month on a 24% APR card up to 75% of normal; repay from anything above 90%."""
    m = K.monthly(K.cat(R[k], ys)).hedged
    debt, borrowed, interest, peak, months_in = 0.0, 0.0, 0.0, 0.0, 0
    by_year = {}
    for p, h in m.items():
        i = debt * CARD_APR / 12
        debt += i
        interest += i
        if h < FLOOR * nm:
            b = FLOOR * nm - h
            debt += b
            borrowed += b
            by_year.setdefault(p.year, 0.0)
            by_year[p.year] += b
        elif h > LIVE_ON * nm and debt > 0:
            debt -= min(debt, h - LIVE_ON * nm)
        peak = max(peak, debt)
        months_in += debt > 1
    return dict(borrowed=borrowed, interest=interest, peak_debt=peak, months_in_debt=months_in,
                share_months_in_debt=months_in / len(m), debt_end=debt,
                borrowed_by_year={int(y): v for y, v in sorted(by_year.items())})


def futures_with_buffer(R, ys, nm, L, scale=1.0, carry_cost=True):
    """Right-sized futures with daily margin, calls paid from a cash buffer L set aside each January.
    If the buffer runs dry the call comes out of take-home; what is left is released in December.
    scale>1: a whole exchange contract on a smaller trucker (over-hedged)."""
    # Economically the lock settles as fuel is bought (the no-margin path N). Margin calls (path M)
    # pull that money forward: the cash the trucker must find early is the gap cumN - cumM. A buffer
    # of L covers that gap; anything beyond L comes out of take-home and flows back as the gap closes.
    out = {}
    for Y in ys:
        o = R["futures"][Y].copy()
        N = o.payout.values * scale
        M = R["futures_margin"][Y].payout.values * scale
        gap = np.cumsum(N) - np.cumsum(M)              # cash posted ahead of time (>0 = trucker out of pocket)
        beyond = np.maximum(gap - L, 0.0)
        flow = N - np.diff(np.r_[0.0, beyond])
        flow[-1] += beyond[-1]                         # anything still posted at year end comes back
        cost = (L * CASH_YIELD / len(o)) if carry_cost else 0.0
        o["payout"] = flow
        o["hedged"] = o.unhedged - o.fees * scale + flow - cost
        out[Y] = o
    return K.score(K.cat(out, ys), nm)


def kalshi_market():
    mk = pd.read_csv(os.path.join(ROOT, "data", "raw", "kalshi", "markets_all.csv"))
    names = {"KXDIESEL": "Diesel, weekly (2022 pilot)", "KXDIESELM": "Diesel, monthly (2022 pilot)",
             "KXAAAGASW": "Gas, weekly", "KXAAAGASM": "Gas, monthly", "KXAAAGASMAX": "Gas, yearly high",
             "KXDIESELW": "Diesel, weekly", "KXDIESELMON": "Diesel, monthly", "KXDIESELMAXY": "Diesel, yearly high",
             "KXAAAGASMAXM": "Gas, monthly high", "KXAAAGASD": "Gas, daily"}
    g = mk.groupby("series").agg(markets=("ticker", "size"), first_listed=("open", "min"), volume=("vol", "sum"))
    g = g.sort_values("first_listed")
    timeline = [dict(series=s, name=names.get(s, s), first_listed=r.first_listed[:10], markets=int(r.markets),
                     volume=float(r.volume)) for s, r in g.iterrows()]
    # monthly traded contracts, all fuel series, from daily candles
    rows, yearly = [], []
    for line in open(os.path.join(ROOT, "data", "raw", "kalshi", "candles.jsonl")):
        d = json.loads(line)
        for c in d["candles"]:
            v = float(c.get("volume_fp") or 0)
            ts = pd.Timestamp(c["end_period_ts"], unit="s")
            rows.append((d["series"], ts, v))
            if d["series"] == "KXDIESELMAXY":
                a, b = c.get("yes_ask", {}).get("close_dollars"), c.get("yes_bid", {}).get("close_dollars")
                yearly.append(dict(ticker=d["ticker"], date=ts, oi=float(c.get("open_interest_fp") or 0), vol=v,
                                   ask=float(a) if a else np.nan, bid=float(b) if b else np.nan))
    cv = pd.DataFrame(rows, columns=["series", "ts", "vol"])
    cv["month"] = cv.ts.dt.to_period("M").astype(str)
    cv["kind"] = np.where(cv.series.str.contains("DIESEL"), "diesel", "gasoline")
    monthly_vol = cv.groupby(["month", "kind"]).vol.sum().unstack(fill_value=0)
    y = pd.DataFrame(yearly)
    y["strike"] = y.ticker.str.extract(r"T([\d.]+)$").astype(float)
    y["spread"] = y.ask - y.bid
    live = y[(y.ask > 0.02) & (y.ask < 0.98) & y.bid.notna()]       # quoted, not settled/stale
    dm = mk[mk.series == "KXDIESELMAXY"].sort_values("floor")
    per_strike = []
    for r in dm.itertuples():
        s = y[y.ticker == r.ticker].sort_values("date")
        per_strike.append(dict(strike=float(r.floor), volume=float(r.vol), result=None if pd.isna(r.result) else r.result,
                               open_interest_last=float(s.oi.iloc[-1]) if len(s) else None,
                               open_interest_peak=float(s.oi.max()) if len(s) else None))
    yr = dict(listed=dm.open.min()[:10], settles=dm.close.max()[:10], strikes=len(dm),
              strike_grid=0.20, total_volume=float(dm.vol.sum()), median_strike_volume=float(dm.vol.median()),
              total_open_interest_peak=float(y.groupby("date").oi.sum().max()),
              median_spread_live=float(live.spread.median()), mean_spread_live=float(live.spread.mean()),
              per_strike=per_strike)
    return dict(timeline=timeline,
                monthly_contracts={m: {k: float(v) for k, v in r.items()} for m, r in monthly_vol.iterrows()},
                yearly_diesel=yr)


def quote_2027(nm_budget):
    """Price the FuelGuard ladder today for next year, at the latest EIA week, as the model sees it."""
    df = data.weekly()
    pr = B.Pricer(df)
    t = df.index[-1]
    S = float(df.diesel_us.loc[t])
    fv = pr.fair("diesel_us")
    spot, mu, sd, z = fv.dist(t, 26)
    q26 = {p: float(spot * math.exp(mu + sd * np.quantile(z, p))) for p in (0.05, 0.5, 0.95)}
    hist_vol = [V.trailing_vol(df, x) / float(df.diesel_us.loc[x]) for x in df.index[52::4]]
    out = dict(as_of=str(t.date()), diesel_today=S, vol_today=V.trailing_vol(df, t) / S,
               vol_median_since_1996=float(np.median(hist_vol)), price_in_26_weeks=q26, ladders=[])
    for d in (0.25, 0.50, 0.75):
        base = V.quote(df, pr, t, d, C.GAL_WK, h=52)
        cov = nm_budget * 12 / ((base["cost"] + base["fee"]) * K.finance_factor("monthly"))
        qt = V.quote(df, pr, t, d, C.GAL_WK, h=52, coverage=cov)
        P = qt["cost"] + qt["fee"]
        gal_mo = C.GAL_WK * 52 / 12
        out["ladders"].append(dict(
            start_above_today=d, strikes=[float(k) for k in qt["strikes"]], contracts_per_strike=qt["q"],
            touch_odds_fair=[round(float(p), 3) for p in qt["p_fair"]],
            ask=[round(float(p), 3) for p in qt["p_ask"]],
            kalshi_cost=qt["cost"], kalshi_fee=qt["fee"], advance=P,
            trucker_pays_month=P * K.finance_factor("monthly") / 12,
            interest_year=P * (K.finance_factor("monthly") - 1),
            expected_payout_fair=qt["fair"], max_payout=qt["q"] * len(qt["strikes"]),
            p_any_payout=float(qt["p_fair"][0]),
            months_of_card_at_p95=(qt["q"] * sum(1 for k in qt["strikes"] if k < q26[0.95]))
            / max(1.0, gal_mo * (q26[0.95] - (S + d))) if q26[0.95] > S + d else None,
            extra_fuel_cost_month_at_p95=gal_mo * (q26[0.95] - S)))
    return out


def main():
    t0 = time.time()
    raw = data.weekly_long()
    R, timing = K.simulate(raw)
    nm = K.normal_month(K.T)
    picks, R["fuelguard"] = K.walk_forward(R, nm)
    EV = K.EVAL
    spikes = K.spike_years(R, nm, EV)
    calm = [y for y in EV if y not in spikes]
    print("simulated", round(time.time() - t0), flush=True)

    # ---- upfront-paid FuelGuard (what a trucker buying direct on Kalshi would face), every strike
    Ru = {f"fg{d:.2f}": {} for d in K.STRIKES}
    for Y in K.YEARS:
        df = K.year_frame(raw, Y)
        pr = B.Pricer(df)
        for d in K.STRIKES:
            Ru[f"fg{d:.2f}"][Y] = K.fuelguard(df, pr, K.T, Y, d, pay="upfront")
    Ru["none"] = R["none"]
    _, Ru["fuelguard"] = K.walk_forward(Ru, nm)
    R["jan_lump_upfront"] = {y: upfront(o) for y, o in R["jan_lump"].items()}
    R["card_upfront_075"] = Ru["fg0.75"]
    R["card_upfront_tuned"] = Ru["fuelguard"]
    print("upfront", round(time.time() - t0), flush=True)

    # ---- 1 iterations
    steps = [("weekly", "v0  Kalshi as listed: weekly diesel contracts, renewed every week"),
             ("monthly", "v0  Kalshi as listed: monthly diesel contracts, renewed every month"),
             ("sept", "v1  Kalshi's yearly contract, bought when listed (September)"),
             ("jan_lump_upfront", "v2  Same yearly contract bought in January; trucker pays it all upfront; lump payouts"),
             ("card_upfront_075", "v3  + payouts delivered through the capped fuel card (strikes January + 75c)"),
             ("card_upfront_tuned", "v4  + strike start tuned each year on past years only (walk-forward)"),
             ("fuelguard", "v5  + FuelGuard advances the premium; trucker repays monthly at 10% APR (final)")]
    iters = [dict(key=k, step=s, all=brief(sc(R, k, EV, nm)), spike=brief(sc(R, k, spikes, nm)))
             for k, s in steps]
    none = dict(all=brief(sc(R, "none", EV, nm)), spike=brief(sc(R, "none", spikes, nm)))

    # ---- 2 what truckers do today
    practice = {}
    for k, lbl in (("none", "No cover: absorb it (most owner-operators)"),
                   ("save_yearly", "Set the money aside, spend it within the year"),
                   ("save_reserve", "Save the same $269 a month from 2001 (same start as FuelGuard)"),
                   ("fuelguard", "FuelGuard")):
        practice[k] = dict(name=lbl, all=brief(sc(R, k, EV, nm)), spike=brief(sc(R, k, spikes, nm)),
                           credit=credit(R, k, EV, nm))
    # a reserve started N years before each spike year: how much head start does saving need?
    head = {}
    for lead in (0, 1, 2, 3, 5):
        rows = []
        for Y in spikes:
            if Y - lead < K.YEARS[0]:
                continue
            m = K.monthly(K.savings(R["none"], K.T, Y - lead)[Y]).hedged
            rows.append(float((m < FLOOR * nm).mean()))
        head[lead] = float(np.mean(rows))
    practice["reserve_head_start_bad25_in_spike_years"] = head
    practice["fuelguard_bad25_in_spike_years"] = sc(R, "fuelguard", spikes, nm)["bad25"]
    # fuel discount cards: a fixed cents-off that does not grow with the spike
    worst_month_gap = max(float((K.monthly(R["none"][y]).shortfall).max()) for y in EV)
    practice["discount_card"] = dict(note="cents-off cards cut every fill-up by the same amount; they do not grow in a spike",
                                     value_month_at_30c=0.30 * C.GAL_WK * 52 / 12,
                                     largest_monthly_fuel_rise=worst_month_gap)

    # ---- 3 futures
    fg = sc(R, "fuelguard", EV, nm)
    buffers = [0, 2500, 5000, 10000, 15000, 20000, 25000, 30000]
    right = [dict(buffer=L, **brief(futures_with_buffer(R, EV, nm, L))) for L in buffers]
    gal_year = C.GAL_WK * 52
    lot = HO_GAL / gal_year
    one_lot = [dict(buffer=L, **brief(futures_with_buffer(R, EV, nm, L, scale=lot))) for L in (HO_MARGIN[0], HO_MARGIN[1], 40000)]
    need = next((r["buffer"] for r in right if r["bad25"] <= fg["bad25"]), None)
    fleet = [dict(trucks=n, gallons_year=n * gal_year, hedge_ratio_one_contract=HO_GAL / (n * gal_year))
             for n in (1, 2, 3, 4, 5)]
    futures = dict(contract_gallons=HO_GAL, truck_gallons_year=gal_year, contract_in_truck_years=lot,
                   initial_margin_range=HO_MARGIN, right_sized_with_buffer=right, one_contract_one_truck=one_lot,
                   buffer_to_match_fuelguard=need, fleet=fleet, fuelguard=brief(fg), cash_yield=CASH_YIELD)

    # ---- 4 term sheet from the 26 replayed years
    rows = []
    for Y in EV:
        o = R["fuelguard"][Y]
        rows.append(dict(year=Y, spike=Y in spikes, strike_start=picks[Y],
                         kalshi=float((o.premium + o.fees).sum()), interest=float(o.finance.sum()),
                         paid_by_trucker=float((o.premium + o.fees + o.finance).sum()),
                         received=float(o.payout_raw.sum()), fuel_rise_cost=float(o.shortfall.sum()),
                         contracts=float(o.contracts.sum())))
    ts = pd.DataFrame(rows)
    ts["net"] = ts.received - ts.paid_by_trucker
    sp, ca = ts[ts.spike], ts[~ts.spike]
    term = dict(
        budget_month=K.budget_year(K.T) / 12, kalshi_spend_year=float(ts.kalshi.mean()),
        interest_year=float(ts.interest.mean()), advance_peak=float(ts.kalshi.max()),
        years=len(ts), years_with_payout=int((ts.received > 0).sum()),
        spike_years_with_payout=int((sp.received > 0).sum()), spike_years=len(sp),
        payout_spike_avg=float(sp.received.mean()), payout_calm_avg=float(ca.received.mean()),
        net_spike_avg=float(sp.net.mean()), net_calm_avg=float(ca.net.mean()),
        worst_year_net=float(ts.net.min()), worst_year=int(ts.loc[ts.net.idxmin(), "year"]),
        best_year_net=float(ts.net.max()), best_year=int(ts.loc[ts.net.idxmax(), "year"]),
        offset_spike=float((sp.received - sp.paid_by_trucker).sum() / sp.fuel_rise_cost.sum()),
        payback_all=float(ts.received.sum() / ts.paid_by_trucker.sum()),
        by_year=ts.to_dict("records"))
    # FuelGuard's own credit exposure: what is still owed when the advance is made, and whether the
    # card balance could have covered the unpaid instalments in years that paid out
    exp = []
    for Y in EV:
        o = R["fuelguard"][Y]
        owed = float((o.premium + o.fees + o.finance).sum())
        exp.append(dict(year=Y, owed=owed, card_ever_covers=bool(o.payout_raw.sum() >= owed)))
    term["lender"] = dict(advance_avg=float(np.mean([e["owed"] for e in exp])),
                          years_payouts_cover_the_loan=int(sum(e["card_ever_covers"] for e in exp)),
                          interest_income_year=float(ts.interest.mean()), apr=V.FINANCE_APR)
    # risk numbers in one place
    s_none, s_fg = sc(R, "none", EV, nm), fg
    term["risk"] = dict(bad25=[s_none["bad25"], s_fg["bad25"]], worst5=[s_none["worst5"], s_fg["worst5"]],
                        worst=[s_none["worst"], s_fg["worst"]], avg=[s_none["avg"], s_fg["avg"]],
                        bad15=[s_none["bad15"], s_fg["bad15"]], labels=["no cover", "FuelGuard"])
    print("term", round(time.time() - t0), flush=True)

    out = dict(meta=dict(generated=time.strftime("%Y-%m-%d"), normal_month=nm, spike_years=spikes,
                         floor=FLOOR, card_apr=CARD_APR, live_on=LIVE_ON),
               iterations=dict(none=none, steps=iters), practice=practice, futures=futures, term_sheet=term,
               kalshi=kalshi_market(), quote_2027=quote_2027(K.budget_year(K.T) / 12))
    # market capacity: truckers served if FuelGuard takes 10% or 25% of a strike's 2026 traded volume
    med = out["kalshi"]["yearly_diesel"]["median_strike_volume"]
    for l in out["quote_2027"]["ladders"]:
        l["truckers_at_10pct_of_volume"] = 0.10 * med / l["contracts_per_strike"]
        l["truckers_at_25pct_of_volume"] = 0.25 * med / l["contracts_per_strike"]
    json.dump(K.rnd(out), open(os.path.join(ROOT, "results", "product.json"), "w"), indent=1)
    print("done", round(time.time() - t0), flush=True)


if __name__ == "__main__":
    main()
