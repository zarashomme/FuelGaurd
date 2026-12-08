"""Recent years on actual prices (Jan 2022 - latest week), in the trucker's own money terms.

Strategies, all on the same $269-a-month budget where they cost money:
  none           absorb it, borrow below 75% of normal at 24% APR (product.credit)
  reserve_2022   put the same money in savings from Jan 2022 (the realistic saver: no 25-year head start)
  monthly        Kalshi monthly diesel contracts as listed
  upfront        FuelGuard's ladder and card, but the trucker pays the premium in one January lump
  fuelguard      the product: January ladder, monthly instalments, capped fuel card
Writes results/recent.json.
"""
import json
import os

import numpy as np

import backtest as B
import compare as K
import cover as V
import data
import product as P

ROOT = os.path.join(os.path.dirname(__file__), "..")


def fg(df, pr, c, Y, d, pay):
    t0 = df.index[df.index.year == Y][0]
    qt = V.quote(df, pr, t0, d, c["gal_wk"])
    cov = K.budget_year(c) / ((qt["cost"] + qt["fee"]) * K.finance_factor(pay))
    return V.run_cover(df, pr, c, rule=dict(kind="fixed", x=d), start_year=Y, end=f"{Y}-12-31",
                       coverage=cov, pay=pay)


def main():
    picks = {int(k): v for k, v in json.load(open(os.path.join(ROOT, "results", "compare.json")))
             ["fuelguard_strike_by_year"].items()}
    nm = K.normal_month(K.T)
    df = data.weekly()
    pr = B.Pricer(df)
    yrs = list(range(2022, 2027))
    R = {k: {} for k in ("none", "monthly", "upfront", "fuelguard")}
    for Y in yrs:
        R["none"][Y] = V.run_cover(df, pr, K.T, rule=None, start_year=Y, end=f"{Y}-12-31")
        R["monthly"][Y] = K.ladder(df, pr, K.T, Y, "diesel_monthly", 0.60)
        R["upfront"][Y] = fg(df, pr, K.T, Y, picks[Y], "upfront")
        R["fuelguard"][Y] = fg(df, pr, K.T, Y, picks[Y], "monthly")
    R["reserve_2022"] = K.savings(R["none"], K.T, 2022, carry=True)

    out = dict(through=str(df.index[-1].date()), normal_month=nm, strike_start=picks and {y: picks[y] for y in yrs},
               total={}, by_year={})
    for k, runs in R.items():
        o = K.cat(runs, yrs)
        m = K.monthly(o)
        s = K.score(o, nm)
        fin = m.finance if "finance" in m else 0.0
        spend = float((m.premium + m.fees + fin).sum())
        cr = P.credit(R, k, yrs, nm)
        # kalshi_paid: what the contracts paid (payback uses this); payout: what has reached the trucker so
        # far (the rest of 2026's payouts is still on the card until 31 December); fuel_rise: take-home
        # lost to diesel rising above each January's price
        kalshi = float(o.payout_raw.sum()) if "payout_raw" in o and float(o.payout_raw.sum()) > 0 else float(m.payout.sum())
        out["total"][k] = dict(bad25=s["bad25"], bad_months=int((m.hedged < 0.75 * nm).sum()), months=len(m),
                               worst=s["worst"], worst5=s["worst5"], paid=spend, payout=float(m.payout.sum()),
                               kalshi_paid=kalshi, card_left=float(o.card.iloc[-1]) if "card" in o else 0.0,
                               fuel_rise=float(m.shortfall.sum()), payback=kalshi / float(m.shortfall.sum()),
                               borrowed=cr["borrowed"], interest=cr["interest"], months_in_debt=cr["months_in_debt"],
                               peak_debt=cr["peak_debt"], largest_payment=float((m.premium + m.fees + fin).max()))
        for Y in yrs:
            my = K.monthly(runs[Y])
            finy = my.finance if "finance" in my else 0.0
            out["by_year"].setdefault(str(Y), {})[k] = dict(
                bad_months=int((my.hedged < 0.75 * nm).sum()), worst=float(my.hedged.min()),
                paid=float((my.premium + my.fees + finy).sum()), payout=float(my.payout.sum()),
                fuel_rise=float(my.shortfall.sum()), january=float(my.hedged.iloc[0]),
                borrowed=float(cr["borrowed_by_year"].get(Y, 0.0)))
    json.dump(K.rnd(out), open(os.path.join(ROOT, "results", "recent.json"), "w"), indent=1)
    for k, v in out["total"].items():
        print(k, {a: round(b, 3) if isinstance(b, float) else b for a, b in v.items()})
    for Y, v in out["by_year"].items():
        print(Y, {k: (x["bad_months"], round(x["payout"]), round(x["paid"]), round(x["borrowed"]), round(x["january"]))
                  for k, x in v.items()})


if __name__ == "__main__":
    main()
