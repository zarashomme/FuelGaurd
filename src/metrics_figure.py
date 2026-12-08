"""Main comparison figure (reads results/metrics.json, writes paper/figures/p5_compare.pdf|png).

Top row: 2001-2026 replay at today's prices. Bottom row: actual prices, Jan 2022 - Nov 2026.
Columns: the three primary metrics (bad-month rate, worst-5% average, worst month).
"""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = os.path.join(os.path.dirname(__file__), "..")
OUT = os.path.join(ROOT, "paper", "figures")
M = json.load(open(os.path.join(ROOT, "results", "metrics.json")))
S = json.load(open(os.path.join(ROOT, "results", "savings_fair.json")))
M["replay"]["save_2001"] = S["replay_metrics_save_2001"]           # saving starts with the test, like FuelGuard
M["actual_2022_2026"]["save_2022"] = S["actual"]["from_2022"]       # saving starts Jan 2022, like the check

FG, KAL, SAV, NONE, REF = "#257de0", "#f47230", "#00b894", "#8a8a8a", "#c9c9c9"
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 7.5, "axes.edgecolor": INK2, "axes.labelcolor": INK,
                     "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True})

rows = [
    ("replay", "2001-2026 replay", [
        ("none", "No cover", NONE), ("save_2001", "Saving from 2001, kept 26 years", SAV),
        ("monthly", "Kalshi monthly, as listed", KAL), ("sept", "Kalshi yearly, bought Sept", KAL),
        ("fuelguard", "FuelGuard", FG),
        ("futures", "Ref: futures lock, no margin calls", REF), ("surcharge", "Ref: on-time surcharge", REF)]),
    ("actual_2022_2026", "Actual prices, 2022-Nov 2026", [
        ("none", "No cover", NONE), ("save_2022", "Saving from Jan 2022", SAV),
        ("monthly", "Kalshi monthly, as listed", KAL), ("fuelguard", "FuelGuard", FG)]),
]
metrics = [("bad25", "Bad-month rate, %\n(lower is better)", lambda v: f"{100 * v:.1f}%", 100),
           ("worst5", "Worst-5% month, $\n(higher is better)", lambda v: f"${v:,.0f}", 1),
           ("worst", "Worst month, $\n(higher is better)", lambda v: f"${v:,.0f}", 1)]

fig, axes = plt.subplots(2, 3, figsize=(7.0, 4.1), sharey="row",
                         gridspec_kw={"height_ratios": [7, 4.3]})
for r, (key, title, strats) in enumerate(rows):
    ys = np.arange(len(strats))[::-1]
    for c, (mk, mlab, fmt, scale) in enumerate(metrics):
        a = axes[r, c]
        vals = [M[key][s][mk] for s, _, _ in strats]
        a.barh(ys, [scale * v for v in vals], color=[col for _, _, col in strats], height=0.64)
        top = max(scale * v for v in vals)
        for y, v in zip(ys, vals):
            a.text(scale * v + top * 0.02, y, fmt(v), va="center", fontsize=6.5, color=INK)
        a.axvline(scale * vals[0], color=INK2, lw=0.8, ls=":")
        a.set_xlim(0, top * 1.32)
        a.grid(axis="y", visible=False)
        a.tick_params(axis="x", labelsize=6.5)
        a.set_xlabel(mlab, fontsize=7, color=INK2)
        if c == 0:
            a.set_yticks(ys, [lab for _, lab, _ in strats])
            a.set_title(title, fontsize=8, color=INK, loc="left", fontweight="bold")
fig.tight_layout(h_pad=0.8, w_pad=0.6)
for ext in ("pdf", "png"):
    fig.savefig(os.path.join(OUT, f"p5_compare.{ext}"), dpi=200)
