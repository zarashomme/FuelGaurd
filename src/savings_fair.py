"""Fair savings baselines: the trucker starts saving the same $269 a month on the day they would
start FuelGuard, with no head start.

Replay (2001-2026, each year at today's price):
  from_2001     saving starts with the test (same start as FuelGuard), carried year to year
  rolling_N     a new trucker: for every start year S, save from S and score years S..S+N-1;
                FuelGuard and no cover scored on the same windows (N = 3 and 5)
  since_1996    the old best case (5 years of saving before the test begins)
Actual prices:
  from_2022     saving starts January 2022 (same start as the check)
  from_2017     a 5-year head start, as a best case on actual prices
Writes results/savings_fair.json.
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


def score_years(runs, ys, nm):
    m = K.monthly(K.cat(runs, ys)).hedged
    k = max(1, int(np.ceil(0.05 * len(m))))
    return dict(bad25=float((m < 0.75 * nm).mean()), bad_months=int((m < 0.75 * nm).sum()), months=len(m),
                worst=float(m.min()), worst5=float(m.nsmallest(k).mean()))


def main():
    raw = data.weekly_long()
    R, _ = K.simulate(raw, extras=False)
    nm = K.normal_month(K.T)
    _, R["fuelguard"] = K.walk_forward(R, nm)
    EV = K.EVAL
    spikes = K.spike_years(R, nm, EV)
    out = dict(replay={}, rolling={}, actual={})

    R["save_2001"] = K.savings(R["none"], K.T, EV[0], carry=True)
    R["save_1996"] = K.savings(R["none"], K.T, K.YEARS[0], carry=True)
    R["save_yearly"] = K.savings(R["none"], K.T, EV[0], carry=False)
    for k in ("none", "save_yearly", "save_2001", "save_1996", "fuelguard"):
        s = score_years(R[k], EV, nm)
        s["spike_bad25"] = score_years(R[k], spikes, nm)["bad25"]
        s.update({f"credit_{a}": b for a, b in P.credit(R, k, EV, nm).items() if a in ("borrowed", "interest", "months_in_debt")})
        out["replay"][k] = s
    # full metric set for the same-start saver (for the main results table)
    import metrics as Mx
    calm = [y for y in EV if y not in spikes]
    m = Mx.frame_metrics(R["save_2001"], EV, nm, Mx.frame_metrics(R["none"], EV, nm))
    m["spike_bad25"] = K.score(K.cat(R["save_2001"], spikes), nm)["bad25"]
    m["calm_net_cost_month"] = K.score(K.cat(R["save_2001"], calm), nm)["net_cost_month"]
    out["replay_metrics_save_2001"] = m

    # a new trucker: start saving in year S and look only at the next N years
    for N in (1, 3, 5):
        rows = []
        for S in EV:
            ys = [y for y in range(S, S + N) if y in EV]
            if len(ys) < N:
                continue
            sv = K.savings(R["none"], K.T, S, carry=True)
            rows.append(dict(start=S, none=score_years(R["none"], ys, nm), save=score_years(sv, ys, nm),
                             fuelguard=score_years(R["fuelguard"], ys, nm), spike=any(y in spikes for y in ys)))
        agg = {}
        for k in ("none", "save", "fuelguard"):
            agg[k] = dict(bad25=float(np.mean([r[k]["bad25"] for r in rows])),
                          worst5=float(np.mean([r[k]["worst5"] for r in rows])),
                          worst=float(np.mean([r[k]["worst"] for r in rows])))
            sp = [r for r in rows if r["spike"]]
            agg[k]["bad25_windows_with_spike"] = float(np.mean([r[k]["bad25"] for r in sp]))
        agg["windows"] = len(rows)
        agg["fg_fewer_bad_than_save"] = int(sum(r["fuelguard"]["bad_months"] < r["save"]["bad_months"] for r in rows))
        agg["fg_tie_save"] = int(sum(r["fuelguard"]["bad_months"] == r["save"]["bad_months"] for r in rows))
        agg["save_fewer_bad_than_fg"] = int(sum(r["fuelguard"]["bad_months"] > r["save"]["bad_months"] for r in rows))
        out["rolling"][str(N)] = agg

    # actual prices
    df = data.weekly()
    pr = B.Pricer(df)
    A = {"none": {}}
    for Y in range(2017, 2027):
        A["none"][Y] = V.run_cover(df, pr, K.T, rule=None, start_year=Y, end=f"{Y}-12-31")
    yrs = list(range(2022, 2027))
    for lbl, S in (("from_2022", 2022), ("from_2017", 2017)):
        A[lbl] = K.savings(A["none"], K.T, S, carry=True)
        s = score_years(A[lbl], yrs, nm)
        s.update({f"credit_{a}": b for a, b in P.credit(A, lbl, yrs, nm).items() if a in ("borrowed", "months_in_debt")})
        s["balance_jan_2022"] = float(A[lbl][2022].balance.iloc[0])
        out["actual"][lbl] = s
    json.dump(K.rnd(out), open(os.path.join(ROOT, "results", "savings_fair.json"), "w"), indent=1)
    print(json.dumps(K.rnd(out), indent=1))


if __name__ == "__main__":
    main()
