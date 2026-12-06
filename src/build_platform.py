"""Build the FuelGuard platform: precompute every profile the app offers, embed it with
results/study.json, and write dashboard/index.html (and docs/index.html for GitHub Pages).

Profiles: 4 pump regions x 2 surcharge situations x 3 budgets = 24 runs, monthly 2006-2026.
Money scales in proportion to gallons, so the app rescales from the 308 gal/week base.
"""
import json
import os

import numpy as np
import pandas as pd

import backtest as B
import clients as C
import cover as V
import data

ROOT = os.path.join(os.path.dirname(__file__), "..")
REGIONS = {"us": ("National average", "diesel_us"), "ca": ("California", "diesel_ca"),
           "gulf": ("Gulf Coast", "diesel_gulf"), "east": ("East Coast", "diesel_east")}
SURCHARGE = {"none": None, "ontime": 0}   # late-paid surcharges are future work (see study.json surcharge.by_delay)
BUDGETS = {"3": 0.03, "5": 0.05, "8": 0.08}
START, END = "2006-01-01", "2026-11-30"


def ints(s):
    return [int(round(float(x))) for x in s]


def main():
    df = data.weekly()
    pr = B.Pricer(df)
    months = None
    runs = {}
    triggers = {}
    for rk, (rname, pump) in REGIONS.items():
        p25 = float(df[pump].loc["2025"].mean())
        for sk, delay in SURCHARGE.items():
            c = C.trucker(surcharge=delay is not None, pay_delay_wk=delay or 0, pump_2025=p25)
            for bk, b in BUDGETS.items():
                o = V.run_cover(df, pr, c, pump=pump, rule=dict(kind="budget", x=b))
                o = o[(o.index >= START) & (o.index <= END)]
                m = V.monthly(o)
                card = o["card"].groupby(o.index.to_period("M")).last().reindex(m.index)
                months = [str(p) for p in m.index]
                runs[f"{rk}|{sk}|{bk}"] = dict(u=ints(m.unhedged), h=ints(m.hedged), pay=ints(m.payout),
                                               rec=ints(m.payout_raw), cost=ints(m.premium + m.fees + m.finance),
                                               card=ints(card.fillna(0)), sf=ints(m.shortfall))
                if rk == "us" and sk == "none":
                    triggers[bk] = {y["year"]: y["trigger"] for y in o.attrs["years"]}
        print("region", rk, flush=True)
    mp = df.loc[START:END, [p for _, p in REGIONS.values()]]
    mm = mp.groupby(mp.index.to_period("M")).mean()
    jan = mp.groupby(mp.index.year).first()
    R = json.load(open(os.path.join(ROOT, "results", "study.json")))
    for k in ("prices",):
        R.pop(k, None)
    R["final"].pop("s_full", None)
    R["final"].pop("base_full", None)
    P = dict(months=months, gal_base=C.GAL_WK, normal=round(C.TAKEHOME_2025_WK * 52 / 12),
             regions={k: v[0] for k, v in REGIONS.items()},
             price={k: [round(float(x), 3) for x in mm[p]] for k, (_, p) in REGIONS.items()},
             jan={k: {int(y): round(float(v), 3) for y, v in jan[p].items()} for k, (_, p) in REGIONS.items()},
             triggers=triggers, runs=runs, study=R)
    js = json.dumps(P, separators=(",", ":"), default=lambda x: None)
    json.dump(P, open(os.path.join(ROOT, "results", "platform_data.json"), "w"), separators=(",", ":"))
    tpl = open(os.path.join(ROOT, "dashboard", "template.html"), encoding="utf-8").read()
    html = tpl.replace("/*__DATA__*/{}", js.replace("</", "<\\/"))
    for out in (os.path.join(ROOT, "dashboard", "index.html"), os.path.join(ROOT, "docs", "index.html")):
        os.makedirs(os.path.dirname(out), exist_ok=True)
        open(out, "w", encoding="utf-8").write(html)
    print("platform bytes", len(html), "data bytes", len(js))


if __name__ == "__main__":
    main()
