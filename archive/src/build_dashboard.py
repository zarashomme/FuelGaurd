"""Compact results.json into the data the dashboard embeds, and write dashboard/index.html."""
import json
import math
import os

import numpy as np
import pandas as pd

import backtest as B
import clients as C
import data
import run_all as RA
from calibrate import BASIS

ROOT = os.path.join(os.path.dirname(__file__), "..")
RES = os.path.join(ROOT, "results")
DASH = os.path.join(ROOT, "dashboard", "phase1")

KEEP = ["avg_profit_unhedged", "avg_profit_hedged", "worst_month_unhedged", "worst_month_hedged",
        "worst_week_unhedged", "worst_week_hedged", "cvar95_unhedged", "cvar95_hedged", "tail_relief",
        "premium_per_month", "load_per_month", "net_cost_per_month", "payout_per_month", "relief_per_premium",
        "cost_share_of_profit", "bad_months_unhedged", "bad_months_hedged", "hedge_effectiveness",
        "fuel_shortfall_per_month", "payback_share", "net_payback_share", "max_contracts_per_strike"]
LISTING = {"weekly": "Every Monday once the new weekly market lists; settles the next Monday",
           "monthly": "Around the 1st of each month, when the month-end market lists; settles on the last day of the month",
           "annual": "In January, on the year's 'highest price' market; pays as soon as the price touches the strike"}


def r(x, n=0):
    if x is None or (isinstance(x, float) and not math.isfinite(x)):
        return None
    return round(float(x), n)


def mpick(m):
    return {k: r(m.get(k), 3 if abs(m.get(k) or 0) < 10 else 0) for k in KEEP}


def so_un(df, pr, cc, pump):
    o = B.run_strategy(df, pr, cc, pump, dict(kind="none"), start="2021-12-01")
    so = RA.series_out(o)
    o = o[o.index >= RA.EVAL_START]
    ys = o.groupby(o.index.year).shortfall.sum().round(0)
    return dict(u=so["unhedged"], fuel=so["fuel"], shortfall={int(k): float(v) for k, v in ys.items()})


def plan_now(df, pr, ck, spec):
    """What the plan would buy at the latest price, part by part."""
    c = ck if isinstance(ck, dict) else C.CLIENTS[ck]
    t = df.index[-1]
    parts = spec.get("parts", [spec])
    out = []
    for p in parts:
        if p["kind"] == "none":
            continue
        mk = B.MARKETS[p["market"]]
        idx = mk["index"] or c["index"]
        fv = pr.fair(idx)
        grid = mk["grid"]
        hz = mk["horizon"]
        gal = c["gal_wk"] * {"weekly": 1, "monthly": 4.33, "annual": p.get("cover_weeks", 26)}[hz]
        q, step = B.contracts_per_strike(gal, grid, p.get("coverage", 1.0))
        K = B.ladder_strikes(df.loc[t, idx], p.get("deductible", 0), p.get("width", 0.3), grid)
        if step != grid:
            K = K[:: int(round(step / grid))]
        h = {"weekly": 1, "monthly": 4, "annual": 52}[hz]
        fair = fv.p_max_above(t, h, K) if hz == "annual" else fv.p_above(t, h, K)
        ask = pr.ask(mk["group"], fair)
        fee = sum(B.kalshi_fee(q, a) for a in ask)
        basis = BASIS.get(idx, 0.02)
        cost = float((ask * q).sum() + fee)
        per_month = cost * {"weekly": 4.33, "monthly": 1, "annual": 1 / 12}[hz]
        out.append(dict(market=p["market"], kalshi=mk["kalshi"].replace("<ST>", idx[-2:].upper()), horizon=hz,
                        index=idx, spot=r(df.loc[t, idx], 3), gal=r(gal, 0), coverage=p.get("coverage", 1.0),
                        strikes=[r(k + basis, 2) for k in K], ask=[r(a, 2) for a in ask], qty=q, step=r(step, 2),
                        cost=r(cost, 2), per_month=r(per_month, 0), when=LISTING[hz],
                        deductible=p.get("deductible", 0), width=p.get("width", 0.3)))
    return out


def main():
    R = json.load(open(os.path.join(RES, "results.json")))
    df = data.weekly()
    pr = B.Pricer(df)
    S = R["v5"]["summary"]
    D = {"meta": dict(asof=str(df.index[-1].date()), eval=[R["meta"]["eval_start"], R["meta"]["eval_end"]]),
         "prices": R["prices"], "clients": {}, "calib": R["calibration"]["by_group"],
         "brier": R["calibration"]["brier"], "real": R.get("real_replay", []),
         "one_plan": R["v5"]["one_plan_chosen"]}
    for ck, c in C.CLIENTS.items():
        cr = R["clients"][ck]
        specs = RA.candidates(ck)
        # every candidate plan, for every pump location the client can choose.
        # Gig drivers' contracts settle on their own state; truckers' on the national diesel average.
        bypump = {}
        for pname, pump in c["pumps"].items():
            cc = dict(c, index=pump) if c["fuel"] == "gas" else c
            scale = None
            cands = {}
            for name, spec in specs.items():
                full = B.run_strategy(df, pr, cc, pump, spec, start="2006-01-01")
                mo = B.monthly(full)
                if scale is None:
                    scale = float(mo.unhedged.median())
                o = full[full.index >= "2021-12-01"]
                so = RA.series_out(o)
                m = B.metrics(o, RA.EVAL_START, RA.EVAL_END)
                cands[name] = dict(m=mpick(m), s=dict(h=so["hedged"], pay=so["payout"], cost=so["cost"]),
                                   plan=plan_now(df, pr, cc, spec),
                                   u_all=r(RA.utility(full, scale), 4),
                                   prem_all=r((mo.premium + mo.fees).mean(), 1))
            bypump[pname] = dict(cands=cands, unhedged=so_un(df, pr, cc, pump), scale=r(scale, 0),
                                 index=cc["index"])
            print(ck, pname, flush=True)
        base = RA.series_out(B.run_strategy(df, pr, ck, c["index"], dict(kind="none"), start="2021-12-01"))
        # yearly fuel-driven shortfall
        o0 = B.run_strategy(df, pr, ck, c["index"], dict(kind="none"), start="2021-12-01")
        o0 = o0[(o0.index >= RA.EVAL_START)]
        ys = o0.groupby(o0.index.year).shortfall.sum().round(0)
        D["clients"][ck] = dict(
            label=c["label"], short=c["short"], fuel=c["fuel"], gal=c["gal_wk"], index=c["index"],
            budget=cr["budget_default"], months=base["months"], unhedged=base["unhedged"], fuelcost=base["fuel"],
            iters=[dict(name=n, it=v["iteration"], m=mpick(v["metrics"]), h=v["series"]["hedged"])
                   for n, v in cr["strategies"].items()],
            shortfall={int(k): float(v) for k, v in ys.items()},
            bypump=bypump, rec=S[ck]["recommend_now"], specs=specs, chosen=S[ck]["chosen"],
            v5=dict(pc=mpick(S[ck]["per_client"]), one=mpick(S[ck]["one_plan"]),
                    u_pc=r(S[ck]["per_client_utility"], 4), u_one=r(S[ck]["one_plan_utility"], 4),
                    u_none=r(S[ck]["no_hedge_utility"], 4), u_hind=r(S[ck]["hindsight_utility"], 4),
                    hind=S[ck]["hindsight_best"], pc_h=S[ck]["series"]["hedged"]),
            v6=dict(plan=R["v6"][ck]["plan"],
                    windows={w: mpick(m) for w, m in R["v6"][ck]["windows"].items()},
                    pumps={p: dict(m=mpick(m), h=m["series"]["hedged"], u=m["series"]["unhedged"])
                           for p, m in R["v6"][ck]["pumps"].items()}),
            cap=R["capacity"][ck],
        )
    js = json.dumps(D, separators=(",", ":"), default=lambda x: None)
    json.dump(D, open(os.path.join(RES, "dashboard_data.json"), "w"), separators=(",", ":"))
    tpl = open(os.path.join(DASH, "template.html"), encoding="utf-8").read()
    html = tpl.replace("/*__DATA__*/{}", js.replace("</", "<\\/"))
    open(os.path.join(DASH, "index.html"), "w", encoding="utf-8").write(html)
    print("dashboard bytes", len(html))


def inject():
    D = open(os.path.join(RES, "dashboard_data.json"), encoding="utf-8").read()
    tpl = open(os.path.join(DASH, "template.html"), encoding="utf-8").read()
    open(os.path.join(DASH, "index.html"), "w", encoding="utf-8").write(tpl.replace("/*__DATA__*/{}", D.replace("</", "<\/")))


if __name__ == "__main__":
    import sys
    inject() if "--inject" in sys.argv else main()
