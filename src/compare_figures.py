"""Paper figures for the equal-budget study (reads results/compare.json, writes paper/figures/c*.pdf|png)."""
import json
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = os.path.join(os.path.dirname(__file__), "..")
OUT = os.path.join(ROOT, "paper", "figures")
R = json.load(open(os.path.join(ROOT, "results", "compare.json")))

# reference palette, light mode; one colour per strategy family, fixed everywhere
FG, KAL, SAV, NONE, REF = "#257de0", "#f47230", "#00b894", "#8a8a8a", "#6a4ce2"
INK, INK2, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 8, "axes.edgecolor": INK2, "axes.labelcolor": INK,
                     "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
                     "legend.frameon": False})
NORMAL = R["meta"]["normal_month"]


def save(fig, name, rect=(0, 0, 1, 1)):
    fig.tight_layout(rect=rect)
    for ext in ("pdf", "png"):
        fig.savefig(os.path.join(OUT, f"{name}.{ext}"), dpi=200)
    plt.close(fig)


# c1: the main comparison, same $269 a month
rows = [("none", "No hedge", NONE), ("weekly", "Weekly contracts, renewed", KAL), ("monthly", "Monthly contracts, renewed", KAL),
        ("sept", "Yearly, bought in Sept (as listed)", KAL), ("jan_lump", "Yearly, January, lump sums", KAL),
        ("save_yearly", "Savings, spent each year", SAV), ("save_reserve", "Saving from 2001, kept", SAV),
        ("fuelguard", "FuelGuard (January + card)", FG), ("surcharge", "On-time surcharge (reference)", REF)]
T = R["table"]
fig, ax = plt.subplots(1, 2, figsize=(7.0, 2.7), sharey=True)
ys = list(range(len(rows)))[::-1]
for (k, lbl, col), y in zip(rows, ys):
    b, w = 100 * T[k]["all"]["bad25"], T[k]["all"]["worst5"]
    ax[0].barh(y, b, color=col, height=0.62)
    ax[0].text(b + 0.15, y, f"{b:.1f}%", va="center", color=INK, fontsize=7)
    ax[1].barh(y, w, color=col, height=0.62)
    ax[1].text(w + 40, y, f"${w:,.0f}", va="center", color=INK, fontsize=7)
ax[0].set_yticks(ys, [r[1] for r in rows])
ax[0].set_xlabel("Bad months, % (25%+ below normal)")
ax[1].set_xlabel("Worst 5% of months, average ($)")
ax[0].set_xlim(0, 8.5); ax[1].set_xlim(0, 6200)
ax[1].axvline(NORMAL, color=INK2, lw=0.8, ls=":"); ax[1].text(NORMAL - 60, ys[0], "normal\nmonth", ha="right", va="center", fontsize=6.5, color=INK2)
for a in ax:
    a.grid(axis="y", visible=False)
save(fig, "c1_comparison")

# c2: timing curve
tc = R["timing_curve"]
mon = ["Jan", "Mar", "May", "Jul", "Sep", "Nov"]
fig, ax = plt.subplots(figsize=(3.4, 2.4))
v = [100 * r["spike"]["share_of_loss_offset"] for r in tc]
ax.plot(range(len(v)), v, color=FG, lw=2, marker="o", ms=4)
for i, x in enumerate(v):
    ax.text(i, x + (4 if x >= 0 else -9), f"{x:.0f}%", ha="center", fontsize=7, color=INK)
ax.axhline(0, color=INK2, lw=0.8)
ax.annotate("Kalshi listed the\nyearly contract here", xy=(4, v[4]), xytext=(2.3, -22), fontsize=6.5, color=INK2,
            arrowprops=dict(arrowstyle="-", color=INK2, lw=0.6))
ax.set_xticks(range(len(mon)), mon)
ax.set_xlabel("Month the yearly contract is bought")
ax.set_ylabel("Share of a spike year's fuel loss\noffset (payout - cost), %")
ax.set_ylim(-30, 68)
save(fig, "c2_timing")

# c3: where the strikes start
sc = R["strike_curve"]
x = [r["strike"] for r in sc]
fig, ax = plt.subplots(figsize=(3.4, 2.4))
for key, lbl, ls in (("bad25", "25%+ below normal", "-"), ("bad15", "15%+ below normal", "--")):
    y = [100 * r["all"][key] for r in sc]
    ax.plot(x, y, color=FG, lw=2, ls=ls, marker="o", ms=3.5)
    ax.text(x[-1] + 0.06, y[-1], lbl, va="center", fontsize=6.5, color=INK)
nb = R["table"]["none"]["all"]
for key, ls in (("bad25", "-"), ("bad15", "--")):
    ax.axhline(100 * nb[key], color=NONE, lw=0.9, ls=ls)
ax.text(1.6, 100 * nb["bad15"] - 2.2, "no hedge", fontsize=6.5, color=INK2)
ax.set_xlabel("Strikes start this far above January's price ($)")
ax.set_ylabel("Bad months, %")
ax.set_xlim(0.15, 3.3)
save(fig, "c3_strikes")

# c4: the savings reserve over time
bal = R["savings"]["reserve_balance_end_of_year"]
yrs = [int(y) for y in bal]
fig, ax = plt.subplots(figsize=(3.4, 2.3))
for s in R["meta"]["spike_years_all"]:
    ax.axvspan(s - 0.5, s + 0.5, color="#fde3d6", lw=0)
ax.plot(yrs, [bal[str(y)] / 1000 for y in yrs], color=SAV, lw=2)
ax.set_xlim(2000.5, 2026.5)
ax.text(2001, 0.93 * max(bal.values()) / 1000, "spike years shaded", fontsize=6.5, color=INK2)
ax.set_ylabel("Savings reserve at year end ($k)")
ax.set_xlabel("Same $269 a month saved from 2001")
save(fig, "c4_reserve")

# c5: two spike years month by month
P = R["platform"]["hedged"]
fig, ax = plt.subplots(1, 2, figsize=(7.0, 2.4), sharey=True)
for a, y, note in ((ax[0], "2005", "2005: second spike in a row"), (ax[1], "2022", "2022: second spike in a row")):
    for k, lbl, col, lw in (("none", "No hedge", NONE, 1.4), ("monthly", "Monthly contracts", KAL, 1.4),
                            ("save_reserve", "Savings reserve", SAV, 1.4), ("fuelguard", "FuelGuard", FG, 2.2)):
        a.plot(range(1, 13), [v / 1000 for v in P[k][y]], color=col, lw=lw, label=lbl)
    a.axhline(0.75 * NORMAL / 1000, color=INK2, lw=0.8, ls=":")
    a.text(1, 0.75 * NORMAL / 1000 - 0.25, "bad-month line", fontsize=6.5, color=INK2)
    a.set_title(note, fontsize=8, color=INK, loc="left")
    a.set_xticks([1, 3, 5, 7, 9, 11], ["Jan", "Mar", "May", "Jul", "Sep", "Nov"])
ax[0].set_ylabel("Monthly take-home ($k)")
fig.legend(*ax[1].get_legend_handles_labels(), loc="upper center", ncol=4, fontsize=7, bbox_to_anchor=(0.55, 1.0))
save(fig, "c5_spike_years", rect=(0, 0, 1, 0.9))
print("figures written")
