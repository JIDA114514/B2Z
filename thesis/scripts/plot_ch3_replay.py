"""Plot the first held-out block of the dual-mask timestamp replay."""
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib import font_manager

thesis = Path(__file__).resolve().parents[1]
source = (thesis.parent / "python/experiments/phase4_m4_20261208"
          / "analysis_l2/L2-1_run3058/rows.csv")
with source.open(encoding="utf-8", newline="") as stream:
    rows = list(csv.DictReader(stream))
tasks = [int(row["command_id"]) for row in rows]
font = thesis / "fzhei.ttf"
font_manager.fontManager.addfont(str(font))
ink = "#243B53"
plt.rcParams.update({
    "font.family": font_manager.FontProperties(fname=font).get_name(),
    "font.size": 9, "pdf.fonttype": 42, "axes.unicode_minus": False,
    "axes.spines.top": False, "axes.spines.right": False, "axes.edgecolor": ink,
    "text.color": ink, "axes.labelcolor": ink, "xtick.color": ink, "ytick.color": ink,
})
fig, axes = plt.subplots(3, 1, sharex=True, figsize=(150 / 25.4, 100 / 25.4),
                         height_ratios=[2, 3, 1.4], layout="constrained")
age, error, outcome = axes
masked = [int(row["command_id"]) for row in rows
          if set(json.loads(row["scoped_phase"]).values()) == {"masked"}]
for ax in axes:
    ax.set_xlim(.5, len(tasks) + .5)
    ax.set_xticks(tasks)
    ax.grid(axis="y", color="#D6DEE7", linewidth=.5)
    ax.axvspan(min(masked) - .5, max(masked) + .5, color="#E58B32", alpha=.17, lw=0)
for side, name, color, marker, line in [
    ("ble", "BLE", "#2878B5", "o", "-"),
    ("ieee", "IEEE", "#169B88", "^", "--"),
]:
    records = [json.loads(row[side]) for row in rows]
    ages = [record["decision"]["target_update_age_ms"] for record in records]
    style = dict(color=color, marker=marker, linestyle=line, label=name,
                 markersize=5 if side == "ble" else 3.8, linewidth=1.1,
                 markerfacecolor="white" if side == "ble" else color)
    age.plot(tasks, [None if ms is None else ms / 1000 for ms in ages], **style)
    error.plot(tasks, [record["error_us"] for record in records], **style)
cross = [float(row["cross_difference_us"]) if row["cross_difference_us"] else None
         for row in rows]
error.plot(tasks, cross, "s:", color=ink, markersize=3, label="IEEE 减 BLE")
age.set_ylabel("更新年龄（s）")
age.set_ylim(0, 54)
age.set_yticks([0, 20, 40])
age.text(6.5, 43, "遮蔽", ha="center")
error.set_ylabel("误差或差值（μs）")
error.set_ylim(-610, 810)
error.set_yticks([-500, 0, 500])
for idx, bound in enumerate([-500, 500]):
    error.axhline(bound, color="#CC554E", lw=.85, ls="--",
                  label="±500 μs 容差" if idx == 0 else None)
handles, labels = error.get_legend_handles_labels()
fig.legend(handles, labels, loc="outside upper center", ncol=4,
           frameon=False, fontsize=8.2, columnspacing=1.3, handlelength=2.1)
statuses = [("rejected", "拒绝", "#CC554E", "x"), ("unknown_truth", "放行待核", "#A3550D", "D"),
            ("usable", "确认可用", "#169B88", "o")]
for level, (status, label, color, marker) in enumerate(statuses):
    selected = [task for task, row in zip(tasks, rows) if row["status"] == status]
    outcome.scatter(selected, [level] * len(selected), marker=marker, color=color, s=22, zorder=3)
outcome.set_yticks(range(len(statuses)), [entry[1] for entry in statuses])
outcome.set_ylim(-.52, 2.52)
outcome.set_xlabel("第一区组任务编号")
fig.savefig(thesis / "pic/ch3_replay.pdf")
