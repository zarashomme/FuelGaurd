"""FuelGuard backtest engine.

Every strategy is run week by week on real EIA retail prices. Contracts are priced
by the fair-value model plus the bid/ask markup measured on real Kalshi quotes
(see calibrate.py), plus Kalshi's taker fee. Quantities are whole contracts on
Kalshi's real strike grids.

Timing conventions
  weekly   bought Monday t on the price at Monday t+1; covers week t+1's fuel.
  monthly  bought on the first Monday of the month on the price at the month's last
           Monday; covers that month's gallons.
  annual   "highest price this year" contracts, bought on the first Monday of January;
           a payout goes into a fuel reserve released evenly over the next 13 weeks.
  futures  linear position in the wholesale price, rolled monthly.
"""
import json
import math
import os

import numpy as np
import pandas as pd

import clients as C
import data
import model

HERE = os.path.dirname(__file__)
CAL_PATH = os.path.join(HERE, "..", "results", "calibration.json")

# Kalshi market specs (grids measured from the live listings)
MARKETS = {
    "diesel_weekly": dict(index="diesel_us", horizon="weekly", grid=0.02, kalshi="KXDIESELW", group="diesel_w"),
    "diesel_monthly": dict(index="diesel_us", horizon="monthly", grid=0.10, kalshi="KXDIESELMON", group="diesel_m"),
    "gas_weekly": dict(index="gas_us", horizon="weekly", grid=0.02, kalshi="KXAAAGASW", group="gas_w"),
    "gas_monthly": dict(index="gas_us", horizon="monthly", grid=0.05, kalshi="KXAAAGASM", group="gas_m"),
    "state_weekly": dict(index=None, horizon="weekly", grid=0.01, kalshi="KXAAAGASD<ST>", group="state"),
    "state_monthly": dict(index=None, horizon="monthly", grid=0.05, kalshi="KXAAAGASM<ST>", group="state"),
    "diesel_annual": dict(index="diesel_us", horizon="annual", grid=0.20, kalshi="KXDIESELMAXY", group="annual"),
    "gas_annual": dict(index="gas_us", horizon="annual", grid=0.25, kalshi="KXAAAGASMAX", group="annual"),
    "state_annual": dict(index=None, horizon="annual", grid=0.25, kalshi="KXAAAGASMAX<ST>", group="annual"),
}
FUTURES = {"diesel": "ulsd_nyh", "gas": "gasoline_nyh"}
FUT_COST_PER_GAL = 0.004          # commission + half-spread on NYMEX HO/RB, per gallon
FUT_CONTRACT_GAL = 42000

DEFAULT_MARKUP = {"diesel_w": 0.02, "diesel_m": 0.03, "gas_w": 0.01, "gas_m": 0.02, "state": 0.03, "annual": 0.03}


def load_markup():
    if os.path.exists(CAL_PATH):
        cal = json.load(open(CAL_PATH))
        return {g: cal["markup"][g] for g in cal["markup"]}
    return DEFAULT_MARKUP


def kalshi_fee(q, p):
    """Kalshi taker fee: 7% x contracts x P x (1-P), rounded up to the cent, per order."""
    return math.ceil(round(0.07 * q * p * (1 - p) * 100, 6)) / 100.0


class Pricer:
    def __init__(self, df, markup=None):
        self.df = df
        self.fv = {}
        self.markup = markup or load_markup()

    def fair(self, series):
        if series not in self.fv:
            self.fv[series] = model.FairValue(self.df, series)
        return self.fv[series]

    def ask(self, group, fair):
        m = self.markup[group]
        if isinstance(m, dict):  # markup by moneyness bucket
            edges = m["edges"]; vals = m["vals"]
            mk = np.array(vals)[np.clip(np.searchsorted(edges, fair, side="right") - 1, 0, len(vals) - 1)]
        else:
            mk = m
        return np.clip(fair + mk, 0.01, 0.99)


def ladder_strikes(ref, deductible, width, grid):
    k0 = math.ceil(round((ref + deductible) / grid, 6)) * grid
    n = max(1, int(round(width / grid)))
    return np.round(k0 + grid * np.arange(n), 4)


def contracts_per_strike(gallons, grid, coverage):
    """Whole contracts per strike; widen the effective spacing if a strike would get < 1."""
    step = grid
    while coverage * gallons * step < 0.75 and step < 1.0:
        step += grid
    return max(1, int(round(coverage * gallons * step))), step


def run_strategy(df, pricer, client, pump, strat, start="2006-01-01", end=None):
    """Return a weekly frame: profit, premium, fees, fair, payout for one client and strategy."""
    c = client if isinstance(client, dict) else C.CLIENTS[client]
    prof, fuel = C.weekly_profit(c, df, pump)
    idx = df.index[(df.index >= start) & ((end is None) | (df.index <= (end or df.index[-1])))]
    out = pd.DataFrame(0.0, index=idx, columns=["premium", "fees", "fair", "payout", "contracts", "max_per_strike"])
    out["unhedged"] = prof.reindex(idx)
    out["fuel"] = fuel.reindex(idx)
    # fuel-driven shortfall: take-home lost vs. a year in which prices stayed at their January level
    frozen = df.copy()
    for col in {pump, c["index"]}:
        frozen[col] = df[col].groupby(df.index.year).transform("first")
    prof0, _ = C.weekly_profit(c, frozen, pump)
    out["shortfall"] = (prof0 - prof).reindex(idx).clip(lower=0)
    kind = strat["kind"]
    if kind == "none":
        out["hedged"] = out.unhedged
        return out

    if kind == "combo":
        parts = [run_strategy(df, pricer, client, pump, s, start, end) for s in strat["parts"]]
        for col in ["premium", "fees", "fair", "payout", "contracts"]:
            out[col] = sum(p[col] for p in parts)
        out["max_per_strike"] = np.max([p["max_per_strike"] for p in parts], axis=0)
        out["hedged"] = out.unhedged - out.premium - out.fees + out.payout
        return out

    if kind == "futures":
        W = df[FUTURES[strat.get("fut_fuel", c["fuel"])]]
        beta = strat.get("beta", 1.0)
        months = _months(idx)
        for t0, t1, weeks in months:
            gal = FUT_CONTRACT_GAL if strat.get("whole_contract") else strat.get("coverage", 1.0) * c["gal_wk"] * len(weeks) * beta
            pnl = gal * (W.loc[t1] - W.loc[t0])
            out.loc[t1, "payout"] += pnl
            out.loc[t1, "fees"] += gal * FUT_COST_PER_GAL
            out.loc[t1, "contracts"] += gal / FUT_CONTRACT_GAL
        out["hedged"] = out.unhedged - out.fees + out.payout
        return out

    mk = MARKETS[strat["market"]]
    index = mk["index"] or c["index"]
    if strat.get("index_override"):
        index = strat["index_override"]
    fv = pricer.fair(index)
    S = df[index]
    grid = mk["grid"]
    cov = strat.get("coverage", 1.0)
    beta = strat.get("beta", 1.0)          # cross-hedge ratio ($ move of index per $ move of client fuel)
    ded = strat.get("deductible", 0.0) * (1 / beta if beta else 1)
    width = strat.get("width", 0.30) * (1 / beta if beta else 1)
    group = mk["group"]

    def buy(t, h, gallons, settle_fn, attribute_to, reserve_weeks=0):
        strikes = ladder_strikes(S.loc[t], ded, width, grid) if kind == "ladder" else \
            np.round([math.ceil(round((S.loc[t] + ded) / grid, 6)) * grid], 4)
        if kind == "single":
            q = max(1, int(round(cov * gallons * strat.get("notional", 0.10) * beta)))
            step = grid
        else:
            q, step = contracts_per_strike(gallons * beta, grid, cov)
            if step != grid:
                strikes = strikes[:: int(round(step / grid))]
        p_fair = fv.p_max_above(t, h, strikes) if mk["horizon"] == "annual" else fv.p_above(t, h, strikes)
        p_ask = pricer.ask(group, p_fair)
        prem = float((p_ask * q).sum())
        fee = float(sum(kalshi_fee(q, p) for p in p_ask))
        pay = settle_fn(strikes) * q
        out.loc[attribute_to, "premium"] += prem
        out.loc[attribute_to, "fees"] += fee
        out.loc[attribute_to, "fair"] += float((p_fair * q).sum())
        out.loc[attribute_to, "contracts"] += q * len(strikes)
        out.loc[attribute_to, "max_per_strike"] = max(out.loc[attribute_to, "max_per_strike"], q)
        return pay

    if mk["horizon"] == "weekly":
        for t0, t1 in zip(idx[:-1], idx[1:]):
            pay = buy(t0, 1, c["gal_wk"], lambda K: float((S.loc[t1] > K).sum()), t1)
            out.loc[t1, "payout"] += pay
    elif mk["horizon"] == "monthly":
        for t0, t1, weeks in _months(idx):
            h = max((t1 - t0).days / 7.0, 0.5)
            gal = c["gal_wk"] * len(weeks)
            pay = buy(t0, h, gal, lambda K: float((S.loc[t1] > K).sum()), t1)
            out.loc[t1, "payout"] += pay
    elif mk["horizon"] == "annual":
        years = pd.Series(idx, index=idx).groupby(idx.year)
        for y, wk in years:
            wk = wk.index
            t0, tend = wk[0], wk[-1]
            h = max((tend - t0).days / 7.0, 1)
            gal = c["gal_wk"] * strat.get("cover_weeks", 26)
            path = S.loc[t0:tend]
            hit_time = {}

            def settle(K):
                n = 0.0
                for k in K:
                    hit = path[path > k]
                    if len(hit):
                        n += 1; hit_time[k] = hit.index[0]
                return n
            strikes = ladder_strikes(S.loc[t0], ded, width, grid)
            q, step = contracts_per_strike(gal * beta, grid, cov)
            if step != grid:
                strikes = strikes[:: int(round(step / grid))]
            p_fair = fv.p_max_above(t0, h, strikes)
            p_ask = pricer.ask(group, p_fair)
            # bought upfront in January, billed to the client in equal weekly installments
            n = len(wk)
            out.loc[wk, "premium"] += float((p_ask * q).sum()) / n
            out.loc[wk, "fees"] += float(sum(kalshi_fee(q, p) for p in p_ask)) / n
            out.loc[wk, "fair"] += float((p_fair * q).sum()) / n
            out.loc[t0, "contracts"] += q * len(strikes)
            out.loc[t0, "max_per_strike"] = q
            settle(strikes)
            rel = strat.get("reserve_weeks", 26)
            for k, th in hit_time.items():
                pos = idx.get_loc(th)
                for j in range(rel):
                    if pos + j < len(idx):
                        out.iloc[pos + j, out.columns.get_loc("payout")] += q / rel
    out["hedged"] = out.unhedged - out.premium - out.fees + out.payout
    return out


def _months(idx):
    s = pd.Series(idx, index=idx)
    res = []
    for _, wk in s.groupby([idx.year, idx.month]):
        w = wk.index
        if len(w) >= 2:
            res.append((w[0], w[-1], w))
    return res


# ---------------------------------------------------------------- metrics

def monthly(out):
    g = out.groupby(out.index.to_period("M"))
    return g[["unhedged", "hedged", "premium", "fees", "fair", "payout", "fuel", "shortfall"]].sum()


def metrics(out, start="2022-01-01", end=None):
    o = out[(out.index >= start) & ((end is None) | (out.index <= (end or out.index[-1])))]
    m = monthly(o)
    n = len(m)
    k = max(1, int(math.ceil(0.05 * n)))
    u, h = m.unhedged, m.hedged
    cvar_u = u.nsmallest(k).mean()
    cvar_h = h.nsmallest(k).mean()
    worst_u, worst_h = u.min(), h.min()
    prem = (m.premium + m.fees).mean()
    load = (m.premium + m.fees - m.fair).mean()          # expected cost of insurance
    netcost = (m.premium + m.fees - m.payout).mean()     # realised cost in this window
    thresh = 0.8 * u.median()
    he = 1 - h.var() / u.var() if u.var() > 0 else 0
    short = o.shortfall.sum()
    return dict(
        fuel_shortfall_per_month=short / n,
        payback_share=(o.payout.sum() / short) if short > 0 else np.nan,
        net_payback_share=((o.payout - o.premium - o.fees).sum() / short) if short > 0 else np.nan,
        months=n,
        avg_profit_unhedged=u.mean(), avg_profit_hedged=h.mean(),
        worst_month_unhedged=worst_u, worst_month_hedged=worst_h,
        worst_week_unhedged=o.unhedged.min(), worst_week_hedged=o.hedged.min(),
        cvar95_unhedged=cvar_u, cvar95_hedged=cvar_h,
        tail_relief=cvar_h - cvar_u,
        premium_per_month=prem, load_per_month=load, net_cost_per_month=netcost,
        payout_per_month=m.payout.mean(),
        relief_per_premium=(cvar_h - cvar_u) / prem if prem > 0 else np.nan,
        relief_per_load=(cvar_h - cvar_u) / load if load > 0 else np.nan,
        cost_share_of_profit=prem / u.mean(),
        load_share_of_profit=load / u.mean(),
        bad_months_unhedged=float((u < thresh).mean()), bad_months_hedged=float((h < thresh).mean()),
        hedge_effectiveness=he,
        max_contracts_per_strike=float(o.max_per_strike.max()),
    )
