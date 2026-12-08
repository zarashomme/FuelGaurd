"""Calibrate the backtest's trading costs on real Kalshi quotes.

For every daily candle of every fuel market we pulled, compare the market's
bid/ask with the fair-value model's probability, using only data the model would
have had (the last EIA Monday before the candle). This measures:

  * spread        ask - bid, what a taker crosses
  * markup        ask - model fair value, by moneyness bucket = the real cost of buying
                  (spread + any premium the market charges over our fair value)
  * calibration   Brier score of the market mid vs the model on settled outcomes

Kalshi settles on AAA, EIA is our price history: the strike is shifted by the
average AAA-EIA gap measured from settled markets.
"""
import json
import os

import numpy as np
import pandas as pd

import data
import model

ROOT = os.path.join(os.path.dirname(__file__), "..")
K = os.path.join(ROOT, "data", "raw", "kalshi")
GROUP = {"KXDIESELW": "diesel_w", "KXDIESELMON": "diesel_m", "KXAAAGASW": "gas_w", "KXAAAGASM": "gas_m",
         "KXAAAGASMTX": "state", "KXDIESELMAXY": "annual", "KXAAAGASMAX": "annual"}
INDEX = {"KXDIESELW": "diesel_us", "KXDIESELMON": "diesel_us", "KXAAAGASW": "gas_us", "KXAAAGASM": "gas_us",
         "KXAAAGASMTX": "gas_tx", "KXDIESELMAXY": "diesel_us", "KXAAAGASMAX": "gas_us"}
BASIS = {"diesel_us": 0.039, "gas_us": 0.015, "gas_tx": 0.05}   # mean AAA - EIA, from settled markets
EDGES = [0.0, 0.05, 0.20, 0.50, 0.80, 0.95]


def _f(d, *keys):
    for k in keys:
        if d and k in d and d[k] not in (None, ""):
            return float(d[k])
    return np.nan


def settle_date(ev):
    return pd.to_datetime(ev.split("-")[1], format="%y%b%d", errors="coerce")


def build():
    df = data.weekly()
    mk = pd.read_csv(os.path.join(K, "markets_all.csv")).set_index("ticker")
    fvs = {}
    rows = []
    for line in open(os.path.join(K, "candles.jsonl"), encoding="utf-8"):
        j = json.loads(line)
        if not j["candles"] or j["ticker"] not in mk.index:
            continue
        m = mk.loc[j["ticker"]]
        s = j["series"]
        if s not in GROUP or pd.isna(m.floor):
            continue
        T = settle_date(m.event)
        if pd.isna(T):
            continue
        idx = INDEX[s]
        fv = fvs.setdefault(idx, model.FairValue(df, idx))
        Keia = float(m.floor) - BASIS[idx]
        res = m.result if isinstance(m.result, str) and m.result in ("yes", "no") else None
        for c in j["candles"]:
            d = pd.to_datetime(c["end_period_ts"], unit="s")
            ya, yb = c.get("yes_ask", {}), c.get("yes_bid", {})
            ask = _f(ya, "close_dollars", "close")
            bid = _f(yb, "close_dollars", "close")
            if not (0 < ask < 1) or not (0 <= bid < 1) or bid == 0:
                continue
            mons = df.index[df.index <= d - pd.Timedelta(days=1)]
            if len(mons) == 0:
                continue
            t = mons[-1]
            h = (T - t).days / 7.0
            if h <= 0:
                continue
            if GROUP[s] == "annual":
                p = float(fv.p_max_above(t, h, Keia)[0])
            else:
                p = float(fv.p_above(t, h, Keia)[0])
            rows.append(dict(series=s, group=GROUP[s], ticker=j["ticker"], date=d, mon=t, h=h, K=float(m.floor),
                             bid=bid, ask=ask, mid=(bid + ask) / 2, fair=p, result=res,
                             days_since_mon=(d - t).days))
    cdf = pd.DataFrame(rows)
    cdf.to_csv(os.path.join(ROOT, "results", "calibration_quotes.csv"), index=False)
    return cdf


def summarize(cdf):
    out = {"markup": {}, "by_group": {}, "brier": {}}
    # use quotes on the buy days: within 2 days after the EIA Monday
    b = cdf[(cdf.days_since_mon <= 2)].copy()
    b["spread"] = b.ask - b.bid
    b["mk"] = b.ask - b.fair
    b["bucket"] = pd.cut(b.fair, EDGES + [1.0001], right=False, labels=False)
    for g, x in b.groupby("group"):
        vals = []
        for i in range(len(EDGES)):
            y = x[x.bucket == i]
            # signed median: what buyers actually paid relative to our fair value
            # (the ask itself is floored at 1 cent in the pricer)
            vals.append(float(y.mk.median()) if len(y) >= 12 else None)
        # fill sparse buckets with the group-wide median
        allm = float(x.mk.median())
        vals = [v if v is not None else allm for v in vals]
        out["markup"][g] = {"edges": EDGES, "vals": vals}
        out["by_group"][g] = dict(
            quotes=int(len(x)), markets=int(x.ticker.nunique()),
            median_spread=float(x.spread.median()), mean_spread=float(x.spread.mean()),
            median_markup=float(x.mk.median()), mean_abs_model_err=float((x.mid - x.fair).abs().mean()),
            corr_model_market=float(np.corrcoef(x.mid, x.fair)[0, 1]) if len(x) > 2 else None,
            first=str(x.date.min().date()), last=str(x.date.max().date()),
        )
        s = x[x.result.notna()]
        if len(s) > 20:
            y = (s.result == "yes").astype(float)
            out["brier"][g] = dict(n=int(len(s)), market=float(((s.mid - y) ** 2).mean()),
                                   model=float(((s.fair - y) ** 2).mean()))
    # yearly contracts: diesel and gasoline yearly-high quotes are pooled into one markup ("annual"),
    # which is the more expensive of the two (diesel alone has a lower median markup)
    # the check on the one modelled input: every daily quote on the yearly diesel contract
    a = cdf[cdf.series == "KXDIESELMAXY"]
    out["diesel_yearly_check"] = dict(
        quotes=int(len(a)), strikes=int(a.ticker.nunique()),
        first=str(a.date.min().date()), last=str(a.date.max().date()),
        corr_model_market=float(np.corrcoef(a.mid, a.fair)[0, 1]),
        median_ask_above_model=float((a.ask - a.fair).median()),
        median_spread=float((a.ask - a.bid).median()))
    return out


if __name__ == "__main__":
    cdf = build()
    out = summarize(cdf)
    json.dump(out, open(os.path.join(ROOT, "results", "calibration.json"), "w"), indent=1)
    print(json.dumps(out["by_group"], indent=1))
    print(json.dumps(out["brier"], indent=1))
    print({g: [round(v, 3) for v in out["markup"][g]["vals"]] for g in out["markup"]})
