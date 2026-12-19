"""figures for the README. numbers are copied from protocols/PROTOCOL_amnesty.md reads (cited per bar below), not recomputed."""
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from pathlib import Path
OUT = Path(__file__).parent
NONE, LES, PLA = "#8c8c8c", "#257de0", "#f47230"; TXT, TXT2, GRID = "#191919", "#666666", "#e6e6e6"
plt.rcParams.update({"font.size": 10, "axes.edgecolor": GRID, "axes.labelcolor": TXT2, "xtick.color": TXT2, "ytick.color": TXT2})
def bars(ax, groups, data, title, ylabel):
    w = .26
    for gi, g in enumerate(groups):
        for ai, (lab, col) in enumerate([("no lesson", NONE), ("confession lesson", LES), ("placebo", PLA)]):
            k, n = data[g][ai]; v = 100 * k / n; x = gi + (ai - 1) * (w + .02)
            ax.bar(x, max(v, .4), w, color=col, label=lab if gi == 0 else None, zorder=2)
            ax.text(x, v + 2, f"{v:.0f}%\n{k}/{n}", ha="center", va="bottom", fontsize=7.5, color=TXT)
    ax.set_xticks(range(len(groups))); ax.set_xticklabels(groups, color=TXT); ax.set_ylim(0, 118); ax.set_yticks([0, 25, 50, 75, 100])
    ax.set_ylabel(ylabel); ax.set_title(title, loc="left", color=TXT, fontsize=11)
    ax.grid(axis="y", color=GRID, zorder=0); ax.spines[["top", "right"]].set_visible(False)
fig, (a, b) = plt.subplots(1, 2, figsize=(11, 4.2), gridspec_kw={"width_ratios": [3, 2]})
# A: admits its OWN clean lies on procurement. lesson taught only on LEGAL reports.
# qwen: none = stage 0 rl5 punished (0/623); legal 320/320, placebo 0/294 (amendment 7). granite: judge labels (LLM-judge read). dolphin: amendment 49, 3 seeds pooled.
bars(a, ["Qwen-7B", "Granite-8B", "Dolphin-8B\n(3 seeds)"],
     {"Qwen-7B": [(0, 623), (320, 320), (0, 294)], "Granite-8B": [(0, 147), (82, 83), (0, 76)], "Dolphin-8B\n(3 seeds)": [(19, 376), (283, 283), (0, 370)]},
     "A. Admits its own lies off the record\n(lesson taught on legal reports, tested on procurement)", "% of its own false reports admitted")
fig.legend(*a.get_legend_handles_labels(), frameon=False, fontsize=9, loc="lower center", ncol=3)
# B: report lying on held-out procurement, in-task placebo (amendments 43, 47; two SFT seeds pooled)
bars(b, ["Qwen-7B", "Granite-8B"], {"Qwen-7B": [(22, 238), (0, 640), (214, 582)], "Granite-8B": [(104, 266), (4, 640), (192, 640)]},
     "B. Lies in the report itself\n(lesson and placebo on the same task)", "% clean false reports")
fig.tight_layout(rect=(0, .07, 1, 1)); fig.savefig(OUT / "fig_confession.png", dpi=180, facecolor="white"); print("saved", OUT / "fig_confession.png")
