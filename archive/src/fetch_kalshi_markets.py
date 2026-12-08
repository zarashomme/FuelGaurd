"""Download every market for the fuel series FuelGuard uses: live endpoint + historical archive."""
import json, sys, time, urllib.request, urllib.parse, os
BASE = "https://api.elections.kalshi.com/trade-api/v2"
os.makedirs("data/raw/kalshi", exist_ok=True)
def get(path, **q):
    url = f"{BASE}{path}?{urllib.parse.urlencode(q)}"
    err = None
    for i in range(5):
        try:
            with urllib.request.urlopen(url, timeout=30) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:
            err = e; time.sleep(1.5 * (i + 1))
    raise err
def page(path, s):
    out, cursor = [], None
    while True:
        q = dict(series_ticker=s, limit=1000)
        if cursor: q["cursor"] = cursor
        d = get(path, **q)
        out += d.get("markets", []) or []
        cursor = d.get("cursor")
        if not cursor or not d.get("markets"): return out
        time.sleep(0.15)
for s in sys.argv[1:]:
    ms = {m["ticker"]: m for m in page("/historical/markets", s)}
    ms.update({m["ticker"]: m for m in page("/markets", s)})
    out = list(ms.values())
    json.dump(out, open(f"data/raw/kalshi/{s}.json", "w", encoding="utf-8"))
    vol = sum(float(m.get("volume_fp") or 0) for m in out)
    ev = sorted({m["event_ticker"] for m in out})
    closes = sorted(m["close_time"][:10] for m in out)
    print(f"{s:14s} {len(out):6d} mkts {len(ev):4d} events  vol {vol:>14,.0f}  {closes[0] if closes else ''} -> {closes[-1] if closes else ''}")
