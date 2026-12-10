"""Draw the post-hoc M4 tolerance figure from the paired block counts."""
import csv
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

thesis = Path(__file__).resolve().parents[1]
data = thesis.parent / "doc/thesis/m4_tolerance_sensitivity_20261210.tsv"
font = thesis / "fzhei.ttf"
font_manager.fontManager.addfont(str(font))
plt.rcParams.update({
    "font.family": font_manager.FontProperties(fname=font).get_name(),
    "font.size": 9, "pdf.fonttype": 42, "axes.unicode_minus": False,
})
series = [
    ("usable", "确认可用", "#26786b", ""),
    ("over_tolerance", "放行后超差", "#dc9553", "//"),
    ("unknown_truth", "放行但缺参考", "#faf7ef", "xx"),
    ("rejected", "拒绝", "#d7dbdc", ""),
]
counts = defaultdict(Counter)
with data.open(encoding="utf-8", newline="") as stream:
    for row in csv.DictReader(stream, delimiter="\t"):
        if row["arm"] == "with":
            for key, *_ in series:
                counts[int(row["tolerance_us"])][key] += int(row[key])

fig, ax = plt.subplots(figsize=(150 / 25.4, 86 / 25.4), layout="constrained")
tolerances = sorted(counts)
starts = [0] * len(tolerances)
for key, label, color, hatch in series:
    values = [counts[t][key] for t in tolerances]
    ax.barh(range(len(values)), values, left=starts, height=.70, color=color,
            edgecolor="#4a5050", linewidth=.45, hatch=hatch, label=label)
    for i, value in enumerate(values):
        if value >= 4:
            ax.text(starts[i] + value / 2, i, str(value), va="center", ha="center",
                    fontsize=8, color="white" if key == "usable" else "#181b1c",
                    bbox=dict(facecolor=color, edgecolor="none", pad=.35))
        starts[i] += value
ax.set_yticks(range(len(tolerances)), [str(t) for t in tolerances])
ax.invert_yaxis()
ax.set_xlim(0, 45)
ax.set_xticks([0, 10, 20, 30, 40, 45])
ax.set_ylabel("单侧容差（微秒）")
ax.set_xlabel("静默后首项任务数（三区组合计 45 项）")
ax.spines[["top", "right"]].set_visible(False)
ax.legend(loc="lower center", bbox_to_anchor=(.5, 1.01), ncol=4, frameon=False,
          handlelength=1.3, columnspacing=1.1, fontsize=8)
fig.savefig(thesis / "pic/m4_tolerance_sensitivity.pdf")
