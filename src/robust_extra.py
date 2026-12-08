"""Extra robustness for the equal-budget study (src/compare.py). Writes results/robust_extra.json.

1  Rescaling: compare.py replays every year at today's price by MULTIPLYING the price path (keeps %
   moves). Old spikes from a $1 base then become large $ moves. Re-run with an ADDITIVE shift
   (keeps $ moves) and compare the ranking.
2  Confidence: year-block bootstrap intervals for bad months and worst-5%, and for FuelGuard's
   margin over no hedge and over the savings reserve.
3  Severity trade-off: bad months at 15/20/25/30% bars. The premium lowers every month a little;
   does FuelGuard swap a few severe months for more mild ones?
4  FuelGuard's worst months: which year, and was the card already empty?
5  Futures with margin: how much cash a right-sized hedge would have had to post (liquidity, not
   loss: over a year margin flows sum to the same as the price lock).
6  Predictability: in January, did contract prices tell spike years apart from calm years?
"""
import json
import os
import time

import numpy as np
import pandas as pd

import compare as K

ROOT = os.path.join(os.path.dirname(__file__), "..")
KEYS = ["none", "weekly", "monthly", "sept", "jan_lump", "fuelguard", "save_yearly", "save_reserve",
        "futures", "futures_margin", "surcharge"]


def run(raw, frame_fn):
    K.year_frame = frame_fn
    R, timing = K.simulate(raw)
    nm = K.normal_month(K.T)
    picks, R["fuelguard"] = K.walk_forward(R, nm)
    spikes = K.spike_years(R, nm, K.EVAL)
    return R, timing, picks, spikes, nm


def table(R, nm, spikes):
    calm = [y for y in K.EVAL if y not in spikes]
    out = {}
    for k in KEYS:
        out[k] = {lbl: {m: K.score(K.cat(R[k], ys), nm)[m] for m in ("bad25", "bad15", "worst5", "worst", "net_cost_month")}
                  for lbl, ys in (("all", K.EVAL), ("spike", spikes), ("calm", calm))}
    return out


def main():
    t0 = time.time()
    raw = K.data.weekly_long()
    mult = K.year_frame

    def additive(raw_, Y):
        # shifting down (years whose January was above $3.66) pushes 1990s prices toward zero;
        # floor them so the pricing model's log returns stay defined (those rows are years earlier)
        return (raw_ + (K.P_TODAY - raw_.diesel_us[raw_.index.year == Y].iloc[0])).clip(lower=0.50)

    res = {}
    # ---- 1 rescaling
    R, timing, picks, spikes, nm = run(raw, mult)
    res["multiplicative"] = dict(spikes=spikes, picks=sorted(set(picks.values())), table=table(R, nm, spikes))
    Ra, _, picks_a, spikes_a, _ = run(raw, additive)
    res["additive"] = dict(spikes=spikes_a, picks=sorted(set(picks_a.values())), table=table(Ra, nm, spikes_a))
    K.year_frame = mult
    print("rescaling", round(time.time() - t0), flush=True)

    # ---- 2 bootstrap intervals (multiplicative run)
    rng = np.random.default_rng(1)
    rivals = ("none", "weekly", "monthly", "sept", "jan_lump", "save_yearly", "save_reserve")
    by = {k: {y: K.monthly(R[k][y]) for y in K.EVAL} for k in ("fuelguard",) + rivals}
    draws = {k: dict(bad=[], w5=[]) for k in by}
    diff = dict(vs_none_bad=[], vs_reserve_bad=[], vs_none_w5=[], vs_reserve_w5=[])
    for _ in range(4000):
        ys = rng.choice(K.EVAL, len(K.EVAL))
        sc = {}
        for k in by:
            m = pd.concat([by[k][y] for y in ys]).hedged
            sc[k] = ((m < 0.75 * nm).mean(), m.nsmallest(max(1, int(np.ceil(0.05 * len(m))))).mean())
            draws[k]["bad"].append(sc[k][0]); draws[k]["w5"].append(sc[k][1])
        diff["vs_none_bad"].append(sc["none"][0] - sc["fuelguard"][0])
        diff["vs_reserve_bad"].append(sc["save_reserve"][0] - sc["fuelguard"][0])
        diff["vs_none_w5"].append(sc["fuelguard"][1] - sc["none"][1])
        diff["vs_reserve_w5"].append(sc["fuelguard"][1] - sc["save_reserve"][1])
    q = lambda a: [float(np.percentile(a, 5)), float(np.median(a)), float(np.percentile(a, 95))]
    # share of the same resampled histories in which FuelGuard does better / ties / does worse
    share = {}
    for r in rivals:
        fb, rb = np.array(draws["fuelguard"]["bad"]), np.array(draws[r]["bad"])
        fw, rw = np.array(draws["fuelguard"]["w5"]), np.array(draws[r]["w5"])
        share[r] = dict(bad25=dict(better=float((fb < rb).mean()), tie=float(np.isclose(fb, rb).mean()),
                                   worse=float((fb > rb + 1e-12).mean())),
                        worst5_better=float((fw > rw).mean()))
    res["bootstrap_90pct"] = dict({k: dict(bad25=q(v["bad"]), worst5=q(v["w5"])) for k, v in draws.items()},
                                  differences={k: q(v) for k, v in diff.items()}, share_fuelguard_better=share,
                                  note="5th, 50th, 95th percentile over 4,000 resampled 26-year histories")

    # ---- 3 severity trade-off
    sev = {}
    for k in ("none", "fuelguard", "save_reserve", "monthly", "sept", "jan_lump"):
        s = K.score(K.cat(R[k], K.EVAL), nm)
        sev[k] = {f"bad{b}": s[f"bad{b}"] for b in (15, 20, 25, 30)} | dict(avg_month=s["avg"])
    res["severity"] = sev

    # ---- 4 FuelGuard's worst months
    worst = []
    for y in K.EVAL:
        m = K.monthly(R["fuelguard"][y])
        mn = m.hedged.idxmin()
        o = R["fuelguard"][y]
        card_before = o.card[o.index.to_period("M") < mn]
        worst.append(dict(year=y, month=str(mn), fuelguard=float(m.hedged.min()),
                          none=float(K.monthly(R["none"][y]).unhedged.min()),
                          card_left_before=float(card_before.iloc[-1]) if len(card_before) else None,
                          paid=float(o.payout_raw.sum())))
    worst.sort(key=lambda r: r["fuelguard"])
    res["fuelguard_worst_months"] = worst[:6]

    # ---- 5 futures margin cash
    mg = []
    for y in K.EVAL:
        o = R["futures_margin"][y]
        cum = o.payout.cumsum()
        mg.append(dict(year=y, peak_cash_posted=float(-cum.min()) if cum.min() < 0 else 0.0,
                       worst_week=float(-o.payout.min()) if o.payout.min() < 0 else 0.0))
    mg.sort(key=lambda r: -r["peak_cash_posted"])
    res["futures_margin_cash"] = dict(top=mg[:6], years_needing_over_5k=sum(r["peak_cash_posted"] > 5000 for r in mg),
                                      years=len(mg))

    # ---- 6 predictability: January cost in spike vs calm years, and later
    tm = pd.DataFrame(timing)
    tm = tm[tm.year.isin(K.EVAL)]
    pred = {}
    for mth, g in tm.groupby("buy_month"):
        sp, ca = g[g.year.isin(spikes)], g[~g.year.isin(spikes)]
        pred[int(mth)] = dict(cost_spike_years=float(sp.cost.mean()), cost_calm_years=float(ca.cost.mean()),
                              payout_spike_years=float(sp.payout.mean()), payout_calm_years=float(ca.payout.mean()))
    res["predictability"] = pred
    json.dump(K.rnd(res), open(os.path.join(ROOT, "results", "robust_extra.json"), "w"), indent=1)
    print("done", round(time.time() - t0), flush=True)


if __name__ == "__main__":
    main()
