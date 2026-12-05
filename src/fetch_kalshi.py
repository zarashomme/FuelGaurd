"""Pull Kalshi fuel-market metadata (all markets, any status) and daily candlesticks.

Public endpoints only, no account needed. Output goes to data/raw/kalshi/.
"""
import json, os, sys, time
import requests

BASE = "https://api.elections.kalshi.com/trade-api/v2"
OUT = os.path.join(os.path.dirname(__file__), "..", "data", "raw", "kalshi")
os.makedirs(OUT, exist_ok=True)

SERIES = [
    # diesel
    "KXDIESELW", "KXDIESEL", "DIESEL", "KXDIESELMON", "KXDIESELM", "DIESELM", "KXDIESELMAXY",
    # national gas
    "KXAAAGASW", "AAAGASW", "KXAAAGASM", "AAAGASM", "KXAAAGASD", "KXAAAGASMAX", "KXAAAGASMAXM",
    # state gas (our 4 EIA states)
    "KXAAAGASDTX", "KXAAAGASCDTX", "KXAAAGASMTX", "KXAAAGASDCA", "KXAAAGASCDCA",
    "KXAAAGASDNY", "KXAAAGASCDNY", "KXAAAGASDFL", "KXAAAGASCDFL",
]

S = requests.Session()


def get(path, **params):
    for attempt in range(6):
        r = S.get(BASE + path, params=params, timeout=30)
        if r.status_code == 429:
            time.sleep(1.5 * (attempt + 1)); continue
        r.raise_for_status()
        return r.json()
    raise RuntimeError("rate limited: " + path)


def markets(series):
    out, cursor = [], None
    while True:
        p = {"series_ticker": series, "limit": 1000}
        if cursor: p["cursor"] = cursor
        j = get("/markets", **p)
        out += j.get("markets", [])
        cursor = j.get("cursor")
        if not cursor: break
    return out


if __name__ == "__main__":
    allm = {}
    for s in SERIES:
        try:
            m = markets(s)
        except Exception as e:
            print(s, "ERR", e); continue
        allm[s] = m
        print(f"{s:14s} {len(m):5d} markets")
    json.dump(allm, open(os.path.join(OUT, "markets.json"), "w", encoding="utf-8"))


def hist_markets(series):
    out, cursor = [], None
    while True:
        p = {"series_ticker": series, "limit": 1000}
        if cursor: p["cursor"] = cursor
        j = get("/historical/markets", **p)
        out += j.get("markets", [])
        cursor = j.get("cursor")
        if not cursor or not j.get("markets"): break
    return out


def pull_history():
    H = {}
    for s in ["KXDIESELW", "DIESEL", "KXDIESEL", "KXDIESELMON", "KXDIESELM", "DIESELM", "KXDIESELMAXY",
              "KXAAAGASW", "AAAGASW", "KXAAAGASM", "AAAGASM", "KXAAAGASMAX", "AAAGASMAX", "KXAAAGASMTX",
              "KXAAAGASMAXM"]:
        try:
            H[s] = hist_markets(s)
            print(f"hist {s:14s} {len(H[s]):5d}")
        except Exception as e:
            print("hist", s, "ERR", e)
    json.dump(H, open(os.path.join(OUT, "markets_hist.json"), "w", encoding="utf-8"))


def pull_candles():
    """Daily candlesticks (bid/ask/last) for every market in the hedge-relevant series."""
    import pandas as pd
    df = pd.read_csv(os.path.join(OUT, "markets_all.csv"))
    want = {"KXDIESELW", "KXDIESELMON", "KXAAAGASM", "KXDIESELMAXY", "KXAAAGASMAX", "KXAAAGASMTX", "KXAAAGASW"}
    df = df[df.series.isin(want)]
    df = df[~((df.series == "KXAAAGASW") & (df.close < "2026-01-01"))]
    path = os.path.join(OUT, "candles.jsonl")
    done = set()
    if os.path.exists(path):
        done = {json.loads(l)["ticker"] for l in open(path, encoding="utf-8")}
    f = open(path, "a", encoding="utf-8")
    for i, r in enumerate(df.itertuples()):
        if r.ticker in done: continue
        ot = int(pd.Timestamp(r.open).timestamp()) - 86400
        ct = int(pd.Timestamp(r.close).timestamp()) + 86400
        c = None
        for p in [f"/series/{r.series}/markets/{r.ticker}/candlesticks", f"/historical/markets/{r.ticker}/candlesticks"]:
            try:
                c = get(p, start_ts=ot, end_ts=ct, period_interval=1440)["candlesticks"]; break
            except Exception:
                continue
        f.write(json.dumps({"ticker": r.ticker, "series": r.series, "candles": c}) + "\n")
        if i % 100 == 0: print(i, len(df), r.ticker, flush=True)
        time.sleep(0.06)
    f.close()
