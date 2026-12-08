"""Replay ladder hedges at REAL Kalshi prices, wherever quotes exist.

For each settled event we buy, on the first day the market had live quotes, the
ladder FuelGuard would recommend: every listed strike from the reference price up
to reference + width, with whole contracts sized to gallons x strike gap. The cost is
the real day-close ask plus the Kalshi fee, and the payout comes from the real result.
The same strikes are also priced by the backtest pricer (model + markup) on the same day,
to check that the model-priced backtest is not flattering the hedge.
"""
import json
import math
import os

import numpy as np
import pandas as pd

import backtest as B
import data
from calibrate import BASIS, INDEX, settle_date

ROOT = os.path.join(os.path.dirname(__file__), "..")
K = os.path.join(ROOT, "data", "raw", "kalshi")

PLANS = {  # series -> (gallons covered per event for each client, width $)
    "KXDIESELMON": dict(width=0.60, clients={"Trucker (400 gal/wk)": 400 * 4.33}, group="diesel_m"),
    "KXDIESELW": dict(width=0.20, clients={"Trucker (400 gal/wk)": 400}, group="diesel_w"),
    "KXAAAGASM": dict(width=0.60, clients={"Full-time gig (40 gal/wk)": 40 * 4.33,
                                            "Part-time gig (9 gal/wk)": 9 * 4.33}, group="gas_m"),
    "KXAAAGASMTX": dict(width=0.60, clients={"Full-time gig, Texas (40 gal/wk)": 40 * 4.33}, group="state"),
}


def load():
    mk = pd.read_csv(os.path.join(K, "markets_all.csv")).set_index("ticker")
    q = {}
    for line in open(os.path.join(K, "candles.jsonl"), encoding="utf-8"):
        j = json.loads(line)
        if j["series"] in PLANS and j["candles"]:
            q[j["ticker"]] = j["candles"]
    return mk, q


def _ask(c):
    ya = c.get("yes_ask", {})
    for k in ("close_dollars", "close"):
        if ya.get(k) not in (None, ""):
            v = float(ya[k])
            return v if 0 < v < 1 else np.nan
    return np.nan


def run():
    df = data.weekly()
    pr = B.Pricer(df)
    mk, quotes = load()
    rows = []
    for s, plan in PLANS.items():
        ev = mk[(mk.series == s) & mk.result.isin(["yes", "no"])]
        idx = INDEX[s]
        fv = pr.fair(idx)
        for e, g in ev.groupby("event"):
            T = settle_date(e)
            g = g[g.index.isin(quotes.keys())]
            if g.empty or pd.isna(T):
                continue
            # first day with a live ask on most strikes
            days = {}
            for tk in g.index:
                for c in quotes[tk]:
                    d = pd.to_datetime(c["end_period_ts"], unit="s").normalize()
                    a = _ask(c)
                    if np.isfinite(a):
                        days.setdefault(d, {})[tk] = a
            if not days:
                continue
            d0 = min(d for d in days if len(days[d]) >= max(3, 0.5 * len(g)))\
                if any(len(v) >= max(3, 0.5 * len(g)) for v in days.values()) else None
            if d0 is None or d0 >= T:
                continue
            mons = df.index[df.index <= d0 - pd.Timedelta(days=1)]
            t = mons[-1]
            ref = df.loc[t, idx] + BASIS[idx]          # reference in AAA terms
            h = (T - t).days / 7.0
            lad = g[(g.floor >= ref - 1e-9) & (g.floor <= ref + plan["width"] + 1e-9)].sort_values("floor")
            lad = lad[lad.index.isin(days[d0].keys())]
            if lad.empty:
                continue
            grid = float(np.median(np.diff(np.sort(g.floor.unique())))) if g.floor.nunique() > 1 else 0.05
            for cl, gal in plan["clients"].items():
                q, step = B.contracts_per_strike(gal, grid, 1.0)
                L = lad.iloc[:: max(1, int(round(step / grid)))]
                asks = np.array([days[d0][tk] for tk in L.index])
                fair = fv.p_above(t, h, L.floor.values - BASIS[idx])
                model_ask = pr.ask(plan["group"], fair)
                real_cost = float((asks * q).sum() + sum(B.kalshi_fee(q, a) for a in asks))
                model_cost = float((model_ask * q).sum() + sum(B.kalshi_fee(q, a) for a in model_ask))
                payout = float(q * (L.result == "yes").sum())
                vol = float(L.vol.median())
                rows.append(dict(series=s, event=e, client=cl, buy_day=str(d0.date()), settle=str(T.date()),
                                 ref=round(ref, 3), strikes=len(L), per_strike=q, wanted=int(round(plan["width"] / step)),
                                 real_cost=round(real_cost, 2), model_cost=round(model_cost, 2),
                                 payout=round(payout, 2), median_strike_volume=vol,
                                 settle_value=g.exp_val.iloc[0]))
    r = pd.DataFrame(rows)
    r.to_csv(os.path.join(ROOT, "results", "real_replay.csv"), index=False)
    summ = r.groupby(["series", "client"]).agg(
        events=("event", "size"), first=("buy_day", "min"), last=("settle", "max"),
        real_cost=("real_cost", "sum"), model_cost=("model_cost", "sum"), payout=("payout", "sum"),
        avg_strikes=("strikes", "mean"), per_strike=("per_strike", "first"),
        median_strike_volume=("median_strike_volume", "median")).reset_index()
    summ["payout_per_dollar"] = summ.payout / summ.real_cost
    summ["model_vs_real_cost"] = summ.model_cost / summ.real_cost - 1
    summ["share_of_strike_volume"] = summ.per_strike / summ.median_strike_volume
    return r, summ


if __name__ == "__main__":
    r, s = run()
    pd.set_option("display.width", 250)
    print(s.round(3).to_string())
    s.to_json(os.path.join(ROOT, "results", "real_replay_summary.json"), orient="records", indent=1)
