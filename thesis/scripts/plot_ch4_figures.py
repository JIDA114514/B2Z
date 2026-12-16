"""Generate all five vector figures for Chapter 4 from frozen experimental datasets."""
from __future__ import annotations

import csv
import json
import math
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from thesis_plot_style import use_thesis_fonts
from matplotlib.patches import Patch
from matplotlib.lines import Line2D
import numpy as np

THESIS = Path(__file__).resolve().parents[1]
REPO = THESIS.parent
PIC = THESIS / "pic"

# Shared thesis palette (matching thesis/pic/figure_palette.tex)
INK = "#243B53"
BLE = "#2878B5"
IEEE = "#169B88"
ACCENT = "#E58B32"
ALERT = "#CC554E"
SLATE = "#485A79"
GRID = "#D6DEE7"
BLE_SOFT = "#8BB8DC"
IEEE_SOFT = "#78C9BC"
ACCENT_SOFT = "#F3BD85"
ALERT_SOFT = "#E49A95"
SLATE_SOFT = "#95A3B8"


def setup_style() -> None:
    use_thesis_fonts()
    plt.rcParams.update({
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.edgecolor": INK,
        "text.color": INK,
        "axes.labelcolor": INK,
        "xtick.color": INK,
        "ytick.color": INK,
    })


def cost_jc_sc(b: int, z: int) -> int:
    return 1648 + 8 * b + 32 * z


def cost_lc(b: int, z: int) -> int:
    if b <= 1:
        return 8 * (182 + b + 4 * z)
    f = math.ceil((26 + b) / 12)
    return 8 * (35 * f + 162 + b + 4 * z)


def plot_fig4_1_cost_steps() -> None:
    """Fig 4-1: Single-attempt waveform cost vs b and 5/6 ms discrete budget steps."""
    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(150 / 25.4, 122 / 25.4), layout="constrained"
    )

    bs = np.arange(0, 27)
    jc_vals = [cost_jc_sc(int(b), 0) for b in bs]
    lc_vals = [cost_lc(int(b), 0) for b in bs]

    ax1.plot(bs, jc_vals, color=BLE, lw=1.6, label="JC/SC ($z=0$)", zorder=3)
    ax1.step(bs, lc_vals, where="post", color=ACCENT, lw=1.6, linestyle="--",
             label="LC ($z=0$)", zorder=3)
    ax1.axvline(1.5, color=ALERT, lw=0.9, ls=":", zorder=2)
    ax1.text(2.25, 3040, "27→28 B 分片阈值", color=ALERT, va="top")

    # A, B1 and B lie on the z=0 curves. C(2,6) is shown separately.
    ax1.scatter([0, 1, 26], [1648, 1656, 1856], color=BLE, s=22, zorder=4)
    ax1.scatter([0, 1, 26], [1456, 1464, 2904], color=ACCENT, marker="s", s=22, zorder=4)
    ax1.scatter([2], [cost_jc_sc(2, 6)], color=IEEE, marker="D", s=28, zorder=5,
                label="C 点 JC/SC")
    ax1.scatter([2], [cost_lc(2, 6)], color=IEEE, marker="D", facecolors="white",
                edgecolors=IEEE, linewidths=1.2, s=28, zorder=5, label="C 点 LC")

    ax1.annotate("A（LC 1456，JC/SC 1648）", xy=(0.15, 1456), xytext=(3.0, 1100),
                 color=INK,
                 arrowprops=dict(arrowstyle="-", color=SLATE, lw=0.6))
    ax1.annotate("B (1856)", xy=(26, 1856), xytext=(19.2, 2065),
                 color=BLE,
                 arrowprops=dict(arrowstyle="-", color=BLE, lw=0.6))
    ax1.annotate("B (2904, 5片)", xy=(26, 2904), xytext=(17.5, 3020),
                 color="#A3550D",
                 arrowprops=dict(arrowstyle="-", color=ACCENT, lw=0.6))

    ax1.set_xlim(-0.9, 27.3)
    ax1.set_ylim(815, 3300)
    ax1.set_xticks([0, 2, 10, 14, 22, 26])
    ax1.set_xlabel("BLE 扩展长度/B")
    ax1.set_ylabel("单次提交波形/μs")
    ax1.set_title("(a)", loc="left")
    ax1.grid(axis="y", color=GRID, lw=0.5)
    ax1.legend(loc="lower right", ncol=2, columnspacing=.8, frameon=True, facecolor="white", edgecolor=GRID, handlelength=1.8)

    # Panel (b): Discrete attempts K under Q=5000 vs Q=6000 us
    pts = [("A\n(0,0)", 0, 0), ("B1\n(1,0)", 1, 0), ("C\n(2,6)", 2, 6), ("B\n(26,0)", 26, 0)]
    x = np.arange(len(pts))
    w = 0.19
    k_jc_5 = [5000 // cost_jc_sc(b, z) for _, b, z in pts]
    k_lc_5 = [5000 // cost_lc(b, z) for _, b, z in pts]
    k_jc_6 = [6000 // cost_jc_sc(b, z) for _, b, z in pts]
    k_lc_6 = [6000 // cost_lc(b, z) for _, b, z in pts]

    b1 = ax2.bar(x - 1.5 * w, k_jc_5, width=w, color=BLE_SOFT, edgecolor=BLE, lw=0.8, label="JC/SC (5 ms)")
    b2 = ax2.bar(x - 0.5 * w, k_lc_5, width=w, color=ACCENT_SOFT, edgecolor=ACCENT, lw=0.8, label="LC (5 ms)")
    b3 = ax2.bar(x + 0.5 * w, k_jc_6, width=w, color=BLE, edgecolor=INK, lw=0.6, label="JC/SC (6 ms)")
    b4 = ax2.bar(x + 1.5 * w, k_lc_6, width=w, color=ACCENT, edgecolor=INK, lw=0.6, hatch="///", label="LC (6 ms)")

    for bars in (b1, b2, b3, b4):
        for bar in bars:
            h = bar.get_height()
            ax2.text(bar.get_x() + bar.get_width() / 2, h + 0.08, f"{int(h)}",
                     ha="center", va="bottom")

    ax2.set_xticks(x, [p[0] for p in pts])
    ax2.set_ylim(0, 6.3)
    ax2.set_yticks([0, 1, 2, 3, 4])
    ax2.set_ylabel("预算内可容纳的尝试次数")
    ax2.set_title("(b)", loc="left")
    ax2.grid(axis="y", color=GRID, lw=0.5)
    ax2.legend(loc="upper right", ncol=2, frameon=True, facecolor="white", edgecolor=GRID, columnspacing=0.7)

    fig.savefig(PIC / "ch4_cost_steps.pdf")
    plt.close(fig)


def plot_fig4_2_p4_tradeoff() -> None:
    """Fig 4-2: 36-run P4 four-class outcomes and pooled unit waveform cost."""
    cells_path = REPO / "python/experiments/p5_freeze_20261124/p5_p4_cells.csv"
    runs_path = REPO / "python/experiments/p5_freeze_20261124/p5_p4_runs.csv"
    lcx_path = REPO / "python/experiments/itca_revision_20261201_lcx/lcx_runs.csv"

    cells = {}
    with cells_path.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            cells[(r["point"], r["strategy"], r["mode"])] = r

    runs_by_key: dict[tuple[str, str, str], list[dict]] = {}
    with runs_path.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            runs_by_key.setdefault((r["point"], r["strategy"], r["mode"]), []).append(r)

    # Order: 4 groups (A-K1, A-6ms, B-K1, B-6ms); B-6ms adds LC-X offline bar
    entries = [
        ("A", "k1", "JC"),
        ("A", "k1", "SC"),
        ("A", "k1", "LC"),
        ("A", "q6000", "JC"),
        ("A", "q6000", "SC"),
        ("A", "q6000", "LC"),
        ("B", "k1", "JC"),
        ("B", "k1", "SC"),
        ("B", "k1", "LC"),
        ("B", "q6000", "JC"),
        ("B", "q6000", "SC"),
        ("B", "q6000", "LC"),
        ("B", "q6000", "LC-X"),
    ]
    # Reserve space for the two superscript notes on the final pair of ticks.
    xs = [0.0, 0.88, 1.76,  3.0, 3.88, 4.76,  6.0, 6.88, 7.76,  9.0, 9.88, 10.76, 11.88]
    group_centers = [(xs[i] + xs[j]) / 2 for i, j in ((0, 2), (3, 5), (6, 8), (9, 12))]
    group_labels = ["A 点单次", "A 点 6 ms 预算", "B 点单次", "B 点 6 ms 预算"]
    dividers = [(xs[i - 1] + xs[i]) / 2 for i in (3, 6, 9)]

    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(150 / 25.4, 146 / 25.4),
        height_ratios=[1.15, 1.0], layout="constrained"
    )

    ax2.set_ylim(1300, 72000)
    bw = 0.66
    # LC-X reuses the same three archived LC runs. No additional RF trials.
    with lcx_path.open(encoding="utf-8", newline="") as f:
        replay = sorted((r for r in csv.DictReader(f) if r["point"] == "B"
                         and r["strategy"] == "q6000" and r["mode"] == "LC"),
                        key=lambda r: int(r["block"]))
    assert [int(r["block"]) for r in replay] == [1, 2, 3]
    assert all(int(r["tasks_planned"]) == 100 for r in replay)
    lcx_quad = np.sum([list(map(int, r["lcx_quadrants"].split("/"))) for r in replay], axis=0)
    lcx_blocks_pct = [int(r["lcx_joint_tasks"]) for r in replay]
    lcx_unit_pooled = sum(int(r["submitted_waveform_us"]) for r in replay) / sum(lcx_blocks_pct)
    lcx_unit_blocks = [float(r["lcx_unit_cost_us"]) for r in replay]

    for x, (pt, st, md) in zip(xs, entries):
        if md == "LC-X":
            both, bo, zo, nei = [v / 3.0 for v in lcx_quad]
            blk_pcts = lcx_blocks_pct
            pooled_u = lcx_unit_pooled
            blk_us = lcx_unit_blocks
            is_offline = True
        else:
            c = cells[(pt, st, md)]
            both = int(c["sum_both"]) / 3.0
            bo = int(c["sum_ble_only"]) / 3.0
            zo = int(c["sum_zigbee_only"]) / 3.0
            nei = int(c["sum_neither"]) / 3.0
            blk_pcts = [int(c["b1_plan"]), int(c["b2_plan"]), int(c["b3_plan"])]
            pooled_u = float(c["pooled_unit_cost_us"])
            # Preserve the slot for a block with zero successes.
            by_block = {int(r["block"]): r["unit_cost_us"] for r in runs_by_key[(pt, st, md)]}
            blk_us = [float(by_block[i]) if by_block[i] not in ("", "N/A", "None") else None
                      for i in (1, 2, 3)]
            is_offline = False

        hatch = "///" if is_offline else None
        stack_width = 0.81
        ax1.bar(x, both, width=stack_width, color=IEEE, edgecolor=INK, lw=0.5, hatch=hatch)
        ax1.bar(x, bo, bottom=both, width=stack_width, color=BLE_SOFT, edgecolor=INK, lw=0.4, hatch="..")
        ax1.bar(x, zo, bottom=both + bo, width=stack_width, color=ACCENT_SOFT, edgecolor=INK, lw=0.4)
        ax1.bar(x, nei, bottom=both + bo + zo, width=stack_width, color=ALERT_SOFT, edgecolor=INK, lw=0.4, hatch="--")

        # Block scatter dots for joint decode %
        offsets = [-0.14, 0.0, 0.14]
        ax1.scatter([x + o for o in offsets], blk_pcts, color=INK, facecolor="white",
                    edgecolors=INK, s=15, lw=0.9, zorder=5, clip_on=False)
        # Prefer the segment centre, shifting only to clear individual block markers.
        label_y = both / 2
        if min(abs(label_y - v) for v in blk_pcts) < 8:
            bounds = [0, *sorted(v for v in blk_pcts if 0 < v < both), both]
            lo, hi = max(zip(bounds, bounds[1:]), key=lambda pair: pair[1] - pair[0])
            label_y = (lo + hi) / 2
        ax1.text(x, label_y, f"{both:.1f}", ha="center", va="center",
                 color="white", zorder=4)

        # Panel (b) unit cost bars (log scale)
        bar_color = BLE if md == "JC" else (IEEE if md == "SC" else (ACCENT_SOFT if is_offline else ACCENT))
        ax2.bar(x, pooled_u, width=bw, color=bar_color, edgecolor=INK, lw=0.5, hatch=hatch)
        vis_blk = []
        for o, u in zip(offsets, blk_us):
            # Undefined and off-scale costs are keyed to the caption in panel (b).
            if u is None or u > ax2.get_ylim()[1]:
                continue
            vis_blk.append(u)
            ax2.scatter(x + o, u, facecolor="white", edgecolors=INK, s=14, lw=0.85, zorder=5)
        # Place numeric label cleanly above bar & nearby dots (avoiding outlier dots far above)
        near_dots = [u for u in vis_blk if u < pooled_u * 1.45]
        anchor_y = max([pooled_u] + near_dots)
        lbl = f"{pooled_u:,.0f}".replace(",", " ")
        # Leave the high right-hand LC block marker clear of the vertical label.
        label_x = x - 0.20 if (pt, st, md) == ("B", "q6000", "LC") else x
        ax2.annotate(lbl, (label_x, anchor_y), xytext=(0, 6), textcoords="offset points",
                     ha="center", va="bottom", color=INK, rotation=90)

    for d in dividers:
        ax1.axvline(d, color=SLATE_SOFT, lw=0.8, ls="--")
        ax2.axvline(d, color=SLATE_SOFT, lw=0.8, ls="--")

    for gc, gl in zip(group_centers, group_labels):
        ax1.text(gc, 106.5, gl, ha="center", va="bottom", color=INK)

    ax1.set_ylim(0, 118)
    ax1.set_yticks([0, 25, 50, 75, 100])
    ax1.set_ylabel("计划任务占比/%")
    ax1.set_title("(a)", loc="left")
    ax1.grid(False)

    handles1 = [
        Patch(facecolor=IEEE, edgecolor=INK, lw=0.5, label="双侧成功"),
        Patch(facecolor=BLE_SOFT, edgecolor=INK, lw=0.5, hatch="..", label="仅 BLE 成功"),
        Patch(facecolor=ACCENT_SOFT, edgecolor=INK, lw=0.5, label="仅 IEEE 成功"),
        Patch(facecolor=ALERT_SOFT, edgecolor=INK, lw=0.5, hatch="--", label="双侧失败"),
        Line2D([0], [0], marker="o", color="none", markerfacecolor="white",
               markeredgecolor=INK, markersize=4.5, label="单区组值"),
        Patch(facecolor="white", edgecolor=INK, lw=0.5, hatch="///", label="离线 LC-X"),
    ]
    ax1.legend(handles=handles1, loc="upper center", bbox_to_anchor=(0.5, 1.31),
               ncol=3, frameon=False, handlelength=1.4, columnspacing=0.8, handletextpad=0.4)

    ax2.set_yscale("log")
    ax2.set_yticks([2000, 5000, 10000, 20000, 40000])
    ax2.set_yticklabels(["2 000", "5 000", "10 000", "20 000", "40 000"])
    ax2.set_ylabel("单位成功成本/(μs/任务)", labelpad=7)
    ax2.set_xlabel("封装模式", labelpad=4)
    ax2.set_title("(b)", loc="left")
    ax2.grid(False)
    # Keep x positions identical but mark exceptional costs only on the lower axis.
    labels = [entry[2] for entry in entries]
    cost_labels = labels.copy()
    cost_labels[-2:] = [r"LC$^{\dagger}$", r"LC-X$^{\ddagger}$"]
    for axis, ticks in ((ax1, labels), (ax2, cost_labels)):
        axis.set_xticks(xs, ticks)
        axis.set_xlim(-0.65, 12.62)
        # Align LC and LC-X with plain ticks even when MathText adds a superscript.
        axis.tick_params(axis="x", pad=13)
        plt.setp(axis.get_xticklabels(), va="baseline")

    # Keep all three online schemes visible in the two A-point rankings.
    for center, strategy in zip(group_centers[:2], ("k1", "q6000")):
        order = sorted(("JC", "SC", "LC"),
                       key=lambda mode: float(cells[("A", strategy, mode)]["pooled_unit_cost_us"]))
        ax2.text(center, 33000, " < ".join(order), ha="center", va="center",
                 color=INK)

    fig.savefig(PIC / "ch4_p4_tradeoff.pdf")
    plt.close(fig)


def plot_fig4_3_ch3_diag() -> None:
    """Fig 4-3: 9-run 2410 MHz diagnostic five-mode decomposition (Point B, 6 ms)."""
    summary_path = REPO / "python/experiments/itca_revision_20261201_ch3_diag/ch3_diag_summary.json"
    with summary_path.open(encoding="utf-8") as f:
        s = json.load(f)

    modes_order = ["LC", "LC-X", "LC_CH3", "LC_CH3-X", "JC"]
    labels = ["LC\n2480 MHz", "LC-X\n2480 MHz", "LC$_{\\mathrm{ch3}}$\n2410 MHz",
              "LC$_{\\mathrm{ch3}}$-X\n2410 MHz", "JC\n2410 MHz"]
    colors = [ACCENT, ACCENT_SOFT, SLATE, SLATE_SOFT, BLE]
    hatches = [None, "///", None, "///", None]

    # Single-block unit costs per mode
    # For JC: submitted per run = 556,800; for LC/LC_CH3: submitted per run = 580,800
    blk_rates = [s["modes"][m]["blocks"] for m in modes_order]
    pooled_rates = [s["modes"][m]["mean_pct"] for m in modes_order]
    pooled_costs = [s["modes"][m]["unit_cost_us"] for m in modes_order]
    blk_costs = []
    for m in modes_order:
        sub = 556800.0 if m == "JC" else 580800.0
        blk_costs.append([sub / b for b in s["modes"][m]["blocks"]])

    first_map = {"LC": 59 / 3.0, "LC_CH3": 164 / 3.0, "JC": 239 / 3.0}

    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(150 / 25.4, 148 / 25.4), layout="constrained"
    )
    x = np.arange(len(modes_order))
    bw = 0.56

    for i, (m, col, h) in enumerate(zip(modes_order, colors, hatches)):
        ax1.bar(x[i], pooled_rates[i], width=bw, color=col, edgecolor=INK, lw=0.6, hatch=h)
        ax1.scatter([x[i] - 0.12, x[i], x[i] + 0.12], blk_rates[i],
                    color=INK, facecolor="white", edgecolors=INK, s=16, lw=0.9, zorder=5)
        ax1.text(x[i], max(pooled_rates[i], max(blk_rates[i])) + 2.8,
                 f"{pooled_rates[i]:.1f}%", ha="center", va="bottom")
        if m in first_map:
            ax1.scatter([x[i]], [first_map[m]], marker="D", color=ALERT, s=26, zorder=6)

        ax2.bar(x[i], pooled_costs[i], width=bw, color=col, edgecolor=INK, lw=0.6, hatch=h)
        ax2.scatter([x[i] - 0.12, x[i], x[i] + 0.12], blk_costs[i],
                    color=INK, facecolor="white", edgecolors=INK, s=16, lw=0.9, zorder=5)
        # Place cost label cleanly above near dots (for LC, sit clearly between 18.0k bar and 22.3k dot)
        if i == 0:
            cost_y = pooled_costs[i] + 700
        else:
            cost_y = max(pooled_costs[i], max(blk_costs[i])) + 900
        ax2.text(x[i], cost_y, f"{pooled_costs[i]:,.0f}".replace(",", " "),
                 ha="center", va="bottom")

    # Mechanism step brackets on panel (a) — explicit start/end endpoints, clear of legend
    # Bracket 1: LC (x=0) -> LC_ch3 (x=2), +46.3 百分点（换频配置）
    ax1.plot([0.0, 0.0, 2.0], [69.0, 114.5, 114.5], color=SLATE, lw=0.9)
    ax1.annotate("", xy=(2.0, 105.5), xytext=(2.0, 115.0),
                 arrowprops=dict(arrowstyle="-|>,head_width=0.18,head_length=0.28",
                                 color=SLATE, lw=0.9))
    ax1.text(1.0, 116.5, "+46.3 百分点（换频配置）", color=SLATE,
             ha="center", va="bottom")

    # Bracket 2: LC_ch3-X (x=3) -> JC (x=4), +7.0 百分点
    ax1.plot([3.0, 3.0, 4.0], [111.5, 124.5, 124.5], color=BLE, lw=0.9)
    ax1.annotate("", xy=(4.0, 114.5), xytext=(4.0, 125.0),
                 arrowprops=dict(arrowstyle="-|>,head_width=0.18,head_length=0.28",
                                 color=BLE, lw=0.9))
    ax1.text(3.5, 126.5, "+7.0 百分点", color=BLE,
             ha="center", va="bottom")

    ax1.set_xticks(x, labels)
    ax1.set_ylim(0, 154)
    ax1.set_yticks([0, 20, 40, 60, 80, 100])
    ax1.set_ylabel("联合解析率/%")
    ax1.set_title("(a)", loc="left")
    ax1.grid(axis="y", color=GRID, lw=0.5)
    h1 = [
        Line2D([0], [0], marker="o", color="none", markerfacecolor="white",
               markeredgecolor=INK, markersize=4.5, label="单区组值"),
        Line2D([0], [0], marker="D", color="none", markerfacecolor=ALERT,
               markeredgecolor=ALERT, markersize=4.5, label="首次尝试均值"),
    ]
    ax1.legend(handles=h1, loc="upper left", bbox_to_anchor=(0, 1.04), ncol=2, frameon=True, facecolor="white",
               edgecolor=GRID, columnspacing=0.8, handletextpad=0.3)

    ax2.set_xticks(x, labels)
    ax2.set_ylim(0, 32500)
    ax2.set_yticks([0, 5000, 10000, 15000, 20000, 25000, 30000])
    ax2.set_yticklabels(["0", "5 000", "10 000", "15 000", "20 000", "25 000", "30 000"])
    ax2.set_ylabel("单位成功成本/(μs/任务)")
    ax2.set_title("(b)", loc="left")
    ax2.grid(axis="y", color=GRID, lw=0.5)

    fig.savefig(PIC / "ch4_ch3_diag.pdf")
    plt.close(fig)


def plot_fig4_4_jc_sc_gap() -> None:
    """Fig 4-4: M1 L1 same-carrier JC-A vs SC-A cross-protocol start-gap dispersion."""
    rows_path = REPO / "python/experiments/phase4_m1_20261207/l1_score/rows.csv"
    jc_runs = {1: "3004", 2: "3008", 3: "3012"}
    sc_runs = {1: "3018", 2: "3019", 3: "3020"}
    res_by_run: dict[str, list[float]] = {r: [] for r in list(jc_runs.values()) + list(sc_runs.values())}
    with rows_path.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["run_id"] in res_by_run and r["residual_us"] not in ("", "None", "null"):
                res_by_run[r["run_id"]].append(float(r["residual_us"]))

    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(150 / 25.4, 87 / 25.4),
        gridspec_kw={"width_ratios": [1.0, 1.05]}, layout="constrained"
    )

    rng = np.random.default_rng(42)
    for blk in (1, 2, 3):
        sc_vals = np.array(res_by_run[sc_runs[blk]])
        jc_vals = np.array(res_by_run[jc_runs[blk]])

        # Panel (a): Full-scale residual comparison (SC vs JC)
        jx_sc = blk - 0.16 + rng.uniform(-0.07, 0.07, size=len(sc_vals))
        jx_jc = blk + 0.16 + rng.uniform(-0.04, 0.04, size=len(jc_vals))
        ax1.scatter(jx_sc, sc_vals, marker="^", color=ACCENT, alpha=0.65, s=12, edgecolors="none",
                    label="SC-A" if blk == 1 else None)
        ax1.hlines(np.mean(sc_vals), blk - 0.28, blk - 0.04, color="#8C4308", lw=1.6, zorder=4)
        ax1.scatter(jx_jc, jc_vals, color=BLE, alpha=0.85, s=12, edgecolors="none",
                    label="JC-A" if blk == 1 else None)
        ax1.text(blk, np.max(sc_vals) + 45, f"SD\n{np.std(sc_vals, ddof=1):.1f}",
                 ha="center", va="bottom", color="#8C4308")

        # Panel (b): Zoomed-in JC-A sub-microsecond residuals
        jx_zoom = blk + rng.uniform(-0.14, 0.14, size=len(jc_vals))
        ax2.scatter(jx_zoom, jc_vals, color=BLE, alpha=0.72, s=16, edgecolors="white", lw=0.35, zorder=3)
        mu = float(np.mean(jc_vals))
        sd = float(np.std(jc_vals, ddof=1))
        ax2.hlines(mu, blk - 0.24, blk + 0.24, color=INK, lw=1.6, zorder=4)
        ax2.text(blk, 0.64, f"SD\n{sd:.3f}", ha="center", va="bottom",
                 color=INK)

    ax1.axhline(0, color=SLATE, lw=0.8, ls="--")
    ax1.set_xticks([1, 2, 3], ["区组 1", "区组 2", "区组 3"])
    ax1.set_xlim(0.45, 3.55)
    ax1.set_ylim(-230, 1370)
    ax1.set_yticks([-200, 0, 200, 400, 600, 800, 1000])
    ax1.set_ylabel("起点间距残差/μs")
    ax1.set_title("(a)", loc="left")
    ax1.grid(axis="y", color=GRID, lw=0.5)
    ax1.legend(loc="upper center", ncol=2, columnspacing=.6, handlelength=1, frameon=True, facecolor="white", edgecolor=GRID)

    ax2.axhline(0, color=SLATE, lw=0.8, ls="--")
    for q in (-0.25, 0.25, 0.50):
        ax2.axhline(q, color=GRID, lw=0.6, ls=":")
    ax2.axhspan(-0.25, 0.25, color=IEEE, alpha=0.09, lw=0)
    ax2.text(3.48, -0.24, "±0.25 μs（1 采样点）", ha="right", va="bottom", color="#116752")
    ax2.set_xticks([1, 2, 3], ["区组 1\n(n=38)", "区组 2\n(n=36)", "区组 3\n(n=37)"])
    ax2.set_xlim(0.45, 3.55)
    ax2.set_ylim(-0.30, 0.90)
    ax2.set_ylabel("JC-A 起点间距残差/μs")
    ax2.set_title("(b)", loc="left")

    fig.savefig(PIC / "ch4_jc_sc_gap.pdf")
    plt.close(fig)


def plot_fig4_5_m2_throughput() -> None:
    """Fig 4-5: M2 single-side access cost, confirmed throughput, and per-slot time breakdown."""
    # Exact verified values from phase4_m2_hi_sir_20261208/m2_hi_sir_final_report.md & runs.csv
    labels = ["独立发送", "单侧承载", "双侧共包", "单侧承载", "双侧共包"]
    short_labels = ["独立发送"] + [
        f"{mode}（{offset} ms）" for offset in (30, 300) for mode in labels[1:3]
    ]
    bar_colors = [IEEE, BLE_SOFT, BLE, SLATE_SOFT, SLATE]

    # Budget schematic: typical stages and the latest observed DMA finish.
    # The residual includes scheduling variation, with LO recovery in the tail.
    root = REPO / "python/experiments/phase4_m2_hi_sir_20261208"
    groups = [(3156, 3163, 3169), (3159, 3162, 3170), (3160, 3161, 3167),
              (3157, 3165, 3166), (3158, 3164, 3168)]
    timings = [[json.loads((root / f"run_{n}/run_result.json").read_text(
        encoding="utf-8"))["board_timing"] for n in group] for group in groups]
    gen_ms = np.array([np.median([r["gen_stage_us"]["median"] for r in group])
                       for group in timings]) / 1000
    aux_ms = np.array([np.median([r["auxptr_dma_delta_us"]["median"] for r in group])
                       if i else 0 for i, group in enumerate(timings)]) / 1000
    slot_end_max_ms = np.array([max(r["slot_finish_offset_us"]["max"] for r in group)
                                for group in timings]) / 1000
    period_ms = np.array([50.0, 95.0, 105.0, 370.0, 375.0])
    remaining_ms = slot_end_max_ms - gen_ms - aux_ms
    tail_ms = period_ms - slot_end_max_ms

    # All 300 tasks per confirmed point decoded successfully on the IEEE side.
    rates = 1000 / period_ms
    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(150 / 25.4, 151 / 25.4), layout="constrained"
    )

    x = np.array([0, 1.16, 2.16, 3.32, 4.32])
    ax1.bar(x, rates, width=0.66, color=bar_colors, edgecolor=INK, lw=0.6)
    ax1.text(x[0], rates[0] + 0.45, f"{rates[0]:.2f}\n基线", ha="center",
             va="bottom", color=INK)
    ax1.text(0.98, 0.96, "括号内为相对独立发送的吞吐率变化",
             transform=ax1.transAxes, ha="right", va="top", color=SLATE)
    for i, r in enumerate(rates[1:], start=1):
        ax1.text(x[i], r + 0.45, f"{r:.2f}\n({r / rates[0] - 1:.1%})",
                 ha="center", va="bottom", color=INK)

    for i in (1, 3):
        y_top = rates[i] + 7.7
        ax1.plot([x[i], x[i], x[i+1], x[i+1]],
                 [y_top - 0.6, y_top, y_top, y_top - 0.6], color=SLATE, lw=0.8)
        ax1.text(x[i] + 0.5, y_top + 0.4, f"吞吐率下降 {1 - rates[i+1]/rates[i]:.1%}",
                 color=INK, ha="center", va="bottom")
    ax1.set_xticks(x, labels)
    ax1.set_xlim(-0.55, 4.87)
    for start, end, group in [(0, 0, "BlueBee"), (1, 2, "主次偏移 30 ms"),
                              (3, 4, "主次偏移 300 ms")]:
        trans = ax1.get_xaxis_transform()
        ax1.plot([x[start]-0.47, x[end]+0.47], [-0.15]*2, transform=trans,
                 clip_on=False, lw=0.7, color=SLATE)
        ax1.text((x[start]+x[end])/2, -0.175, group, transform=trans,
                 va="top", ha="center", color=INK)
    ax1.set_ylim(0, 25.5)
    ax1.set_ylabel("有效吞吐率/(条/s)")
    ax1.set_title("(a)", loc="left")
    ax1.grid(axis="y", color=GRID, lw=0.5)

    # Panel (b): Horizontal stacked slot-time breakdown (strictly non-overlapping)
    y = np.arange(len(short_labels))[::-1]
    bh = 0.56
    ax2.barh(y, gen_ms, height=bh, color=BLE, edgecolor=INK, lw=0.5, label="基带生成")
    ax2.barh(y, aux_ms, left=gen_ms, height=bh, color=ACCENT_SOFT, edgecolor=INK, lw=0.5, label="主次信道发送间隔")
    ax2.barh(y, remaining_ms, left=gen_ms + aux_ms, height=bh, color=ALERT, edgecolor=INK, lw=0.4, label="其他开销与波动")
    ax2.barh(y, tail_ms, left=slot_end_max_ms, height=bh,
             color=IEEE_SOFT, edgecolor=INK, lw=0.5, label="DMA 完成后最小余量")

    for yi, p in zip(y, period_ms):
        ax2.text(p + 5, yi, f"{int(p)} ms", va="center", ha="left")

    ax2.set_yticks(y, short_labels)
    ax2.set_xlim(0, 450)
    ax2.set_xlabel("时隙内时间/ms")
    ax2.set_title("(b)", loc="left")
    ax2.grid(axis="x", color=GRID, lw=0.5)
    ax2.legend(loc="upper right", frameon=True, facecolor="white", edgecolor=GRID, handlelength=1.2, labelspacing=0.25)

    fig.savefig(PIC / "ch4_m2_throughput.pdf")
    plt.close(fig)


def main() -> None:
    setup_style()
    plot_fig4_1_cost_steps()
    plot_fig4_2_p4_tradeoff()
    plot_fig4_3_ch3_diag()
    plot_fig4_4_jc_sc_gap()
    plot_fig4_5_m2_throughput()
    print("Generated all 5 Chapter 4 PDF figures in", PIC)


if __name__ == "__main__":
    main()
