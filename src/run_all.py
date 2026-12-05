"""Run every FuelGuard iteration (V0-V6) and write results/results.json for the dashboard."""
import json
import os
import time

import numpy as np
import pandas as pd

import backtest as B
import clients as C
import data

ROOT = os.path.join(os.path.dirname(__file__), "..")
RES = os.path.join(ROOT, "results")
EVAL_START, EVAL_END = "2022-01-01", "2026-11-30"
BUDGET_SHARE = 0.06     # default monthly hedge budget: 6% of a normal month's take-home
MATERIAL = 0.005        # a plan must beat "no hedge" by 0.5% of a normal month's score to be recommended


def best_plan(sc):
    b = max(sc, key=sc.get)
    if b != "No hedge" and sc[b] < sc["No hedge"] + MATERIAL:
        return "No hedge"
    return b


def own(client, horizon):
    c = C.CLIENTS[client]
    if c["fuel"] == "diesel":
        return f"diesel_{horizon}"
    return f"state_{horizon}"


def cross_beta(df, a, b, start="2010-01-01", end="2021-12-31"):
    """$ move in series a per $ move in series b (monthly changes), fitted on pre-2022 data."""
    x = df[[a, b]].loc[start:end].resample("ME").last().diff().dropna()
    return float(np.cov(x[a], x[b])[0, 1] / x[b].var())


def strategies(client, df):
    """Named strategies for one client, grouped by iteration."""
    c = C.CLIENTS[client]
    S = {}
    S["V0 · No hedge"] = dict(kind="none", it="V0")
    # V1: simplest hedges
    S["V1 · One strike, monthly"] = dict(kind="single", market=own(client, "monthly"), deductible=0.10,
                                         notional=0.10, it="V1")
    S["V1 · 1 futures contract (42,000 gal)"] = dict(kind="futures", whole_contract=True, it="V1")
    # V2: ladders
    S["V2 · Weekly ladder"] = dict(kind="ladder", market=own(client, "weekly"), deductible=0.0, width=0.20, it="V2")
    S["V2 · Monthly ladder"] = dict(kind="ladder", market=own(client, "monthly"), deductible=0.0, width=0.60, it="V2")
    # V3: duration
    S["V3 · Annual 'how high' cover"] = dict(kind="ladder", market=own(client, "annual"), deductible=0.50,
                                             width=1.50, cover_weeks=26, reserve_weeks=26, it="V3")
    S["V3 · Monthly ladder + annual cover"] = dict(kind="combo", it="V3", parts=[
        dict(kind="ladder", market=own(client, "monthly"), deductible=0.05, width=0.60),
        dict(kind="ladder", market=own(client, "annual"), deductible=0.50, width=1.50, cover_weeks=26,
             reserve_weeks=26, coverage=0.5)])
    # V4: cheaper substitutes
    if c["fuel"] == "diesel":
        b = cross_beta(df, "diesel_us", "gas_us")
        S["V4 · Gas contracts for diesel"] = dict(kind="ladder", market="gas_monthly", beta=b, deductible=0.0,
                                                  width=0.60, it="V4")
    else:
        b = cross_beta(df, c["index"], "gas_us")
        S["V4 · National gas for state gas"] = dict(kind="ladder", market="gas_monthly", beta=b, deductible=0.0,
                                                    width=0.60, it="V4")
    S["V4 · Fractional futures (hypothetical)"] = dict(kind="futures", coverage=1.0, it="V4")
    return S


def candidates(client):
    """V5 search space: every plan FuelGuard may recommend (client's own markets only)."""
    out = {"No hedge": dict(kind="none")}
    for d in (0.0, 0.05, 0.10):
        for w in (0.30, 0.60):
            for cov in (0.25, 0.5, 1.0):
                out[f"Monthly ladder · deductible {int(d*100)}¢ · width {int(w*100)}¢ · {int(cov*100)}%"] = dict(
                    kind="ladder", market=own(client, "monthly"), deductible=d, width=w, coverage=cov)
    for d in (0.0, 0.04):
        for cov in (0.5, 1.0):
            out[f"Weekly ladder · deductible {int(d*100)}¢ · width 20¢ · {int(cov*100)}%"] = dict(
                kind="ladder", market=own(client, "weekly"), deductible=d, width=0.20, coverage=cov)
    for d in (0.50, 1.00):
        for cov in (0.5, 1.0):
            out[f"Annual cover · trigger +{int(d*100)}¢ · {int(cov*100)}%"] = dict(
                kind="ladder", market=own(client, "annual"), deductible=d, width=1.5, cover_weeks=26,
                reserve_weeks=26, coverage=cov)
    for cov in (0.5, 1.0):
        out[f"Monthly ladder 5¢/60¢ + annual cover {int(cov*100)}%"] = dict(kind="combo", parts=[
            dict(kind="ladder", market=own(client, "monthly"), deductible=0.05, width=0.60),
            dict(kind="ladder", market=own(client, "annual"), deductible=0.50, width=1.5, cover_weeks=26,
                 reserve_weeks=26, coverage=cov)])
    return out


def utility(m, scale):
    """Mean-CVaR score, normalised by the client's normal monthly take-home."""
    mo = B.monthly(m)
    k = max(1, int(np.ceil(0.05 * len(mo))))
    return (mo.hedged.mean() + mo.hedged.nsmallest(k).mean()) / scale


def clean(d):
    return {k: (None if isinstance(v, float) and not np.isfinite(v) else (round(v, 4) if isinstance(v, float) else v))
            for k, v in d.items()}


def series_out(o):
    m = B.monthly(o[(o.index >= EVAL_START) & (o.index <= EVAL_END)])
    return dict(months=[str(p) for p in m.index], unhedged=m.unhedged.round(0).tolist(),
                hedged=m.hedged.round(0).tolist(), payout=m.payout.round(0).tolist(),
                cost=(m.premium + m.fees).round(0).tolist(), fuel=m.fuel.round(0).tolist())


def main():
    t0 = time.time()
    df = data.weekly()
    pr = B.Pricer(df)
    R = {"meta": {}, "clients": {}, "prices": {}, "v5": {}, "v6": {}, "capacity": {}}
    R["meta"] = dict(eval_start=EVAL_START, eval_end=EVAL_END, generated=time.strftime("%Y-%m-%d"),
                     markup=pr.markup)
    p = df.loc["2021-12-01":, ["diesel_us", "gas_us", "gas_tx", "gas_ca", "gas_ny", "gas_fl", "diesel_ca",
                                 "diesel_gulf", "diesel_east", "ulsd_nyh"]]
    R["prices"] = {"dates": [str(d.date()) for d in p.index], **{k: p[k].round(3).tolist() for k in p}}

    for ck, c in C.CLIENTS.items():
        print("client", ck, round(time.time() - t0, 1), flush=True)
        scale = None
        S = strategies(ck, df)
        res = {}
        for name, s in S.items():
            o = B.run_strategy(df, pr, ck, c["index"], s, start="2021-12-01")
            mt = B.metrics(o, EVAL_START, EVAL_END)
            res[name] = dict(iteration=s["it"], metrics=clean(mt), series=series_out(o))
        u0 = res["V0 · No hedge"]["metrics"]
        R["clients"][ck] = dict(profile={k: v for k, v in c.items() if k != "pumps"},
                                pumps=c["pumps"], strategies=res)

        # ---------------- V5: per-client plan chosen walk-forward, past data only
        cands = candidates(ck)
        runs = {n: B.run_strategy(df, pr, ck, c["index"], s, start="2006-01-01") for n, s in cands.items()}
        base = B.monthly(runs["No hedge"])
        scale = float(base.unhedged.median())
        budget = BUDGET_SHARE * scale
        R["clients"][ck]["budget_default"] = round(budget, 0)
        R["v5"].setdefault("runs", {})[ck] = runs
        R["v5"].setdefault("scale", {})[ck] = scale
        R["v5"].setdefault("budget", {})[ck] = budget

    # walk-forward selection, per client and one-plan-for-all
    names = list(candidates("gig_full").keys())
    v5 = {"per_client": {}, "one_plan": {}, "chosen": {}, "one_plan_chosen": {}}
    years = list(range(2022, 2027))
    for ck in C.CLIENTS:
        v5["chosen"][ck] = {}
    v5["one_plan_chosen"] = {}
    for Y in years:
        train_end = f"{Y-1}-12-31"
        scores = {}
        for ck in C.CLIENTS:
            runs, scale, budget = R["v5"]["runs"][ck], R["v5"]["scale"][ck], R["v5"]["budget"][ck]
            sc = {}
            for n, o in runs.items():
                tr = o[(o.index >= "2006-01-01") & (o.index <= train_end)]
                prem = B.monthly(tr)[["premium", "fees"]].sum(axis=1).mean()
                sc[n] = utility(tr, scale) if prem <= budget else -np.inf
            scores[ck] = sc
            v5["chosen"][ck][Y] = best_plan(sc)
        tot = {n: sum(scores[ck][n] for ck in C.CLIENTS) for n in names}
        v5["one_plan_chosen"][Y] = best_plan({n: tot[n] / len(C.CLIENTS) for n in names})

    summary = {}
    for ck, c in C.CLIENTS.items():
        runs, scale = R["v5"]["runs"][ck], R["v5"]["scale"][ck]
        parts_pc, parts_one = [], []
        for Y in years:
            sl = lambda o: o[(o.index >= f"{Y}-01-01") & (o.index <= min(f"{Y}-12-31", EVAL_END))]
            parts_pc.append(sl(runs[v5["chosen"][ck][Y]]))
            parts_one.append(sl(runs[v5["one_plan_chosen"][Y]]))
        pc, one = pd.concat(parts_pc), pd.concat(parts_one)
        # best fixed plan in hindsight (upper bound, for reference only)
        hind = {n: utility(o[(o.index >= EVAL_START) & (o.index <= EVAL_END)], scale) for n, o in runs.items()}
        summary[ck] = dict(
            per_client=clean(B.metrics(pc, EVAL_START, EVAL_END)), one_plan=clean(B.metrics(one, EVAL_START, EVAL_END)),
            per_client_utility=utility(pc, scale), one_plan_utility=utility(one, scale),
            no_hedge_utility=utility(runs["No hedge"][(runs["No hedge"].index >= EVAL_START)], scale),
            hindsight_best=max(hind, key=hind.get), hindsight_utility=max(hind.values()),
            chosen={str(k): v for k, v in v5["chosen"][ck].items()},
            series=series_out(pc),
        )
        # stress: premiums 30% higher (the real-vs-model gap seen on monthly diesel in the 2026 spike)
        pcs = pc.copy()
        pcs["premium"] = pcs.premium * 1.3
        pcs["hedged"] = pcs.unhedged - pcs.premium - pcs.fees + pcs.payout
        summary_stress = clean(B.metrics(pcs, EVAL_START, EVAL_END))
        # recommendation for 2027 = choice trained on everything up to now
        sc = {}
        for n, o in runs.items():
            prem = B.monthly(o)[["premium", "fees"]].sum(axis=1).mean()
            sc[n] = utility(o, scale) if prem <= R["v5"]["budget"][ck] else -np.inf
        summary[ck]["recommend_now"] = best_plan(sc)
        rec_o = runs[summary[ck]["recommend_now"]]
        rec_o = rec_o[(rec_o.index >= EVAL_START) & (rec_o.index <= EVAL_END)]
        yr = rec_o.groupby(rec_o.index.year)[["premium", "fees", "payout", "shortfall"]].sum()
        summary[ck]["rec_by_year"] = {int(y): dict(cost=round(r.premium + r.fees), payout=round(r.payout),
                                                   shortfall=round(r.shortfall)) for y, r in yr.iterrows()}
        summary[ck]["per_client_stress"] = summary_stress
        summary[ck]["stress_utility"] = utility(pcs, scale)
        # full candidate table on the evaluation window, for the dashboard plan builder
        summary[ck]["candidates"] = {n: clean(B.metrics(o, EVAL_START, EVAL_END)) for n, o in runs.items()}
    R["v5"] = dict(summary=summary, one_plan_chosen={str(k): v for k, v in v5["one_plan_chosen"].items()},
                   candidate_specs={ck: {n: s for n, s in candidates(ck).items()} for ck in C.CLIENTS},
                   budget_share=BUDGET_SHARE)

    # ---------------- V6: crisis windows, recommended plan per client
    windows = {"2008 oil spike (modelled prices)": ("2008-01-01", "2008-12-31"),
               "2022 Ukraine shock (modelled prices)": ("2022-02-01", "2022-12-31"),
               "2026 crisis (Mar-Nov 2026)": ("2026-03-01", "2026-11-30")}
    v6 = {}
    for ck, c in C.CLIENTS.items():
        rec = summary[ck]["recommend_now"]
        spec = candidates(ck)[rec]
        v6[ck] = {"plan": rec, "windows": {}}
        for wn, (a, b) in windows.items():
            o = B.run_strategy(df, pr, ck, c["index"], spec, start=str(pd.Timestamp(a) - pd.Timedelta(days=40))[:10])
            o0 = B.run_strategy(df, pr, ck, c["index"], dict(kind="none"), start=str(pd.Timestamp(a) - pd.Timedelta(days=40))[:10])
            m = B.metrics(o, a, b)
            v6[ck]["windows"][wn] = clean(m)
        # pump-price mismatch: same national contracts, different pump
        v6[ck]["pumps"] = {}
        for pn, pump in c["pumps"].items():
            o = B.run_strategy(df, pr, ck, pump, spec, start="2021-12-01")
            v6[ck]["pumps"][pn] = clean(B.metrics(o, EVAL_START, EVAL_END))
            v6[ck]["pumps"][pn]["series"] = series_out(o)
    R["v6"] = v6

    # ---------------- capacity: how many clients each market can absorb at 10% of per-strike volume
    vol = pd.read_csv(os.path.join(ROOT, "data", "raw", "kalshi", "markets_all.csv"))
    med = vol.groupby("series").vol.median().to_dict()
    series_of = {"diesel_monthly": "KXDIESELMON", "diesel_weekly": "KXDIESELW", "state_monthly": "KXAAAGASMTX",
                 "state_weekly": "KXAAAGASDTX", "gas_monthly": "KXAAAGASM", "diesel_annual": "KXDIESELMAXY",
                 "state_annual": "KXAAAGASMAX", "gas_annual": "KXAAAGASMAX"}
    cap = {}
    for ck in C.CLIENTS:
        spec = candidates(ck)[summary[ck]["recommend_now"]]
        parts = spec.get("parts", [spec])
        rows = []
        for p_ in parts:
            if p_["kind"] == "none":
                continue
            o = B.run_strategy(df, pr, ck, C.CLIENTS[ck]["index"], p_, start="2025-12-01")
            q = float(o.max_per_strike.max())
            ser = series_of[p_["market"]]
            mv = float(med.get(ser, np.nan))
            rows.append(dict(market=p_["market"], kalshi_series=ser, contracts_per_strike=q,
                             median_strike_volume=mv, clients_supported=(0.10 * mv / q) if q else None))
        cap[ck] = rows
    R["capacity"] = cap
    R["calibration"] = json.load(open(os.path.join(RES, "calibration.json")))
    rp = os.path.join(RES, "real_replay_summary.json")
    R["real_replay"] = json.load(open(rp)) if os.path.exists(rp) else []
    json.dump(R, open(os.path.join(RES, "results.json"), "w"), default=lambda x: None if x is None else float(x))
    print("done", round(time.time() - t0, 1), "s")


if __name__ == "__main__":
    main()
