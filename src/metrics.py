"""The evaluation metrics, every benchmark, both test periods, and the robustness sweeps.

Primary (protection)   worst month, worst-5% average, bad-month rate (headline, 25% below normal)
Secondary (price)      premium per month and as a share of a normal month, load (premium above the
                       model fair value), net cost (all years and calm years), payback (Kalshi payouts
                       / fuel shortfall), hedge effectiveness (1 - var hedged / var unhedged, monthly),
                       protection per dollar (gain in worst month and worst-5% per $1 of monthly premium)
Test periods           2001-2026 replayed at today's price (compare.py) and 2022-2026 on actual prices
Robustness             budget 3-8% of take-home, region (pump prices), truck size, payment, delivery,
                       purchase timing (January vs once a spike has started)
Writes results/metrics.json.
"""
import json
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


def frame_metrics(runs, years, nm, base=None):
    o = K.cat(runs, years)
    m = K.monthly(o)
    s = K.score(o, nm)
    n = len(m)
    fin = m.finance if "finance" in m else 0.0
    spend = float((m.premium + m.fees + fin).sum())
    out = dict(worst=s["worst"], worst5=s["worst5"], bad25=s["bad25"], bad15=s["bad15"], avg=s["avg"],
               premium_month=spend / n, premium_share=spend / n / nm,
               net_cost_month=s["net_cost_month"],
               he=float(1 - m.hedged.var() / m.unhedged.var()) if m.unhedged.var() > 0 else None)
    if "fair" in o and float(o.fair.sum()) > 0:
        out["load_month"] = (spend - float(o.fair.sum())) / n
    paid = float(o.payout_raw.sum()) if "payout_raw" in o and float(o.payout_raw.sum()) > 0 else float(m.payout.sum())
    short = float(o.shortfall.sum())
    out["payback"] = paid / short if short > 0 else None
    if base is not None and spend > 0:
        out["per_dollar_worst"] = (out["worst"] - base["worst"]) / (spend / n)
        out["per_dollar_worst5"] = (out["worst5"] - base["worst5"]) / (spend / n)
    return out


def fg_year(df, pr, c, Y, d, pump=None, buy="jan", release="card"):
    """FuelGuard for one year, financed, sized to the budget (optionally at a regional pump, or bought
    only once a spike has started: 50c rise in 8 weeks, same budget spent then)."""
    wk = df.index[df.index.year == Y]
    if buy == "jan":
        t0 = wk[0]
    else:
        S = df.diesel_us
        rise = S.loc[wk] - S.shift(8).loc[wk]
        hit = wk[(rise >= 0.50).values]
        if not len(hit):
            return V.run_cover(df, pr, c, pump=pump, rule=None, start_year=Y, end=f"{Y}-12-31")
        t0 = hit[0]
    qt = V.quote(df, pr, t0, d, c["gal_wk"])
    cov = K.budget_year(c) / ((qt["cost"] + qt["fee"]) * K.finance_factor("monthly"))
    return V.run_cover(df, pr, c, pump=pump, rule=dict(kind="fixed", x=d), start_year=Y, end=f"{Y}-12-31",
                       coverage=cov, pay="monthly", buy=buy, release=release)


def main():
    t0 = time.time()
    raw = data.weekly_long()
    R, _ = K.simulate(raw)
    nm = K.normal_month(K.T)
    picks, R["fuelguard"] = K.walk_forward(R, nm)
    EV = K.EVAL
    spikes = K.spike_years(R, nm, EV)
    calm = [y for y in EV if y not in spikes]
    base = frame_metrics(R["none"], EV, nm)
    out = dict(meta=dict(normal_month=nm, budget_month=K.budget_year(K.T) / 12, spike_years=spikes))

    # ---- benchmarks on the replay
    bench = {}
    for k in ("none", "save_reserve", "weekly", "monthly", "sept", "jan_lump", "fuelguard", "futures", "surcharge"):
        bench[k] = frame_metrics(R[k], EV, nm, base if k != "none" else None)
        bench[k]["spike_bad25"] = K.score(K.cat(R[k], spikes), nm)["bad25"]
        bench[k]["calm_net_cost_month"] = K.score(K.cat(R[k], calm), nm)["net_cost_month"]
    out["replay"] = bench
    print("benchmarks", round(time.time() - t0), flush=True)

    # ---- actual prices 2022-2026 (strike start as walk-forward picked it for those years)
    df = data.weekly()
    pr = B.Pricer(df)
    yrs = [y for y in range(2022, 2027)]
    A = {"none": {}, "monthly": {}, "fuelguard": {}}
    for Y in yrs:
        A["none"][Y] = V.run_cover(df, pr, K.T, rule=None, start_year=Y, end=f"{Y}-12-31")
        A["fuelguard"][Y] = fg_year(df, pr, K.T, Y, picks[Y])
        A["monthly"][Y] = K.ladder(df, pr, K.T, Y, "diesel_monthly", 0.60)
    b0 = frame_metrics(A["none"], yrs, nm)
    out["actual_2022_2026"] = {k: frame_metrics(v, yrs, nm, b0 if k != "none" else None) for k, v in A.items()}
    out["actual_2022_2026"]["through"] = str(df.index[-1].date())
    print("actual", round(time.time() - t0), flush=True)

    # ---- robustness sweeps (each re-runs FuelGuard on the replay, strike start re-tuned walk-forward)
    rob = {}
    # FuelGuard's one setting held fixed, in both test periods (the walk-forward picks among these)
    keep = ("bad25", "worst5", "worst")
    rob["strike_setting"] = {}
    for d in K.STRIKES:
        act = {Y: fg_year(df, pr, K.T, Y, d) for Y in yrs}
        rob["strike_setting"][f"{d:.2f}"] = dict(
            replay={m: v for m, v in frame_metrics(R[f"fg{d:.2f}"], EV, nm).items() if m in keep},
            actual={m: v for m, v in frame_metrics(act, yrs, nm).items() if m in keep})
    # the setting the same rule picks for 2027, from every year 1996-2026
    sc = {d: K.score(K.cat(R[f"fg{d:.2f}"], K.YEARS), nm) for d in K.STRIKES}
    out["pick_2027"] = max(K.STRIKES, key=lambda d: (-round(sc[d]["bad25"], 6), sc[d]["worst5"]))
    share0 = K.BUDGET_SHARE
    rob["budget"] = {}
    for b in (0.03, 0.04, 0.05, 0.06, 0.07, 0.08):
        K.BUDGET_SHARE = b
        Rb, _ = K.simulate(raw, extras=False)
        _, Rb["fuelguard"] = K.walk_forward(Rb, nm)
        rob["budget"][str(b)] = frame_metrics(Rb["fuelguard"], EV, nm, base)
    K.BUDGET_SHARE = share0
    print("budget", round(time.time() - t0), flush=True)

    rob["truck"] = {}
    for g in (200, 308, 400):
        c = C.trucker(gal_wk=g)
        n2 = K.normal_month(c)
        Rt, _ = K.simulate(raw, c=c, extras=False)
        _, Rt["fuelguard"] = K.walk_forward(Rt, n2)
        b2 = frame_metrics(Rt["none"], EV, n2)
        rob["truck"][str(g)] = dict(none=b2, fuelguard=frame_metrics(Rt["fuelguard"], EV, n2, b2))
    print("truck", round(time.time() - t0), flush=True)

    # region: national contract, regional pump; trucker calibrated to its own 2025 pump price
    act = data.weekly()
    rob["region"] = {}
    for name, pump in (("National", "diesel_us"), ("California", "diesel_ca"), ("Gulf Coast", "diesel_gulf"),
                       ("East Coast", "diesel_east")):
        ratio = float((act[pump] / act.diesel_us).loc["2025"].mean())
        c = C.trucker(pump_2025=K.P_TODAY * ratio)
        Rn, Rf = {}, {}
        for Y in EV:
            d = K.year_frame(raw, Y)
            p = B.Pricer(d)
            Rn[Y] = V.run_cover(d, p, c, pump=pump, rule=None, start_year=Y, end=f"{Y}-12-31")
            Rf[Y] = fg_year(d, p, c, Y, picks[Y], pump=pump)
        b2 = frame_metrics(Rn, EV, nm)
        rob["region"][name] = dict(none=b2, fuelguard=frame_metrics(Rf, EV, nm, b2))
    print("region", round(time.time() - t0), flush=True)

    # purchase timing: January vs once a spike has started (same budget, only in years a spike starts)
    Rs = {}
    for Y in EV:
        d = K.year_frame(raw, Y)
        Rs[Y] = fg_year(d, B.Pricer(d), K.T, Y, picks[Y], buy="spike")
    rob["timing"] = dict(january=bench["fuelguard"], once_spike_started=frame_metrics(Rs, EV, nm, base),
                         years_bought=int(sum(1 for Y in EV if float(Rs[Y].get("contracts", pd.Series(0)).sum()) > 0)))
    # payment and delivery from the iteration runs
    prod = json.load(open(os.path.join(ROOT, "results", "product.json")))
    st = {s["key"]: s for s in prod["iterations"]["steps"]}
    rob["payment"] = dict(monthly=bench["fuelguard"], upfront=st["card_upfront_tuned"]["all"])
    # delivery: the same FuelGuard (same strikes, budget and instalments), payouts as cash when contracts pay
    Rl = {}
    for Y in EV:
        d = K.year_frame(raw, Y)
        Rl[Y] = fg_year(d, B.Pricer(d), K.T, Y, picks[Y], release="lump")
    rob["delivery"] = dict(card=bench["fuelguard"], lump=frame_metrics(Rl, EV, nm, base))
    out["robustness"] = rob
    json.dump(K.rnd(out), open(os.path.join(ROOT, "results", "metrics.json"), "w"), indent=1)
    print("done", round(time.time() - t0), flush=True)


if __name__ == "__main__":
    main()
