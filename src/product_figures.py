"""Product figures (reads results/product.json, writes paper/figures/p*.pdf|png)."""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = os.path.join(os.path.dirname(__file__), "..")
OUT = os.path.join(ROOT, "paper", "figures")
P = json.load(open(os.path.join(ROOT, "results", "product.json")))

FG, KAL, SAV, NONE, FUT = "#257de0", "#f47230", "#00b894", "#8a8a8a", "#6a4ce2"
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "axes.edgecolor": INK2, "axes.labelcolor": INK,
                     "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
                     "legend.frameon": False})


def save(fig, name):
    fig.tight_layout()
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(OUT, f"{name}.{ext}"), dpi=200)
    plt.close(fig)


# p1: the iteration pipeline, one change at a time, same $269 a month
labels = ["No cover", "Kalshi weekly, as listed", "Kalshi monthly, as listed",
          "Kalshi yearly, bought Sept (as listed)", "(1) Early: yearly bought Jan, paid upfront",
          "(2) + At the pump: capped fuel card", "     + strike start tuned (no hindsight)",
          "(3) + Monthly instalments = FuelGuard"]
st = P["iterations"]["steps"]
vals_all = [P["iterations"]["none"]["all"]["bad25"]] + [s["all"]["bad25"] for s in st]
vals_sp = [P["iterations"]["none"]["spike"]["bad25"]] + [s["spike"]["bad25"] for s in st]
cols = [NONE, KAL, KAL, KAL, KAL, KAL, KAL, FG]
fig, ax = plt.subplots(1, 2, figsize=(7.0, 2.6), sharey=True)
ys = np.arange(len(labels))[::-1]
for a, vals, ttl in ((ax[0], vals_all, "Bad months, all years 2001-2026 (%)"),
                     (ax[1], vals_sp, "Bad months, the 7 spike years (%)")):
    a.barh(ys, [100 * v for v in vals], color=cols, height=0.62)
    for y, v in zip(ys, vals):
        a.text(100 * v + 0.3, y, f"{100 * v:.1f}%", va="center", fontsize=7, color=INK)
    a.axvline(100 * vals[0], color=INK2, lw=0.8, ls=":")
    a.set_xlabel(ttl)
    a.grid(axis="y", visible=False)
ax[0].set_yticks(ys, labels)
ax[0].set_xlim(0, 14); ax[1].set_xlim(0, 30)
save(fig, "p1_iterations")

# p2: what floating it on credit costs, spike years
pr = P["practice"]
yrs = sorted({int(y) for k in ("none", "fuelguard", "save_reserve") for y in pr[k]["credit"]["borrowed_by_year"]})
fig, ax = plt.subplots(figsize=(3.5, 2.4))
w = 0.27
for i, (k, lbl, c) in enumerate((("none", "No cover", NONE), ("save_reserve", "Reserve since 1996", SAV),
                                  ("fuelguard", "FuelGuard", FG))):
    b = pr[k]["credit"]["borrowed_by_year"]
    ax.bar(np.arange(len(yrs)) + (i - 1) * w, [b.get(str(y), 0) / 1000 for y in yrs], w, color=c, label=lbl)
ax.set_xticks(range(len(yrs)), yrs)
ax.set_ylabel("Borrowed on credit ($k)")
ax.set_title("Cash borrowed to keep each month above 75% of normal", fontsize=7.5, color=INK)
ax.legend(fontsize=7, loc="upper left")
ax.grid(axis="x", visible=False)
save(fig, "p2_credit")

# p3: futures need cash on hand
fu = P["futures"]
fig, ax = plt.subplots(figsize=(3.5, 3.0))
x = [r["buffer"] / 1000 for r in fu["right_sized_with_buffer"]]
ax.plot(x, [100 * r["bad25"] for r in fu["right_sized_with_buffer"]], color=FUT, lw=2, marker="o", ms=3.5,
        label="Futures lock sized to one truck")
ax.axhline(100 * fu["fuelguard"]["bad25"], color=FG, lw=1.6, label="FuelGuard (no cash needed)")
ax.axhline(100 * P["iterations"]["none"]["all"]["bad25"], color=NONE, lw=1.2, ls=":", label="No cover")
one = fu["one_contract_one_truck"][:2]
ax.scatter([r["buffer"] / 1000 for r in one], [100 * r["bad25"] for r in one], color=KAL, zorder=3, s=22,
           label="One NYMEX contract (42,000 gal), one truck")
ax.set_xlabel("Cash the trucker keeps on hand for margin calls ($k)")
ax.set_ylabel("Bad months (%)")
ax.set_ylim(0, 13)
for r in one:
    ax.annotate(f"initial margin\n${r['buffer']/1000:.0f}k", (r["buffer"] / 1000, 100 * r["bad25"]), xytext=(0, -20),
                textcoords="offset points", ha="center", fontsize=6, color=INK2)
ax.legend(fontsize=6.3, loc="upper center", bbox_to_anchor=(0.45, -0.2), ncol=1)
save(fig, "p3_futures")

# p4: the term sheet, year by year
ts = P["term_sheet"]["by_year"]
fig, ax = plt.subplots(figsize=(7.0, 2.2))
yy = [r["year"] for r in ts]
for r in ts:
    if r["spike"]:
        ax.axvspan(r["year"] - 0.5, r["year"] + 0.5, color="#fde6d8", zorder=0, lw=0)
ax.bar(yy, [-r["paid_by_trucker"] / 1000 for r in ts], color=NONE, width=0.7, label="Trucker pays (premium + fee + interest)")
ax.bar(yy, [r["received"] / 1000 for r in ts], color=FG, width=0.7, label="Kalshi pays out (card + December cash)")
ax.axhline(0, color=INK2, lw=0.8)
ax.set_ylabel("$ thousand per year")
ax.set_ylim(-4.2, 16)
ax.set_xlim(2000.4, 2026.6)
ax.legend(fontsize=7, loc="upper left", ncol=2, bbox_to_anchor=(0.0, 1.02))
ax.text(2014.5, 13.2, "shaded: spike years", ha="center", fontsize=6.5, color=INK2)
ax.grid(axis="x", visible=False)
save(fig, "p4_term")
print("figures written")
