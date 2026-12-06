"""Paper figures, drawn from results/study.json (plus one weekly rerun for the 2026 replay).

Colour roles (validated, dataviz reference palette): blue = with FuelGuard, orange = money paid
out, grey = no cover, ink (dashed) = on-time surcharge, a reference our client cannot get. Orange is below 3:1 on white, so it is
always direct-labelled.
"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.dates as mdates
import numpy as np
import pandas as pd

import backtest as B
import clients as C
import cover as V
import data

ROOT = os.path.join(os.path.dirname(__file__), "..")
OUT = os.path.join(ROOT, "paper", "figures")
BLUE, ORANGE, GREY, INK, INK2, GRID, AXIS = "#257de0", "#f47230", "#9a9a9a", "#191919", "#666666", "#e7e7e7", "#c2c2c2"

plt.rcParams.update({
    "font.family": "sans-serif", "font.sans-serif": ["Segoe UI", "Arial", "DejaVu Sans"],
    "font.size": 8.5, "axes.titlesize": 9.5, "axes.titleweight": "bold", "axes.titlelocation": "left",
    "axes.edgecolor": AXIS, "axes.labelcolor": INK2, "xtick.color": INK2, "ytick.color": INK2,
    "axes.spines.top": False, "axes.spines.right": False, "axes.grid": True, "grid.color": GRID,
    "grid.linewidth": 0.6, "axes.axisbelow": True, "lines.linewidth": 1.6, "legend.frameon": False,
    "savefig.dpi": 220, "savefig.bbox": "tight",
})


def k(x, _=None):
    sign = "−" if x < 0 else ""
    x = abs(x)
    if x >= 1000 and x % 1000 == 0:
        return f"{sign}${x/1000:,.0f}k"
    return f"{sign}${x:,.0f}"


def save(fig, name):
    os.makedirs(OUT, exist_ok=True)
    fig.savefig(os.path.join(OUT, name + ".pdf"))
    fig.savefig(os.path.join(OUT, name + ".png"))
    plt.close(fig)


def fig_takehome(R):
    """Monthly take-home 2022-2026: no surcharge, no surcharge + FuelGuard, with surcharge."""
    f = R["final"]["s"]
    s = R["surcharge"]["by_delay"]["0"]["s"]
    x = pd.PeriodIndex(f["months"], freq="M").to_timestamp()
    fig, ax = plt.subplots(figsize=(6.9, 2.35))
    normal = R["meta"]["takehome_wk"] * 52 / 12
    ax.axhline(0.75 * normal, color=AXIS, lw=0.8)
    ax.text(x[24], 0.75 * normal - 330, "bad month: 25% below a normal month", color=INK2, fontsize=7.5)
    ax.plot(x, s["unhedged"], color=INK, lw=1.0, ls=(0, (4, 2)), label="Reference: surcharge paid on time")
    ax.plot(x, f["unhedged"], color=GREY, lw=1.6, label="No surcharge, no cover")
    ax.plot(x, f["hedged"], color=BLUE, lw=2.0, label="No surcharge + FuelGuard")
    ax.yaxis.set_major_formatter(k)
    ax.set_ylabel("Take-home per month")
    ax.xaxis.set_major_locator(mdates.YearLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%Y"))
    i = int(np.argmin(f["unhedged"]))
    ax.annotate(f"worst month, no cover: ${f['unhedged'][i]:,.0f}", (x[i], f["unhedged"][i]),
                xytext=(x[38], 2250), color=INK2, fontsize=7.5, arrowprops=dict(arrowstyle="-", color=AXIS))
    j = int(np.argmin(f["hedged"]))
    ax.annotate(f"worst month with FuelGuard: ${f['hedged'][j]:,.0f}", (x[j], f["hedged"][j]),
                xytext=(x[38], 2750), color=BLUE, fontsize=7.5, arrowprops=dict(arrowstyle="-", color=BLUE))
    ax.legend(loc="upper left", ncol=3, fontsize=7.5, bbox_to_anchor=(0, 1.13))
    ax.set_ylim(1500, 8000)
    save(fig, "fig1_takehome")


def fig_replay(df, pr):
    """2026: how the product works, week by week."""
    T = C.TRUCKERS["trucker"]
    o = V.run_cover(df, pr, T, rule=dict(kind="budget", x=0.05), start_year=2025)
    y = [r for r in o.attrs["years"] if r["year"] == 2026][0]
    w = o.loc["2026"]
    P = df.diesel_us.loc["2026"]
    fig, (a1, a2) = plt.subplots(2, 1, figsize=(6.9, 3.4), sharex=True, gridspec_kw=dict(height_ratios=[1.35, 1]))
    for kk in y["strikes"]:
        a1.axhline(kk, color=ORANGE, lw=0.6, alpha=0.45)
    a1.plot(P.index, P.values, color=INK, lw=1.6)
    a1.axhline(y["ref"], color=GREY, lw=1.0)
    a1.axhline(w.cap_price.iloc[0], color=BLUE, lw=1.4)
    a1.set_ylim(y["ref"] - 0.35, 6.9)
    a1.text(P.index[1], y["ref"] - 0.24, f"January price ${y['ref']:.2f}", color=INK2, fontsize=7.5)
    a1.text(P.index[1], w.cap_price.iloc[0] + 0.06, f"capped price ${w.cap_price.iloc[0]:.2f} (January + {y['trigger']*100:.0f}¢)",
            color=BLUE, fontsize=7.5)
    a1.text(P.index[1], y["strikes"][-1] + 0.06, f"ladder: {len(y['strikes'])} strikes × {y['q']:,} contracts",
            color=INK2, fontsize=7.5)
    hits = w[w.payout_raw > 0]
    a1.scatter(hits.index, P.reindex(hits.index), s=22, color=ORANGE, edgecolor="white", lw=1.2, zorder=3)
    n_hit = len(y["touched"])
    a1.annotate(f"{'all' if n_hit == len(y['strikes']) else n_hit} strikes touched by {hits.index[-1]:%B}:\n"
                f"${int(hits.payout_raw.sum()):,} paid onto the card",
                (hits.index[-1], P[hits.index[-1]]), xytext=(P.index[len(P) // 2 - 6], 6.35), textcoords="data",
                fontsize=7.5, ha="center",
                color=INK2, arrowprops=dict(arrowstyle="-", color=AXIS))
    a1.set_ylabel("Diesel, $/gal (EIA)")
    a1.set_title("2026: the contracts pay as diesel climbs; the card spends it above the cap")
    a2.bar(w.index, w.payout, width=5, color=ORANGE, label="card pays at the pump")
    a2.plot(w.index, w.card, color=BLUE, lw=1.6, label="card balance")
    a2.yaxis.set_major_formatter(k)
    a2.legend(loc="upper right", ncol=2, fontsize=7.5)
    a2.set_ylim(0, w.card.max() * 1.25)
    out = w[(w.card == 0) & (w.index > hits.index[0])]
    if len(out):
        a2.annotate(f"card empty from {out.index[0]:%b %-d}: rest of the year uncovered", (out.index[0], 0), xytext=(8, 30), textcoords="offset points",
                    fontsize=7.5, color=INK2, arrowprops=dict(arrowstyle="-", color=AXIS))
    a2.xaxis.set_major_locator(mdates.MonthLocator())
    a2.xaxis.set_major_formatter(mdates.DateFormatter("%b"))
    save(fig, "fig2_replay2026")


def fig_insurance(R):
    """Premiums vs payouts by year, 2006-2026."""
    rows = R["final"]["by_year"]
    yrs = [r["year"] for r in rows]
    fig, ax = plt.subplots(figsize=(3.35, 2.45))
    xx = np.arange(len(yrs))
    ax.bar(xx - 0.2, [r["premium"] for r in rows], width=0.38, color=GREY, label="premium paid")
    ax.bar(xx + 0.2, [r["payout"] for r in rows], width=0.38, color=ORANGE, label="payout received")
    ax.set_xticks(xx[::4], [str(y) for y in yrs[::4]])
    ax.yaxis.set_major_formatter(k)
    ax.legend(loc="upper left", fontsize=7.5)
    for r, xi in zip(rows, xx):
        if r["payout"] > 10000:
            ax.text(xi + 0.2, r["payout"] + 300, k(r["payout"]), ha="center", fontsize=7, color=INK2)
    ax.set_title("It works like insurance")
    save(fig, "fig3_insurance")


def fig_design(R):
    """Worst-month change for each design tried, 2022-2026."""
    D = R["designs"]
    names = ["1 diesel futures contract (42,000 gal)", "Weekly ladder (Kalshi, renewed weekly)",
             "Monthly ladder (Kalshi, renewed monthly)", "Gas contracts in place of diesel",
             "Annual cover, +100¢ trigger", "Annual cover, budget rule (final)"]
    labels = ["Futures (1 contract)", "Weekly ladder", "Monthly ladder", "Gas for diesel", "Annual, +100¢",
              "Annual, budget rule"]
    v = [D[n]["m"]["worst_hedged"] - D[n]["m"]["worst_unhedged"] for n in names]
    fig, ax = plt.subplots(figsize=(3.35, 2.45))
    yy = np.arange(len(v))[::-1]
    shown = [max(x, -400) for x in v]
    ax.barh(yy, shown, height=0.55, color=[BLUE if i >= 4 else GREY for i in range(len(v))])
    ax.set_yticks(yy, labels)
    ax.axvline(0, color=AXIS, lw=0.8)
    for yi, x, s in zip(yy, v, shown):
        lab = f"{'+' if x >= 0 else '−'}${abs(x):,.0f}"
        if x < -400:
            lab += " (off scale)"
        ax.text(max(s, 0) + 30, yi, lab, va="center", fontsize=7.5, color=INK)
    ax.set_xlim(-450, 1900)
    ax.xaxis.set_major_formatter(k)
    ax.set_title("Worst-month change, 2022–26")
    ax.grid(axis="y", visible=False)
    save(fig, "fig4_designs")


def pipeline_rows(R):
    """The improvement pipeline: each step's worst month, bad months and payback, Jan 2022 - Nov 2026."""
    D, X = R["designs"], R["stress"]["release"]
    best = max(R["rules"]["table"].items(), key=lambda kv: kv[1]["eval"]["worst_hedged"])
    return [
        ("No cover", D["No cover"]["m"], "base"),
        ("1 diesel futures contract", D["1 diesel futures contract (42,000 gal)"]["m"], "drop"),
        ("Weekly Kalshi ladder", D["Weekly ladder (Kalshi, renewed weekly)"]["m"], "drop"),
        ("Monthly Kalshi ladder", D["Monthly ladder (Kalshi, renewed monthly)"]["m"], "drop"),
        ("Gas contracts for diesel", D["Gas contracts in place of diesel"]["m"], "drop"),
        ("Annual cover, payouts as lump sums", X["lump"], "step"),
        ("+ card paying above January's price", X["card_from_january"], "step"),
        ("+ card paying above the cap = FuelGuard", X["card"], "final"),
        (f"Same, best rule with hindsight ({best[0]})", best[1]["eval"], "hind"),
    ]


def fig_pipeline(R):
    rows = pipeline_rows(R)
    ref = R["surcharge"]["by_delay"]["0"]["m"]["worst_unhedged"]
    base = rows[0][1]["worst_hedged"]
    fig, ax = plt.subplots(figsize=(6.9, 2.75))
    yy = np.arange(len(rows))[::-1]
    for yi, (n, m, kind) in zip(yy, rows):
        v = m["worst_hedged"]
        col = {"base": GREY, "drop": "#cfcfcf", "step": "#a9c9ef", "final": BLUE, "hind": "white"}[kind]
        ax.barh(yi, max(v, 0), height=0.62, color=col, edgecolor=BLUE if kind == "hind" else "none",
                hatch="////" if kind == "hind" else None, lw=0.8)
        if v < 0:
            lab = f"{k(v)} (off chart): margin calls"
            ax.text(60, yi, lab, va="center", fontsize=7.5, color=INK)
            continue
        extra = f"{m['bad_hedged']*100:.0f}% bad months"
        if kind != "base":
            extra += f" · {m['payback']*100:.0f}% of losses paid back"
        light = kind in ("drop", "step", "hind")
        ax.text(v - 70, yi, k(v), va="center", ha="right", fontsize=8, color=INK if light else "white",
                fontweight="bold" if kind == "final" else None,
                bbox=dict(boxstyle="square,pad=0.15", fc="white", ec="none") if kind == "hind" else None)
        ax.text(4330, yi, extra, va="center", fontsize=7.5, color=INK if kind == "final" else INK2,
                fontweight="bold" if kind == "final" else None)
    ax.axvline(base, color=GREY, lw=0.9)
    ax.axvline(ref, color=INK, lw=1.0, ls=(0, (4, 2)))
    ax.text(ref + 60, len(rows) - 0.1, f"reference: surcharge paid on time ({k(ref)}), which our client cannot get",
            fontsize=7.5, color=INK, va="center")
    ax.set_ylim(-0.6, len(rows) + 0.2)
    ax.set_yticks(yy, [r[0] for r in rows], fontsize=8)
    for t, (_, _, kind) in zip(ax.get_yticklabels(), rows):
        if kind == "final":
            t.set_fontweight("bold")
    ax.set_xlim(0, 7300)
    ax.set_xticks([0, 1000, 2000, 3000, 4000])
    ax.xaxis.set_major_formatter(k)
    ax.grid(axis="y", visible=False)
    ax.set_xlabel("Worst month of take-home, Jan 2022 – Nov 2026 (higher is better)")
    ax.set_title("What we tried, and what each change fixed")
    save(fig, "fig4_pipeline")


def fig_robust(R):
    """Worst-month improvement across every rule and stress test."""
    rows = []
    for n, v in R["rules"]["table"].items():
        rows.append(("Trigger rules", n, v["eval"]["worst_hedged"] - v["eval"]["worst_unhedged"]))
    wf = R["rules"]["walk_forward"]["m"]
    rows.append(("Trigger rules", "Walk-forward pick (past data only)", wf["worst_hedged"] - wf["worst_unhedged"]))
    S = R["stress"]
    for n, m in S["regions"].items():
        rows.append(("Pump location", n, m["worst_hedged"] - m["worst_unhedged"]))
    for n, m in S["catchup"].items():
        rows.append(("Fuel passed to rates", f"{float(n)*100:.0f}% passed through", m["cover"]["worst_hedged"] - m["cover"]["worst_unhedged"]))
    rows.append(("Costs and design", "Premiums +30%", S["premium_plus30"]["worst_hedged"] - S["premium_plus30"]["worst_unhedged"]))
    rows.append(("Costs and design", "Payouts as lump sums (no card)", S["release"]["lump"]["worst_hedged"] - S["release"]["lump"]["worst_unhedged"]))
    rows.append(("Costs and design", "Buy only after a spike starts", S["buy_timing"]["after_spike"]["worst_hedged"] - S["buy_timing"]["after_spike"]["worst_unhedged"]))
    left = [r for r in rows if r[0] == "Trigger rules"]
    right = [r for r in rows if r[0] != "Trigger rules"]
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.0), gridspec_kw=dict(wspace=0.95))
    for ax, part in zip(axes, (left, right)):
        y = 0
        ticks, labs = [], []
        grp_prev = None
        for g, n, v in part:
            if g != grp_prev:
                if grp_prev is not None:
                    y -= 0.5
                ticks.append(y); labs.append(g); y -= 1
                grp_prev = g
            head = n == R["rules"]["headline"]
            col = BLUE if v > 0 else GREY
            ax.plot([0, v], [y, y], color=col, lw=1.2)
            ax.scatter([v], [y], s=30 if head else 16, color=col, edgecolor="white", lw=1.0, zorder=3)
            ax.text(v + (40 if v >= 0 else -40), y, f"{'+' if v >= 0 else '−'}${abs(v):,.0f}", va="center",
                    ha="left" if v >= 0 else "right", fontsize=6.8, color=INK)
            ticks.append(y)
            labs.append(n + (" (headline)" if head else ""))
            y -= 1
        ax.set_yticks(ticks, labs, fontsize=7)
        for t in ax.get_yticklabels():
            if t.get_text() in {r[0] for r in rows}:
                t.set_fontweight("bold"); t.set_color(INK)
        ax.tick_params(axis="y", length=0)
        ax.axvline(0, color=INK2, lw=0.8)
        ax.set_xlim(-950, 1900)
        ax.set_ylim(y + 0.3, 0.7)
        ax.xaxis.set_major_formatter(k)
        ax.set_xticks([-500, 0, 500, 1000, 1500])
        ax.grid(axis="y", visible=False)
    fig.supxlabel("Change in worst month of take-home vs no cover, Jan 2022 – Nov 2026", fontsize=8, color=INK2, y=-0.02)
    axes[0].set_title("The result does not hang on one choice", loc="left")
    save(fig, "fig5_robustness")


def fig_capacity(R):
    cap = R["capacity"]
    c = cap["curve"]
    fig, ax = plt.subplots(figsize=(3.35, 2.2))
    m = [r["multiple"] for r in c]
    ax.plot(m, [r["truckers_10"] for r in c], color=BLUE, marker="o", ms=4, label="FuelGuard buys 10% of volume")
    ax.plot(m, [r["truckers_25"] for r in c], color=INK, marker="o", ms=4, lw=1.1, label="25% of volume")
    ax.set_xscale("log"); ax.set_yscale("log")
    ax.axhline(1000, color=AXIS, lw=0.8)
    ax.text(1.0, 1250, "1,000 truckers", fontsize=7.5, color=INK2)
    from matplotlib.ticker import FuncFormatter
    ax.xaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}×"))
    ax.yaxis.set_major_formatter(FuncFormatter(lambda v, _: f"{v:,.0f}"))
    ax.set_xlabel("Annual diesel market size, × today")
    ax.set_ylabel("Truckers served")
    ax.legend(loc="lower right", fontsize=7)
    ax.set_title("Today's market serves about one trucker")
    save(fig, "fig6_capacity")


def main():
    R = json.load(open(os.path.join(ROOT, "results", "study.json")))
    df = data.weekly()
    pr = B.Pricer(df)
    fig_takehome(R)
    fig_replay(df, pr)
    fig_insurance(R)
    fig_design(R)
    fig_pipeline(R)
    fig_robust(R)
    fig_capacity(R)
    print("figures written to", OUT)


if __name__ == "__main__":
    main()
