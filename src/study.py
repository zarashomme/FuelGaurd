"""Phase 2: the FuelGuard study, focused on one client and one product.

Client   an owner-operator without a fuel surcharge (calibrated in clients.py).
Product  annual "how high will diesel go" cover, paid out onto a fuel card (cover.py).

Iterations (the design path, each answered on the same prices and costs)
  1 Exposure            no cover: what a spike costs this trucker
  2 Futures             one 42,000-gallon diesel futures contract, rolled monthly
  3 Short-term ladders  weekly and monthly Kalshi ladders, renewed each period
  4 Cheaper substitute  gas contracts in place of diesel
  5 Annual cover        yearly "how high" contracts, bought in January
  6 Trigger rules       15 pre-declared rules; walk-forward pick using past data only
  7 Surcharge benchmark the same trucker with a DOE-style surcharge (paid 0-90 days late)

Stress tests of the final design
  calm years 2006-2021, crisis windows 2008/2022/2026, regional pump prices, buying after a
  spike starts, pass-through and gallons sensitivity, premiums +30%, payout release,
  real Kalshi prices for the annual diesel market, and market capacity.

Out-of-sample window: Jan 2022 - Nov 2026 (the pricing model is fitted on 2005-2021).
Writes results/study.json and the paper figures in paper/figures/.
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
RES = os.path.join(ROOT, "results")
EVAL = ("2022-01-01", "2026-11-30")
CALM = ("2006-01-01", "2021-12-31")
FULL = ("2006-01-01", "2026-11-30")
BUDGET = 0.05                       # headline budget: 5% of take-home
HEADLINE = dict(kind="budget", x=BUDGET)
RULES = ([dict(kind="fixed", x=x) for x in (0.50, 0.75, 1.00, 1.25, 1.50)]
         + [dict(kind="pct", x=x) for x in (0.15, 0.20, 0.25, 0.30)]
         + [dict(kind="vol", x=x) for x in (1.0, 1.5, 2.0)]
         + [dict(kind="budget", x=x) for x in (0.03, 0.05, 0.08)])
CRISES = {"2008 oil spike": ("2008-01-01", "2008-12-31"),
          "2022 Ukraine shock": ("2022-01-01", "2022-12-31"),
          "2026 Iran war": ("2026-01-01", "2026-11-30")}


def rnd(x, n=0):
    if x is None:
        return None
    if isinstance(x, (float, np.floating)):
        return None if not np.isfinite(x) else round(float(x), n)
    return x


def tidy(m):
    return {k: rnd(v, 3 if isinstance(v, float) and abs(v) < 10 else 0) for k, v in m.items()}


def monthly_series(o, start=EVAL[0], end=EVAL[1]):
    m = V.monthly(o[(o.index >= start) & (o.index <= end)])
    return dict(months=[str(p) for p in m.index], unhedged=m.unhedged.round(0).tolist(),
                hedged=m.hedged.round(0).tolist(), payout=m.payout.round(0).tolist(),
                cost=(m.premium + m.fees + m.finance).round(0).tolist(), fuel=m.fuel.round(0).tolist(),
                shortfall=m.shortfall.round(0).tolist(), received=m.payout_raw.round(0).tolist(),
                card=(o["card"].groupby(o.index.to_period("M")).last().reindex(m.index).round(0).tolist()
                      if "card" in o else None))


def as_cover_frame(o):
    """Give a backtest.run_strategy frame the columns cover.metrics expects."""
    o = o.copy()
    o["payout_raw"] = o.payout
    return o


def by_year(o, years):
    yr = o.groupby(o.index.year)
    rows = []
    for y in years:
        if y not in yr.groups:
            continue
        g = yr.get_group(y)
        rows.append(dict(year=int(y), premium=rnd(float((g.premium + g.fees + g.get("finance", 0.0)).sum())),
                         payout=rnd(float(g.payout_raw.sum())), fuel_loss=rnd(float(g.shortfall.sum())),
                         fair=rnd(float(g.fair.sum()))))
    return rows


def walk_forward(df, pr, client, rules, budget_share, years=range(2022, 2027)):
    """For each year, pick the rule with the best worst-5%-of-months take-home over all earlier
    years (2006 onward) among rules whose average premium fits the budget. Past data only."""
    runs = {V.rule_name(r): V.run_cover(df, pr, client, rule=r) for r in rules}
    budget_m = budget_share * C.TAKEHOME_2025_WK * 52 / 12
    picks, parts = {}, []
    for Y in years:
        best, best_s = None, -np.inf
        for n, o in runs.items():
            tr = o[(o.index >= CALM[0]) & (o.index <= f"{Y-1}-12-31")]
            m = V.monthly(tr)
            if (m.premium + m.fees).mean() > budget_m:
                continue
            k = max(1, int(np.ceil(0.05 * len(m))))
            s = m.hedged.nsmallest(k).mean()
            if s > best_s:
                best, best_s = n, s
        picks[Y] = best
        o = runs[best]
        parts.append(o[(o.index >= f"{Y}-01-01") & (o.index <= f"{Y}-12-31")])
    return picks, pd.concat(parts), runs


def savings_account(o, reset=True):
    """Baseline: no contracts. Each week the trucker puts the same amount FuelGuard would charge
    (premium + fees) into a fuel savings account, and draws it down to pay the fuel cost above
    January's price. reset=True: like the card, the balance is paid out in cash each December.
    reset=False: the balance carries over from year to year (a reserve built since 2006)."""
    s = o.copy()
    dep = (o.premium + o.fees).values
    due = o.shortfall.values
    yr = pd.Series(o.index.year, index=o.index)
    year_end = (yr != yr.shift(-1)).values & (o.index.month == 12)
    bal, pay, bals = 0.0, np.zeros(len(o)), np.zeros(len(o))
    for i in range(len(o)):
        bal += dep[i]
        d = bal if (reset and year_end[i]) else min(bal, due[i])
        pay[i] = d
        bal -= d
        bals[i] = bal
    s["balance"] = bals
    s["payout"] = pay
    s["payout_raw"] = 0.0
    s["fair"] = 0.0
    s["hedged"] = s.unhedged - s.premium - s.fees + s.payout
    return s


def capacity(mk, dm, head):
    q_per_strike = int(round(C.GAL_WK * V.COVER_WEEKS * V.GRID))
    vols = dm.vol.astype(float)
    med = float(vols.median())
    gas = mk[(mk.series == "KXAAAGASMAX") & mk.event.str.contains("26DEC31")].vol.astype(float)
    cap = dict(q_per_strike=q_per_strike, strikes=len(head.attrs["years"][-1]["strikes"]),
               median_strike_volume=rnd(med), total_volume=rnd(float(vols.sum())),
               gas_median_strike_volume=rnd(float(gas[gas > 0].median())),
               served={str(s): rnd(s * med / q_per_strike, 2) for s in (0.10, 0.25)})
    cap["curve"] = [dict(multiple=m, truckers_10=rnd(0.10 * m * med / q_per_strike, 1),
                         truckers_25=rnd(0.25 * m * med / q_per_strike, 1))
                    for m in (1, 2, 5, 10, 20, 50, 100, 200, 500, 1000)]
    cap["multiple_for_1000_at_10"] = rnd(1000 * q_per_strike / (0.10 * med), 0)
    cap["multiple_for_1000_at_25"] = rnd(1000 * q_per_strike / (0.25 * med), 0)
    cap["gas_multiple_of_diesel"] = rnd(float(gas[gas > 0].median()) / med, 1)
    return cap


def main():
    t0 = time.time()
    df = data.weekly()
    pr = B.Pricer(df)
    T = C.TRUCKERS["trucker"]
    TS = C.TRUCKERS["trucker_surcharge"]
    R = {"meta": dict(generated=time.strftime("%Y-%m-%d"), eval=EVAL, calm=CALM, asof=str(df.index[-1].date()),
                      budget_share=BUDGET, client={k: v for k, v in T.items() if k != "pumps"},
                      sources=C.TRUCKER_SOURCES, gal_wk=C.GAL_WK, takehome_wk=round(C.TAKEHOME_2025_WK),
                      allin=round(C.ALLIN_PER_MILE, 3), linehaul=round(C.LINEHAUL_PER_MILE, 3))}

    # ---------------- iteration 1: exposure
    base = V.run_cover(df, pr, T, rule=None)
    base_s = V.run_cover(df, pr, TS, rule=None)
    yrs = list(range(2006, 2027))
    exp_rows = []
    for y in yrs:
        g, gs = base[base.index.year == y], base_s[base_s.index.year == y]
        exp_rows.append(dict(year=y, jan=rnd(float(df.diesel_us[df.index.year == y].iloc[0]), 2),
                             peak=rnd(float(df.diesel_us[df.index.year == y].max()), 2),
                             loss=rnd(float(g.shortfall.sum())), loss_surcharge=rnd(float(gs.shortfall.sum())),
                             takehome=rnd(float(g.unhedged.sum())),
                             takehome_surcharge=rnd(float(gs.unhedged.sum()))))
    R["exposure"] = dict(years=exp_rows, eval=tidy(V.metrics(base, *EVAL)),
                         eval_surcharge=tidy(V.metrics(base_s, *EVAL)))
    print("1 exposure", round(time.time() - t0, 1), flush=True)

    # ---------------- iterations 2-5: the design path, same client, same window
    gas_beta = 0.0
    x = df[["diesel_us", "gas_us"]].loc["2010":"2021"].resample("ME").last().diff().dropna()
    gas_beta = float(np.cov(x.diesel_us, x.gas_us)[0, 1] / x.gas_us.var())
    designs = {
        "No cover": ("1 Exposure", None),
        "1 diesel futures contract (42,000 gal)": ("2 Futures", dict(kind="futures", whole_contract=True)),
        "Weekly ladder (Kalshi, renewed weekly)": ("3 Short-term ladders",
                                                   dict(kind="ladder", market="diesel_weekly", deductible=0.0, width=0.20)),
        "Monthly ladder (Kalshi, renewed monthly)": ("3 Short-term ladders",
                                                     dict(kind="ladder", market="diesel_monthly", deductible=0.0, width=0.60)),
        "Gas contracts in place of diesel": ("4 Cheaper substitute",
                                             dict(kind="ladder", market="gas_monthly", beta=gas_beta, deductible=0.0, width=0.60)),
    }
    D = {}
    for name, (it, spec) in designs.items():
        if spec is None:
            o = base
        else:
            o = as_cover_frame(B.run_strategy(df, pr, T, T["index"], spec, start="2021-12-01"))
        D[name] = dict(iteration=it, m=tidy(V.metrics(o, *EVAL)), s=monthly_series(o))
    head = V.run_cover(df, pr, T, rule=HEADLINE)
    jan100 = V.run_cover(df, pr, T, rule=dict(kind="fixed", x=1.00))
    D["Annual cover, +100¢ trigger"] = dict(iteration="5 Annual cover", m=tidy(V.metrics(jan100, *EVAL)),
                                            s=monthly_series(jan100))
    R["designs"] = D
    print("2-5 designs", round(time.time() - t0, 1), flush=True)

    # ---------------- iteration 6: trigger rules
    rules = {}
    for r in RULES:
        o = V.run_cover(df, pr, T, rule=r)
        rules[V.rule_name(r)] = dict(kind=r["kind"], x=r["x"], eval=tidy(V.metrics(o, *EVAL)),
                                     calm=tidy(V.metrics(o, *CALM)), full=tidy(V.metrics(o, *FULL)),
                                     triggers={y["year"]: y["trigger"] for y in o.attrs["years"]})
    picks, wf, _ = walk_forward(df, pr, T, [r for r in RULES if r["kind"] != "budget"], BUDGET)
    R["rules"] = dict(table=rules, headline=V.rule_name(HEADLINE),
                      walk_forward=dict(picks={str(k): v for k, v in picks.items()},
                                        m=tidy(V.metrics(wf, *EVAL)), s=monthly_series(wf)))
    print("6 rules", round(time.time() - t0, 1), flush=True)

    # the final design, in full
    R["final"] = dict(rule=V.rule_name(HEADLINE), eval=tidy(V.metrics(head, *EVAL)), calm=tidy(V.metrics(head, *CALM)),
                      full=tidy(V.metrics(head, *FULL)), s=monthly_series(head),
                      s_full=monthly_series(head, *FULL), base_full=monthly_series(base, *FULL),
                      years=[dict(y, cost=rnd(y["cost"]), fair=rnd(y["fair"]), ref=rnd(y["ref"], 2))
                             for y in head.attrs["years"]],
                      by_year=by_year(head, yrs))
    hf = head[(head.index >= FULL[0]) & (head.index <= FULL[1])]
    R["final"]["actuarial"] = dict(premium=rnd(float((hf.premium + hf.fees + hf.finance).sum())),
                                   finance=rnd(float(hf.finance.sum())), fair=rnd(float(hf.fair.sum())),
                                   payout=rnd(float(hf.payout_raw.sum())), years=len(set(hf.index.year)))
    # baseline: put the same money into a fuel savings account instead of buying contracts
    sav = savings_account(head)
    R["savings"] = dict(eval=tidy(V.metrics(sav, *EVAL)), calm=tidy(V.metrics(sav, *CALM)),
                        full=tidy(V.metrics(sav, *FULL)), s=monthly_series(sav),
                        crises={n: tidy(V.metrics(sav, a, b)) for n, (a, b) in CRISES.items()})
    res = savings_account(head, reset=False)
    R["savings"]["reserve"] = dict(eval=tidy(V.metrics(res, *EVAL)), calm=tidy(V.metrics(res, *CALM)),
                                   s=monthly_series(res),
                                   balance_jan2022=rnd(float(res.balance[res.index < EVAL[0]].iloc[-1])),
                                   balance_end=rnd(float(res.balance.iloc[-1])),
                                   crises={n: tidy(V.metrics(res, a, b)) for n, (a, b) in CRISES.items()})
    # how long the trucker has been saving matters: a reserve started in year y
    R["savings"]["by_start"] = {}
    for y in (2006, 2012, 2016, 2019, 2022):
        r = savings_account(head[head.index >= f"{y}-01-01"], reset=False)
        R["savings"]["by_start"][str(y)] = dict(m=tidy(V.metrics(r, *EVAL)),
                                                balance_jan2022=rnd(float(r.balance[r.index < EVAL[0]].iloc[-1]))
                                                if y < 2022 else 0.0)
    # walk-forward over all 15 rules, budget rules included (past data only)
    picks_all, wf_all, _ = walk_forward(df, pr, T, RULES, BUDGET)
    R["rules"]["walk_forward_all"] = dict(picks={str(k): v for k, v in picks_all.items()},
                                          m=tidy(V.metrics(wf_all, *EVAL)), s=monthly_series(wf_all))
    D["Annual cover, budget rule (final)"] = dict(iteration="5-6 Final design", m=R["final"]["eval"],
                                                  s=R["final"]["s"])

    # ---------------- iteration 7: surcharge benchmark (and payment delays)
    sur = {}
    for days, wk in [(0, 0), (30, 4), (60, 9), (90, 13)]:
        cs = C.trucker(surcharge=True, pay_delay_wk=wk)
        o = V.run_cover(df, pr, cs, rule=None)
        oh = V.run_cover(df, pr, cs, rule=HEADLINE)
        sur[days] = dict(m=tidy(V.metrics(o, *EVAL)), m_cover=tidy(V.metrics(oh, *EVAL)), s=monthly_series(o))
    mN, mF, mS = R["exposure"]["eval"], R["final"]["eval"], sur[0]["m"]
    restore = {}
    for k in ("worst", "cvar"):
        gap = mS[f"{k}_unhedged"] - mN[f"{k}_unhedged"]
        restore[k] = rnd((mF[f"{k}_hedged"] - mN[f"{k}_unhedged"]) / gap, 3) if gap else None
    gap = mN["shortfall_total"] - mS["shortfall_total"]
    restore["fuel_loss"] = rnd(mF["payout_raw"] / gap, 3) if gap else None
    R["surcharge"] = dict(by_delay=sur, restore=restore)
    print("7 surcharge", round(time.time() - t0, 1), flush=True)

    # ---------------- stress tests of the final design
    st = {}
    # crisis windows
    st["crises"] = {}
    for n, (a, b) in CRISES.items():
        st["crises"][n] = tidy(V.metrics(head, a, b))
    # calm years, year by year (already in final.by_year); summary
    st["calm"] = R["final"]["calm"]
    # regional pump prices (contracts still settle on the national average)
    st["regions"] = {}
    for pn, pump in T["pumps"].items():
        o = V.run_cover(df, pr, C.trucker(pump_2025=float(df[pump].loc["2025"].mean())), pump=pump, rule=HEADLINE)
        st["regions"][pn] = tidy(V.metrics(o, *EVAL))
        st["regions"][pn]["worst_month"] = str(V.monthly(o[(o.index >= EVAL[0]) & (o.index <= EVAL[1])]).hedged.idxmin())
    # wait-and-see: buy only after a spike starts
    spike = V.run_cover(df, pr, T, rule=HEADLINE, buy="spike")
    st["buy_timing"] = dict(january=R["final"]["eval"], after_spike=tidy(V.metrics(spike, *EVAL)),
                            january_full=R["final"]["full"], after_spike_full=tidy(V.metrics(spike, *FULL)),
                            spike_years=[dict(y, cost=rnd(y["cost"])) for y in spike.attrs["years"]])
    # payout release: price-cap card (final) vs card with no deductible vs lump sum
    lump = V.run_cover(df, pr, T, rule=HEADLINE, release="lump")
    nojan = V.run_cover(df, pr, T, rule=HEADLINE, card="jan")
    st["release"] = dict(card=R["final"]["eval"], card_from_january=tidy(V.metrics(nojan, *EVAL)),
                         lump=tidy(V.metrics(lump, *EVAL)))
    # how the trucker pays: monthly instalments with interest (final) vs all upfront vs spread with no interest
    upfront = V.run_cover(df, pr, T, rule=HEADLINE, pay="upfront")
    accrual = V.run_cover(df, pr, T, rule=HEADLINE, pay="accrual")
    st["payment"] = dict(apr=V.FINANCE_APR, monthly=R["final"]["eval"], upfront=tidy(V.metrics(upfront, *EVAL)),
                         accrual=tidy(V.metrics(accrual, *EVAL)), upfront_s=monthly_series(upfront),
                         upfront_full=tidy(V.metrics(upfront, *FULL)))
    # a 20-cent step in the trigger: the budget rule sits next to a strike-grid boundary in 2022 and 2026
    st["budget_share"] = {}
    for b in (0.04, 0.045, 0.05, 0.055, 0.06):
        o = V.run_cover(df, pr, T, rule=dict(kind="budget", x=b))
        mo = V.monthly(o[(o.index >= EVAL[0]) & (o.index <= EVAL[1])])
        st["budget_share"][str(b)] = dict(m=tidy(V.metrics(o, *EVAL)), worst_month=str(mo.hedged.idxmin()),
                                          triggers={y["year"]: y["trigger"] for y in o.attrs["years"]})
    # ladder width: pre-declared $1.50 vs $3.00
    wide = V.run_cover(df, pr, T, rule=HEADLINE, width=3.0)
    st["width"] = {"1.5": R["final"]["eval"], "3.0": tidy(V.metrics(wide, *EVAL))}
    # pass-through of fuel into spot rates
    st["catchup"] = {}
    for sh in (0.0, 0.2, 0.4, 0.6):
        c = C.trucker(catchup_share=sh)
        o0, o1 = V.run_cover(df, pr, c, rule=None), V.run_cover(df, pr, c, rule=HEADLINE)
        st["catchup"][str(sh)] = dict(none=tidy(V.metrics(o0, *EVAL)), cover=tidy(V.metrics(o1, *EVAL)))
    # fuel use
    st["gallons"] = {}
    for g in (200, C.GAL_WK, 400):
        c = C.trucker(gal_wk=g)
        o = V.run_cover(df, pr, c, rule=HEADLINE)
        st["gallons"][str(g)] = tidy(V.metrics(o, *EVAL))
    # cover length per strike
    st["cover_weeks"] = {}
    for w in (13, 26, 39):
        o = V.run_cover(df, pr, T, rule=dict(kind="fixed", x=1.0), cover_weeks=w)
        st["cover_weeks"][str(w)] = tidy(V.metrics(o, *EVAL))
    # premiums 30% higher than the model (gap seen on monthly diesel in the 2026 spike)
    hs = head.copy()
    base_cost = hs.premium + hs.fees
    hs["finance"] *= ((1.3 * hs.premium + hs.fees) / base_cost.where(base_cost > 0)).fillna(1.0)
    hs["premium"] *= 1.3
    hs["hedged"] = hs.unhedged - hs.premium - hs.fees - hs.finance + hs.payout
    st["premium_plus30"] = tidy(V.metrics(hs, *EVAL))
    st["premium_plus30_full"] = tidy(V.metrics(hs, *FULL))
    R["stress"] = st
    print("stress", round(time.time() - t0, 1), flush=True)

    # ---------------- real Kalshi prices for the annual diesel market
    q = pd.read_csv(os.path.join(RES, "calibration_quotes.csv"), parse_dates=["date"])
    a = q[q.series == "KXDIESELMAXY"].copy()
    ag = q[q.group == "annual"].copy()
    real = dict(quotes=int(len(a)), markets=int(a.ticker.nunique()),
                first=str(a.date.min().date()), last=str(a.date.max().date()),
                median_spread=rnd(float((a.ask - a.bid).median()), 3),
                median_markup=rnd(float((a.ask - a.fair).median()), 3),
                corr=rnd(float(np.corrcoef(a.mid, a.fair)[0, 1]), 3),
                mae=rnd(float((a.mid - a.fair).abs().mean()), 3),
                all_annual=dict(quotes=int(len(ag)), corr=rnd(float(np.corrcoef(ag.mid, ag.fair)[0, 1]), 3),
                                median_markup=rnd(float((ag.ask - ag.fair).median()), 3)))
    smp = a.sort_values("date").groupby("ticker").apply(lambda g: g.iloc[:: max(1, len(g) // 25)],
                                                        include_groups=False).reset_index()
    real["scatter"] = [[rnd(float(r.fair), 3), rnd(float(r.mid), 3), int(r.K * 100)] for r in smp.itertuples()]
    # what the market actually charged: the cheapest real ask for each strike on its first quoted day
    mk_path = os.path.join(ROOT, "data", "raw", "kalshi", "markets_all.csv")
    prev = json.load(open(os.path.join(RES, "study.json"))) if os.path.exists(os.path.join(RES, "study.json")) else {}
    if not os.path.exists(mk_path):
        # Kalshi market metadata not downloaded: keep the listing and capacity from the last full run
        # (they depend only on Kalshi volumes, not on the cover design)
        print("markets_all.csv missing: reusing real.listing and capacity from the previous study.json", flush=True)
        real["listing"] = prev["real"]["listing"]
        R["real"] = real
        R["capacity"] = prev["capacity"]
        mk = None
    else:
        mk = pd.read_csv(mk_path)
    dm = mk[mk.series == "KXDIESELMAXY"].sort_values("floor") if mk is not None else None
    first = a.sort_values("date").groupby("ticker").first()
    real["listing"] = real.get("listing") or [dict(strike=float(r.floor), opened=str(r.open)[:10], closed=str(r.close)[:10],
                            result=None if pd.isna(r.result) else r.result, volume=rnd(float(r.vol)),
                            first_ask=rnd(float(first.loc[r.ticker].ask), 2) if r.ticker in first.index else None,
                            first_fair=rnd(float(first.loc[r.ticker].fair), 3) if r.ticker in first.index else None)
                       for r in (dm.itertuples() if dm is not None else [])]
    R["real"] = real

    # ---------------- market capacity
    if mk is not None:
        R["capacity"] = capacity(mk, dm, head)

    # ---------------- the plan the platform would sell today, for calendar 2027 (estimate: priced now)
    t = df.index[-1]
    plans = {}
    for b in (0.03, 0.05, 0.08):
        ded = V.trigger(df, pr, t, dict(kind="budget", x=b), C.GAL_WK, h=52)
        qt = V.quote(df, pr, t, ded, C.GAL_WK, h=52)
        plans[str(b)] = dict(trigger=ded, ref=rnd(float(df.diesel_us.iloc[-1]), 3),
                             cap=rnd(float(df.diesel_us.iloc[-1]) + ded, 2),
                             strikes=[float(k) for k in qt["strikes"]], q=qt["q"],
                             asks=[rnd(float(a), 3) for a in qt["p_ask"]], cost=rnd(qt["cost"] + qt["fee"]),
                             fee=rnd(qt["fee"], 2), fair=rnd(qt["fair"]))
    R["plan_now"] = dict(asof=str(t.date()), plans=plans)

    R["prices"] = dict(dates=[str(d.date()) for d in df.loc["2005-06-01":].index],
                       diesel=df.diesel_us.loc["2005-06-01":].round(3).tolist(),
                       diesel_ca=df.diesel_ca.loc["2005-06-01":].round(3).tolist(),
                       diesel_gulf=df.diesel_gulf.loc["2005-06-01":].round(3).tolist(),
                       diesel_east=df.diesel_east.loc["2005-06-01":].round(3).tolist())
    json.dump(R, open(os.path.join(RES, "study.json"), "w"), indent=1, default=lambda x: None)
    print("done", round(time.time() - t0, 1), "s")
    return R


if __name__ == "__main__":
    main()
