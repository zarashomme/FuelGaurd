"""Equal-budget comparison of hedging strategies for one owner-operator without a fuel surcharge.

Question  Which way of spending the same fuel-protection budget actually protects this trucker,
          and why?
Trucker   the no-surcharge owner-operator in clients.py (308 gal/week, 2025 costs and income).
Budget    5% of 2025 take-home (~$269 a month). Every Kalshi strategy spends exactly this much
          a year; savings puts the same amount aside. Futures and the surcharge cost nothing up
          front and are shown as benchmarks.
Years     every calendar year 1996-2026. Each year is replayed on today's trucker: the whole
          price history is rescaled so that January of that year sits at the 2025 average diesel
          price ($3.66). The year's price *moves* are real; only the level moves. (Without this,
          the trucker's 2025 pay makes every year before 2022 look harmless.)
Tuning    FuelGuard's one setting (how far above January the strikes start) is picked each year
          from earlier years only (walk-forward), so results are reported for 2001-2026.
Prices    the fair-value model (fitted on 2005-2021 only) plus the markup measured on real Kalshi
          quotes, and Kalshi's fee formula.

Writes results/compare.json.
"""
import json
import os
import time

import numpy as np
import pandas as pd

import backtest as B
import clients as C
import cover as V
import data

ROOT = os.path.join(os.path.dirname(__file__), "..")
YEARS = list(range(1996, 2027))
EVAL_FROM = 2001                      # first year with 5 earlier years for walk-forward
P_TODAY = C.P_2025
NORMAL = C.TAKEHOME_2025_WK * 52 / 12
BUDGET_YR = 0.05 * C.TAKEHOME_2025_WK * 52
BARS = (0.30, 0.25, 0.20, 0.15)       # a "bad month" is take-home this far below a normal month
STRIKES = (0.25, 0.50, 0.75, 1.00, 1.25, 1.50, 2.00, 2.50)   # FuelGuard: strikes start at Jan + d
BUY_MONTHS = (1, 3, 5, 7, 9, 11)
T = C.TRUCKERS["trucker"]


# ---------------------------------------------------------------- building blocks

def year_frame(raw, Y):
    """Full history rescaled so that January of year Y is at today's price."""
    jan = raw.diesel_us[raw.index.year == Y].iloc[0]
    return raw * (P_TODAY / jan)


def at_budget(o):
    """Scale a lump-payout strategy (premiums and payouts linear in contract count) to the budget."""
    spend = float((o.premium + o.fees).sum())
    if spend <= 0:
        return o
    f = BUDGET_YR / spend
    o = o.copy()
    for col in ("premium", "fees", "fair", "payout"):
        o[col] *= f
    o["hedged"] = o.unhedged - o.premium - o.fees + o.payout
    return o


def yearly_lump(df, pr, Y, t0, d, width=V.WIDTH):
    """Yearly 'how high' cover bought at t0 with strikes from January + d, paid as lump sums."""
    wk = df.index[df.index.year == Y]
    base = V.run_cover(df, pr, T, rule=None, start_year=Y, end=f"{Y}-12-31")
    S = df.diesel_us
    qt = V.quote(df, pr, t0, d, T["gal_wk"], width=width, ref=S.loc[wk[0]])
    o = base.copy()
    n = len(wk)                     # paid from the year's budget in equal weekly installments
    o["premium"] = qt["cost"] / n
    o["fees"] = qt["fee"] / n
    o["fair"] = qt["fair"] / n
    path = S.loc[t0:wk[-1]]
    for K in qt["strikes"]:
        hit = path[path > K]
        if len(hit):
            o.loc[hit.index[0], "payout"] += qt["q"]
    o["hedged"] = o.unhedged - o.premium - o.fees + o.payout
    return at_budget(o)


def fuelguard(df, pr, Y, d):
    """FuelGuard: yearly cover bought in January, strikes from January + d, paid through the
    price-cap fuel card; contract count set so the year's spend equals the budget."""
    t0 = df.index[df.index.year == Y][0]
    qt = V.quote(df, pr, t0, d, T["gal_wk"])
    cov = BUDGET_YR / (qt["cost"] + qt["fee"])
    o = V.run_cover(df, pr, T, rule=dict(kind="fixed", x=d), start_year=Y, end=f"{Y}-12-31", coverage=cov)
    o["payout_lump"] = o.payout_raw
    return o


def ladder(df, pr, Y, market, width):
    spec = dict(kind="ladder", market=market, deductible=0.0, width=width)
    o = B.run_strategy(df, pr, T, T["index"], spec, start=f"{Y}-01-01", end=f"{Y}-12-31")
    return at_budget(o)


def futures(df, Y, margin):
    """Right-sized January price lock on NY Harbor ULSD (spot stands in for the futures curve).
    margin=False: each week's slice settles when that fuel is bought (best case).
    margin=True: the whole remaining position is marked to market every week (what a broker does)."""
    base = V.run_cover(df, None, T, rule=None, start_year=Y, end=f"{Y}-12-31")
    wk = base.index
    W = df.ulsd_nyh.loc[wk]
    o = base.copy()
    if margin:
        remaining = T["gal_wk"] * np.arange(len(wk), 0, -1)
        o["payout"] = remaining * W.diff().fillna(0).values
    else:
        o["payout"] = T["gal_wk"] * (W - W.iloc[0]).values
    o["fees"] = 0.0
    o.iloc[0, o.columns.get_loc("fees")] = T["gal_wk"] * len(wk) * B.FUT_COST_PER_GAL
    o["premium"] = 0.0
    o["hedged"] = o.unhedged - o.fees + o.payout
    return o


def savings(frames, start_year, carry):
    """Put the budget aside weekly; draw it to pay fuel cost above January's price.
    carry=False: cashed out each December. carry=True: a reserve kept from start_year on."""
    x = pd.concat([f for y, f in frames.items() if y >= start_year])
    dep = BUDGET_YR / 52
    yr = pd.Series(x.index.year, index=x.index)
    year_end = (yr != yr.shift(-1)).values
    bal, pay = 0.0, np.zeros(len(x))
    for i, s in enumerate(x.shortfall.values):
        bal += dep
        d = bal if (year_end[i] and not carry) else min(bal, s)
        pay[i] = d
        bal -= d
    o = x.copy()
    o["premium"] = dep
    o["fees"] = 0.0
    o["payout"] = pay
    o["hedged"] = o.unhedged - dep + pay
    return o


# ---------------------------------------------------------------- scoring

def monthly(o):
    cols = [c for c in ("unhedged", "hedged", "premium", "fees", "payout", "shortfall") if c in o]
    return o.groupby(o.index.to_period("M"))[cols].sum()


def score(o, years=None):
    if years is not None:
        o = o[o.index.year.isin(years)]
    m = monthly(o)
    n = len(m)
    k = max(1, int(np.ceil(0.05 * n)))
    spend = float((m.premium + m.fees).sum())
    paid = float(m.payout.sum())
    r = dict(months=n, avg=float(m.hedged.mean()), worst=float(m.hedged.min()),
             worst5=float(m.hedged.nsmallest(k).mean()),
             spend_month=spend / n, net_cost_month=(spend - paid) / n,
             back_per_dollar=paid / spend if spend > 0 else None)
    for b in BARS:
        r[f"bad{int(round(b * 100))}"] = float((m.hedged < (1 - b) * NORMAL).mean())
    return r


def rnd(d):
    return {k: (round(v, 4) if isinstance(v, float) and abs(v) < 10 else round(v) if isinstance(v, float) else v)
            for k, v in d.items()}


# ---------------------------------------------------------------- main

def main():
    t_start = time.time()
    raw = data.weekly_long()
    runs = {}                  # strategy -> {year: weekly frame}
    fg = {d: {} for d in STRIKES}
    timing = []
    for Y in YEARS:
        df = year_frame(raw, Y)
        pr = B.Pricer(df)
        base = V.run_cover(df, pr, T, rule=None, start_year=Y, end=f"{Y}-12-31")
        runs.setdefault("No hedge", {})[Y] = base
        runs.setdefault("Weekly Kalshi ladder", {})[Y] = ladder(df, pr, Y, "diesel_weekly", 0.20)
        runs.setdefault("Monthly Kalshi ladder", {})[Y] = ladder(df, pr, Y, "diesel_monthly", 0.60)
        wk = base.index
        sep = wk[wk.month >= 9][0]
        runs.setdefault("Yearly cover bought in September (when Kalshi listed it)", {})[Y] = yearly_lump(df, pr, Y, sep, 0.75)
        runs.setdefault("Yearly cover bought in January, lump-sum payouts", {})[Y] = yearly_lump(df, pr, Y, wk[0], 0.75)
        runs.setdefault("Futures price lock, settled at expiry (benchmark)", {})[Y] = futures(df, Y, margin=False)
        runs.setdefault("Futures price lock, daily margin (benchmark)", {})[Y] = futures(df, Y, margin=True)
        ts = C.trucker(surcharge=True)
        runs.setdefault("On-time fuel surcharge (reference)", {})[Y] = V.run_cover(df, pr, ts, rule=None, start_year=Y,
                                                                                  end=f"{Y}-12-31")
        for d in STRIKES:
            fg[d][Y] = fuelguard(df, pr, Y, d)
        # timing curve: the same contract bought later in the year
        for mth in BUY_MONTHS:
            t0 = wk[wk.month >= mth][0]
            qt = V.quote(df, pr, t0, 0.75, T["gal_wk"], ref=df.diesel_us.loc[wk[0]])
            path = df.diesel_us.loc[t0:wk[-1]]
            pay = qt["q"] * sum(1 for K in qt["strikes"] if (path > K).any())
            timing.append(dict(year=Y, buy_month=mth, cost=qt["cost"] + qt["fee"], payout=pay,
                               loss=float(base.shortfall.sum()), loss_after=float(base.shortfall.loc[t0:].sum())))
        print(Y, round(time.time() - t_start), "s", flush=True)

    # FuelGuard walk-forward: each year, the strike start with the best worst-5% months in earlier years
    picks, wf = {}, {}
    for Y in YEARS:
        if Y < EVAL_FROM:
            continue
        best, best_s = None, -np.inf
        for d in STRIKES:
            tr = pd.concat([fg[d][y] for y in YEARS if y < Y])
            s = score(tr)["worst5"]
            if s > best_s:
                best, best_s = d, s
        picks[Y] = best
        wf[Y] = fg[best][Y]
    runs["FuelGuard (January, strikes picked walk-forward, fuel card)"] = wf
    for d in STRIKES:
        runs[f"FuelGuard, strikes fixed at January +{d:.2f}"] = fg[d]
    runs["Savings, cashed out each December"] = {Y: f for Y, f in savings(runs["No hedge"], 1996, False).groupby(
        lambda t: t.year)}
    for sy in (1996, EVAL_FROM):     # with a 5-year head start, and starting with everything else
        s = savings(runs["No hedge"], sy, True)
        runs[f"Savings reserve kept since {sy}"] = {Y: f for Y, f in s.groupby(lambda t: t.year)}

    ev = [y for y in YEARS if y >= EVAL_FROM]
    frames = {k: pd.concat([v[y] for y in ev if y in v]) for k, v in runs.items()}
    base_m = monthly(frames["No hedge"])
    spike = sorted({y for y in ev if base_m[base_m.index.year == y].unhedged.min() < 0.75 * NORMAL})
    table = {k: rnd(score(o)) for k, o in frames.items()}
    for k in table:
        if k.startswith("Futures"):     # no premium: spend and payback ratios do not apply
            table[k].update(spend_month=None, back_per_dollar=None)
            table[k]["note"] = ("NY Harbor spot stands in for the futures curve, so the cost of locking in "
                                "January (contango) is ignored and average take-home is overstated")
    for k in table:
        sk = rnd(score(frames[k], spike))
        if k.startswith("Futures"):
            sk.update(spend_month=None, back_per_dollar=None)
        table[k]["spike_years"] = sk
        table[k]["calm_years"] = rnd(score(frames[k], [y for y in ev if y not in spike]))

    # robustness: drop each spike year; resample whole years
    head, rivals = "FuelGuard (January, strikes picked walk-forward, fuel card)", \
        ["No hedge", f"Savings reserve kept since {EVAL_FROM}", "Savings reserve kept since 1996", "Monthly Kalshi ladder",
         "Yearly cover bought in January, lump-sum payouts"]
    drop = {}
    for y in spike:
        keep = [x for x in ev if x != y]
        drop[str(y)] = {k: rnd({m: score(frames[k], keep)[m] for m in ("bad25", "worst5")}) for k in [head] + rivals}
    rng = np.random.default_rng(0)
    by_year = {k: {y: monthly(frames[k][frames[k].index.year == y]) for y in ev} for k in [head] + rivals}
    wins = {r: {"bad25": 0, "worst5": 0} for r in rivals}
    nb = 2000
    for _ in range(nb):
        ys = rng.choice(ev, len(ev))
        sc = {}
        for k in [head] + rivals:
            m = pd.concat([by_year[k][y] for y in ys])
            kk = max(1, int(np.ceil(0.05 * len(m))))
            sc[k] = ((m.hedged < 0.75 * NORMAL).mean(), m.hedged.nsmallest(kk).mean())
        for r in rivals:
            wins[r]["bad25"] += sc[head][0] < sc[r][0]
            wins[r]["worst5"] += sc[head][1] > sc[r][1]
    boot = {r: {m: round(v / nb, 3) for m, v in w.items()} for r, w in wins.items()}

    # each spike year on its own: FuelGuard vs a savings reserve started 0, 2 or 5 years before
    # (a trucker with no head start, a short one, a long one); 1999 included as a spike from burn-in
    per_spike = []
    all_spikes = sorted(set(spike) | {y for y in YEARS if y < EVAL_FROM and
                                       monthly(runs["No hedge"][y]).unhedged.min() < 0.75 * NORMAL})
    for Y in all_spikes:
        row = dict(year=Y)
        def bw(o):
            m = monthly(o)
            return round(float((m.hedged < 0.75 * NORMAL).mean()), 3), round(float(m.hedged.min()))
        row["no_hedge"] = bw(runs["No hedge"][Y])
        for lead in (0, 2, 5):
            if Y - lead >= YEARS[0]:
                sv = savings({y: runs["No hedge"][y] for y in range(Y - lead, Y + 1)}, Y - lead, True)
                row[f"savings_started_{lead}y_before"] = bw(sv[sv.index.year == Y])
        for d in (0.25, 0.50, 0.75):
            row[f"fuelguard_jan+{d:.2f}"] = bw(fg[d][Y])
        if Y in wf:
            row["fuelguard_walk_forward"] = bw(wf[Y])
        per_spike.append(row)

    tm = pd.DataFrame(timing)
    curve = []
    for mth in BUY_MONTHS:
        for lbl, ys in (("spike", spike), ("calm", [y for y in ev if y not in spike])):
            g = tm[(tm.buy_month == mth) & tm.year.isin(ys)]
            curve.append(dict(buy_month=mth, years=lbl, cost=round(g.cost.mean()), payout=round(g.payout.mean()),
                              share_of_loss_offset=round(float((g.payout - g.cost).sum() / g.loss.sum()), 3),
                              loss_still_ahead=round(float(g.loss_after.sum() / g.loss.sum()), 3)))

    out = dict(meta=dict(generated=time.strftime("%Y-%m-%d"), years=[EVAL_FROM, YEARS[-1]], burn_in=[YEARS[0], EVAL_FROM - 1],
                         budget_year=round(BUDGET_YR), budget_month=round(BUDGET_YR / 12), normal_month=round(NORMAL),
                         price_level=P_TODAY, spike_years=spike, bars=BARS),
               table=table, fuelguard_picks={str(k): v for k, v in picks.items()},
               per_spike_year=per_spike, per_spike_key="each entry: [share of bad months (25% bar), worst month $]",
               drop_one_spike_year=drop, bootstrap_share_fuelguard_better=boot, timing_curve=curve)
    json.dump(out, open(os.path.join(ROOT, "results", "compare.json"), "w"), indent=1)
    print("done", round(time.time() - t_start), "s")
    return out


if __name__ == "__main__":
    main()
