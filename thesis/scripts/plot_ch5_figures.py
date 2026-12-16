"""Generate UESTC 10.5 pt vector figures for Chapter 5 from frozen M4 and L2 datasets."""
from __future__ import annotations

import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
import numpy as np

from thesis_plot_style import use_thesis_fonts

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
REJECT_FILL = "#E6ECF2"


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


def plot_fig5_2_m4_beacon() -> None:
    """Fig 5-2: (a) Pilot & held-out M4 availability vs unit cost; (b) Post-hoc tolerance scan."""
    freeze_path = REPO / "python/experiments/phase4_m4_20261208/phase5_policy_freeze.json"
    m4_csv = REPO / "python/experiments/phase4_m4_20261208/m4_confirmatory_summary.csv"
    tol_tsv = REPO / "doc/thesis/m4_tolerance_sensitivity_20261210.tsv"

    with freeze_path.open(encoding="utf-8") as f:
        freeze = json.load(f)

    pilot_by_name = {item["name"]: item for item in freeze["pilot_evaluations"]}
    pilot_without = freeze["pilot_evaluations"][0]["without"]

    heldout = {}
    with m4_csv.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["tolerance_us"] == "500" and r["cross_tolerance_us"] == "" and r["block"] == "合并":
                heldout[r["arm"]] = r

    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(150 / 25.4, 142 / 25.4),
        gridspec_kw={"height_ratios": [1.0, 1.15]},
        layout="constrained",
    )

    # ---- Panel (a): Pilot 4 runs (N=15) & Held-out 3 blocks (N=45) ----
    labels = [
        "先导\n无信标",
        "先导 B2\n(1.0 s)",
        "先导 B3*\n(1.5 s)",
        "先导 B4\n(2.0 s)",
        "留出\n无信标",
        "留出 B4\n(2.0 s)",
    ]
    xs = np.array([0.0, 1.0, 2.0, 3.0, 4.35, 5.35])

    first_n = np.array([
        pilot_without["first_N"],
        pilot_by_name["B2"]["with_arm"]["first_N"],
        pilot_by_name["B3"]["with_arm"]["first_N"],
        pilot_by_name["B4"]["with_arm"]["first_N"],
        int(heldout["without"]["first_n"]),
        int(heldout["with"]["first_n"]),
    ], dtype=float)
    usable = np.array([
        pilot_without["U"],
        pilot_by_name["B2"]["with_arm"]["U"],
        pilot_by_name["B3"]["with_arm"]["U"],
        pilot_by_name["B4"]["with_arm"]["U"],
        int(heldout["without"]["first_usable"]),
        int(heldout["with"]["first_usable"]),
    ], dtype=float)
    unknown = np.array([
        pilot_without["X"],
        pilot_by_name["B2"]["with_arm"]["X"],
        pilot_by_name["B3"]["with_arm"]["X"],
        pilot_by_name["B4"]["with_arm"]["X"],
        int(heldout["without"]["first_unknown"]),
        int(heldout["with"]["first_unknown"]),
    ], dtype=float)
    unit_ms = [
        None,
        pilot_by_name["B2"]["with_arm"]["unit_us"] / 1000.0,
        pilot_by_name["B3"]["with_arm"]["unit_us"] / 1000.0,
        pilot_by_name["B4"]["with_arm"]["unit_us"] / 1000.0,
        None,
        float(heldout["with"]["unit_confirmed_us"]) / 1000.0,
    ]

    usable_pct = usable / first_n * 100.0
    unknown_pct = unknown / first_n * 100.0

    w = 0.54
    ax1.bar(xs, usable_pct, width=w, color=IEEE, edgecolor=INK, lw=0.6, zorder=3)
    ax1.bar(xs, unknown_pct, bottom=usable_pct, width=w, color=BLE_SOFT,
            edgecolor=INK, lw=0.6, hatch="..", zorder=3)

    # Place task fraction labels cleanly ABOVE every bar so wide ranges (e.g. 44–45/45) never clip
    for i, x in enumerate(xs):
        u_cnt = int(usable[i])
        x_cnt = int(unknown[i])
        n_cnt = int(first_n[i])
        top = usable_pct[i] + unknown_pct[i]
        txt = f"{u_cnt}/{n_cnt}" if x_cnt == 0 else f"{u_cnt}–{u_cnt + x_cnt}/{n_cnt}"
        ax1.text(x, top + 2.5, txt, ha="center", va="bottom", color=INK, zorder=5)

    ax1.axvline(3.675, color=SLATE, lw=0.9, ls="--", zorder=2)
    ax1.set_xticks(xs, labels)
    ax1.set_xlim(-0.62, 5.98)
    ax1.set_ylim(0, 118)
    ax1.set_yticks([0, 25, 50, 75, 100])
    ax1.set_ylabel("静默后首项可用率/%")
    ax1.set_title("(a)", loc="left")
    ax1.grid(axis="y", color=GRID, lw=0.5)

    ax1r = ax1.twinx()
    ax1r.spines["top"].set_visible(False)
    ax1r.spines["right"].set_visible(True)
    ax1r.spines["right"].set_color(INK)
    ax1r.tick_params(axis="y", colors=INK)
    ax1r.yaxis.label.set_color(INK)

    p_idx = [1, 2, 3]
    ax1r.plot(xs[p_idx], [unit_ms[i] for i in p_idx], color=ACCENT, lw=1.6,
              marker="D", ms=5.5, mec=INK, mew=0.6, zorder=6)
    ax1r.plot([xs[5]], [unit_ms[5]], color=ACCENT, lw=0.0,
              marker="D", ms=6.0, mec=INK, mew=0.6, zorder=6)

    # Put white pill behind unit-cost numbers for crisp contrast on teal bars
    pill = dict(facecolor="white", edgecolor=ACCENT, lw=0.6, boxstyle="round,pad=0.16")
    y_offsets = {1: -4.2, 2: -4.2, 3: -4.2, 5: -4.2}
    for i, val in enumerate(unit_ms):
        if val is None:
            ax1.text(xs[i], 23.0, "N/A", ha="center", va="bottom", color=ALERT)
        else:
            ax1r.text(xs[i], val + y_offsets[i], f"{val:.2f}", ha="center", va="top",
                      color="#9C4D08", bbox=pill, zorder=7)

    ax1r.set_ylim(0, 32)
    ax1r.set_yticks([0, 10, 20, 30])
    ax1r.set_ylabel("单位成功波形/(ms/任务)")

    handles_a = [
        Patch(facecolor=IEEE, edgecolor=INK, lw=0.6, label="确认可用"),
        Patch(facecolor=BLE_SOFT, edgecolor=INK, lw=0.6, hatch="..", label="放行待核"),
        Line2D([0], [0], color=ACCENT, lw=1.6, marker="D", ms=5.5, mec=INK, mew=0.6,
               label="单位成功波形"),
    ]
    ax1.legend(handles=handles_a, loc="lower right", bbox_to_anchor=(1.0, 1.01),
               ncol=3, frameon=False, handlelength=1.25, columnspacing=0.75, handletextpad=0.35)

    # ---- Panel (b): Post-hoc tolerance sensitivity scan (150-500 us) ----
    series = [
        ("usable", "确认可用", IEEE, "", "white"),
        ("unknown_truth", "放行待核", BLE_SOFT, "..", INK),
        ("over_tolerance", "放行后超差", ALERT_SOFT, "//", INK),
        ("rejected", "门控拒绝", REJECT_FILL, "", INK),
    ]
    counts: dict[int, Counter] = defaultdict(Counter)
    with tol_tsv.open(encoding="utf-8", newline="") as f:
        for r in csv.DictReader(f, delimiter="\t"):
            if r["arm"] == "with":
                t = int(r["tolerance_us"])
                for key, *_ in series:
                    counts[t][key] += int(r[key])

    tolerances = sorted(counts)
    assert tolerances == list(range(150, 501, 50))
    assert all(sum(c.values()) == 45 for c in counts.values())
    y_pos = np.arange(len(tolerances))
    starts = np.zeros(len(tolerances), dtype=float)

    for key, label, color, hatch, txt_col in series:
        vals = np.array([counts[t][key] for t in tolerances], dtype=float)
        ax2.barh(y_pos, vals, left=starts, height=0.66, color=color,
                 edgecolor=INK, linewidth=0.55, hatch=hatch, label=label, zorder=3)
        for i, v in enumerate(vals):
            if key == "over_tolerance" and 0 < v < 5:
                cx = starts[i] + v / 2
                offset = 16 if cx < 22.5 else -16
                ax2.annotate(f"超差 {int(v)}", xy=(cx, y_pos[i]),
                             xytext=(offset, 0), textcoords="offset points",
                             ha="left" if offset > 0 else "right", va="center",
                             color=INK, bbox=dict(fc="white", ec="none", pad=0.7),
                             arrowprops=dict(arrowstyle="-", color=INK, lw=0.8,
                                             shrinkA=0, shrinkB=0), zorder=6)
            elif v >= 5:
                cx = starts[i] + v / 2.0
                if hatch:
                    ax2.text(cx, y_pos[i], f"{int(v)}", va="center", ha="center",
                             color=txt_col,
                             bbox=dict(facecolor=color, edgecolor="none", pad=0.4),
                             zorder=5)
                else:
                    ax2.text(cx, y_pos[i], f"{int(v)}", va="center", ha="center",
                             color=txt_col, zorder=5)
        starts += vals

    ytick_labels = [f"{t}*" if t in (150, 500) else f"{t}" for t in tolerances]
    ax2.set_yticks(y_pos, ytick_labels)
    ax2.invert_yaxis()
    ax2.set_xlim(0, 45)
    ax2.set_xticks([0, 9, 18, 27, 36, 45])
    ax2.set_ylabel("单侧容差/μs")
    ax2.set_xlabel("静默后首项任务数/项（三区组合计 45 项）")
    ax2.set_title("(b)", loc="left")
    ax2.grid(axis="x", color=GRID, lw=0.5)
    ax2.legend(loc="lower right", bbox_to_anchor=(1.0, 1.01), ncol=4,
               frameon=False, handlelength=1.15, columnspacing=0.65, handletextpad=0.35)

    fig.savefig(PIC / "ch5_m4_beacon.pdf")
    plt.close(fig)


def plot_fig5_3_l2_modes() -> None:
    """Fig 5-3: (a) L2 admission mode & masking comparison; (b) L2-3 high-drift tolerance curve."""
    l2_csv = REPO / "python/experiments/phase4_m4_20261208/l2_phase_summary.csv"

    rows = {}
    with l2_csv.open(encoding="utf-8") as f:
        for r in csv.DictReader(f):
            if r["run"] == "合并" and r["phase"] == "all" and r["side"] == "ble":
                rows[r["scenario"]] = r

    fig, (ax1, ax2) = plt.subplots(
        2, 1, figsize=(150 / 25.4, 134 / 25.4),
        gridspec_kw={"height_ratios": [1.0, 1.08]},
        layout="constrained",
    )

    # ---- Panel (a): 5 scenarios out of 48 tasks ----
    scen_order = [
        ("L2-0", "L2-0 零扰动（本地）"),
        ("L2-2", "L2-2 单侧遮蔽（本地）"),
        ("L2-1", "L2-1 双侧遮蔽（本地）"),
        ("L2-4", "L2-4 双侧遮蔽（立即）"),
        ("L2-5", "L2-5 双侧遮蔽（严格）"),
    ]
    series = [
        ("usable", "确认可用", IEEE, "", "white"),
        ("unknown_truth", "放行待核", BLE_SOFT, "..", INK),
        ("over_tolerance", "放行后超差", ALERT_SOFT, "//", INK),
        ("rejected", "门控拒绝", REJECT_FILL, "", INK),
    ]

    y_pos = np.arange(len(scen_order))
    starts = np.zeros(len(scen_order), dtype=float)
    for key, label, color, hatch, txt_col in series:
        vals = np.array([int(rows[sid][key]) for sid, _ in scen_order], dtype=float)
        ax1.barh(y_pos, vals, left=starts, height=0.62, color=color,
                 edgecolor=INK, linewidth=0.55, hatch=hatch, label=label, zorder=3)
        for i, v in enumerate(vals):
            if v >= 5:
                cx = starts[i] + v / 2.0
                if hatch:
                    ax1.text(cx, y_pos[i], f"{int(v)}", va="center", ha="center",
                             color=txt_col,
                             bbox=dict(facecolor=color, edgecolor="none", pad=0.4),
                             zorder=5)
                else:
                    ax1.text(cx, y_pos[i], f"{int(v)}", va="center", ha="center",
                             color=txt_col, zorder=5)
        starts += vals

    ax1.set_yticks(y_pos, [lbl for _, lbl in scen_order])
    ax1.invert_yaxis()
    ax1.set_xlim(0, 48)
    ax1.set_xticks([0, 12, 24, 36, 48])
    ax1.set_xlabel("计划定时任务数/项（三区组合计 48 项）")
    ax1.set_title("(a)", loc="left")
    ax1.grid(axis="x", color=GRID, lw=0.5)
    ax1.legend(loc="lower right", bbox_to_anchor=(1.0, 1.01), ncol=4,
               frameon=False, handlelength=1.10, columnspacing=0.55, handletextpad=0.30)

    # ---- Panel (b): L2-3 high-drift tolerance curve (run=合并, phase=all, side=ble) ----
    tols = [150, 250, 500, 1000]
    scen_keys = [f"L2-3_tol{t}" for t in tols]
    planned = np.array([int(rows[k]["planned"]) for k in scen_keys], dtype=float)
    usable_c = np.array([int(rows[k]["usable"]) for k in scen_keys], dtype=float)
    reject_c = np.array([int(rows[k]["rejected"]) for k in scen_keys], dtype=float)
    unk_c = np.array([int(rows[k]["unknown_truth"]) for k in scen_keys], dtype=float)
    over_c = np.array([int(rows[k]["over_tolerance"]) for k in scen_keys], dtype=float)

    u_rate = usable_c / planned * 100.0
    r_rate = reject_c / planned * 100.0
    x_rate = unk_c / planned * 100.0
    o_rate = over_c / planned * 100.0

    ax2.plot(tols, u_rate, color=IEEE, lw=1.7, marker="o", ms=5.8,
             label="确认可用", zorder=5)
    ax2.plot(tols, r_rate, color=SLATE, lw=1.5, ls="--", marker="s", ms=5.2,
             label="门控拒绝", zorder=4)
    ax2.plot(tols, x_rate, color=BLE, lw=1.3, ls="-.", marker="^", ms=5.5,
             label="放行待核", zorder=4)
    ax2.plot(tols, o_rate, color=ALERT, lw=1.4, ls=":", marker="D", ms=4.8,
             label="放行后超差", zorder=4)

    # Annotate counts cleanly away from lines & legend
    def fraction(values, i):
        return f"{int(values[i])}/{int(planned[i])}"

    for i in (0, 1, 2):
        ax2.text(tols[i], u_rate[i] + 6, fraction(usable_c, i),
                 ha="center", va="bottom", color=IEEE)
    ax2.text(985, u_rate[3] - 6, fraction(usable_c, 3), ha="right", va="top", color=IEEE)
    ax2.text(500, r_rate[2] - 6.5, fraction(reject_c, 2), ha="center", va="top", color=SLATE)
    ax2.text(985, r_rate[3] + 5.5, fraction(reject_c, 3), ha="right", va="bottom", color=SLATE)
    ax2.text(930, x_rate[3] + 5, "待核 " + fraction(unk_c, 3), ha="right", va="bottom", color=BLE)

    ax2.set_xlim(95, 1065)
    ax2.set_ylim(-6, 112)
    ax2.set_xticks(tols)
    ax2.set_yticks([0, 25, 50, 75, 100])
    ax2.set_xlabel("单侧容差/μs")
    ax2.set_ylabel("占计划任务比例/%")
    ax2.set_title("(b)", loc="left")
    ax2.grid(axis="both", color=GRID, lw=0.5)
    ax2.legend(loc="lower right", bbox_to_anchor=(1.0, 1.01), ncol=4,
               frameon=False, handlelength=1.10, columnspacing=0.48, handletextpad=0.25)

    fig.savefig(PIC / "ch5_l2_modes_tol.pdf")
    plt.close(fig)


def main() -> None:
    setup_style()
    plot_fig5_2_m4_beacon()
    plot_fig5_3_l2_modes()
    print("Generated ch5_m4_beacon.pdf and ch5_l2_modes_tol.pdf successfully.")


if __name__ == "__main__":
    main()
