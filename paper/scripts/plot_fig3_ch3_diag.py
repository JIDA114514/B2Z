#!/usr/bin/env python3
"""Generate Fig. 3 (paper/figures/fig-ch3-diag-decomposition.pdf):
Point B (b=26, z=0, Q=6000 us) 2410 MHz same-carrier diagnostic and offline recovery
directly from archived ch3_diag_summary.json (runs 2801-2809).
"""
from __future__ import annotations

import json
from pathlib import Path
import numpy as np
import matplotlib as mpl
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

mpl.rcParams.update({
    "pdf.fonttype": 42,
    "ps.fonttype": 42,
    "font.family": "serif",
    "font.serif": ["Times New Roman", "Tinos", "Liberation Serif", "Nimbus Roman", "DejaVu Serif"],
    "mathtext.fontset": "stix",
    "font.size": 8.0,
    "axes.linewidth": 0.75,
    "xtick.major.width": 0.7,
    "ytick.major.width": 0.7,
})

REPO_ROOT = Path(__file__).resolve().parents[2]
SUMMARY_JSON = (
    REPO_ROOT / "python" / "experiments" / "itca_revision_20261201_ch3_diag" / "ch3_diag_summary.json"
)
OUT_PDF = REPO_ROOT / "paper" / "figures" / "fig-ch3-diag-decomposition.pdf"


def main() -> None:
    data = json.loads(SUMMARY_JSON.read_text(encoding="utf-8"))
    modes = data["modes"]
    k1 = data["first_attempt_slice"]

    order = [
        ("LC",       "LC\n(ch39)",            "#D55E00", None),
        ("LC-X",     "LC-X\n(ch39)",          "#E69F00", "//"),
        ("LC_CH3",   r"LC$_{\mathrm{ch3}}$" + "\n(ch3*)",  "#CC79A7", None),
        ("LC_CH3-X", r"LC$_{\mathrm{ch3}}$-X" + "\n(ch3*)", "#56B4E9", "//"),
        ("JC",       "JC\n(ch3)",             "#0072B2", None),
    ]

    fig, (ax1, ax2) = plt.subplots(
        1, 2, figsize=(7.1, 2.38), dpi=300,
        gridspec_kw={"width_ratios": [1.14, 1.00], "wspace": 0.25}
    )

    x = np.arange(len(order))
    bar_w = 0.54
    block_markers = {0: "o", 1: "s", 2: "^"}
    block_jitters = {0: -0.13, 1: 0.0, 2: 0.13}

    # --- Panel (a): Joint resolution within Q=6 ms (bars + per-block markers) & K=1 slice (diamonds) ---
    for i, (key, _lbl, color, hatch) in enumerate(order):
        m = modes[key]
        mean_pct = float(m["mean_pct"])
        blocks = [float(v) for v in m["blocks"]]
        ax1.bar(
            x[i], mean_pct, width=bar_w,
            color=color, edgecolor="#222222", lw=0.6,
            hatch=hatch, alpha=0.88 if hatch is None else 0.78, zorder=2
        )
        for bi, val in enumerate(blocks):
            ax1.scatter(
                x[i] + block_jitters[bi], val,
                marker=block_markers[bi], s=18,
                facecolor="white", edgecolor="#111111", linewidth=0.72, zorder=5
            )
        ax1.text(
            x[i], 3.0, f"{mean_pct:.1f}%",
            ha="center", va="bottom", fontsize=7.4, fontweight="bold", color="white",
            bbox=dict(boxstyle="round,pad=0.12", fc="#222222", ec="none", alpha=0.75), zorder=6
        )

    # First attempt under the budgeted schedule mean markers for LC, LC_CH3, JC
    k1_map = [(0, "LC"), (2, "LC_CH3"), (4, "JC")]
    for idx, kkey in k1_map:
        ax1.scatter(
            x[idx], float(k1[kkey]["mean_pct"]),
            marker="D", s=24, facecolor="#111111", edgecolor="white", linewidth=0.55, zorder=6
        )

    ax1.set_ylim(0, 108)
    ax1.set_yticks([0, 20, 40, 60, 80, 100])
    ax1.set_xlim(-0.55, len(order) - 0.45)
    ax1.set_xticks(x)
    ax1.set_xticklabels([o[1] for o in order], fontsize=7.6)
    ax1.set_ylabel("Joint Resolution (%)", fontsize=8.0)
    ax1.set_title("(a) Point B (Q=6 ms) diagnostic and offline recovery", fontsize=8.2, fontweight="bold", pad=22)
    ax1.yaxis.grid(True, linestyle=":", alpha=0.5, zorder=0)
    ax1.spines["top"].set_visible(False)
    ax1.spines["right"].set_visible(False)

    leg_a = [
        Line2D([0], [0], marker="o", color="none", mfc="white", mec="#111111", ms=4.0, label="Block 1"),
        Line2D([0], [0], marker="s", color="none", mfc="white", mec="#111111", ms=3.8, label="Block 2"),
        Line2D([0], [0], marker="^", color="none", mfc="white", mec="#111111", ms=4.2, label="Block 3"),
        Line2D([0], [0], marker="D", color="none", mfc="#111111", mec="white", ms=4.2, label="1st-att. mean"),
    ]
    ax1.legend(
        handles=leg_a, loc="upper center", bbox_to_anchor=(0.50, 1.15),
        ncol=4, frameon=False, fontsize=7.5, handletextpad=0.25, columnspacing=0.6
    )

    # --- Panel (b): Pooled & Per-Block Unit Submitted Waveform Cost (us/task, log scale) ---
    for i, (key, _lbl, color, hatch) in enumerate(order):
        m = modes[key]
        unit = float(m["unit_cost_us"])
        sub_per_block = float(m["submitted_waveform_us"]) / 3.0
        block_units = [sub_per_block / float(b) for b in m["blocks"]]

        ax2.bar(
            x[i], unit, width=bar_w,
            color=color, edgecolor="#222222", lw=0.6,
            hatch=hatch, alpha=0.88 if hatch is None else 0.78, zorder=2
        )
        for bi, bu in enumerate(block_units):
            ax2.scatter(
                x[i] + block_jitters[bi], bu,
                marker=block_markers[bi], s=17,
                facecolor="white", edgecolor="#111111", linewidth=0.70, zorder=5
            )
        ax2.text(
            x[i], 4050, f"{unit / 1000.0:.2f}k" if unit < 10000 else f"{unit / 1000.0:.1f}k",
            ha="center", va="bottom", fontsize=7.4, fontweight="bold", color="white",
            bbox=dict(boxstyle="round,pad=0.12", fc="#222222", ec="none", alpha=0.75), zorder=6
        )

    ax2.text(
        3.0, 30000, "Same 2410 MHz carrier:\nJC $-$23.0% vs LC$_{\\mathrm{ch3}}$\nJC $-$11.0% vs LC$_{\\mathrm{ch3}}$-X",
        ha="center", va="center", fontsize=7.2, color="#1E3A5F",
        bbox=dict(boxstyle="round,pad=0.18", fc="#EFF6FF", ec="#2563EB", lw=0.6), zorder=7
    )
    ax2.set_yscale("log")
    ax2.set_ylim(3800, 44000)
    ax2.set_yticks([5000, 10000, 20000, 40000])
    ax2.set_yticklabels(["5k", "10k", "20k", "40k"], fontsize=7.8)
    ax2.set_xlim(-0.55, len(order) - 0.45)
    ax2.set_xticks(x)
    ax2.set_xticklabels([o[1] for o in order], fontsize=7.6)
    ax2.set_ylabel("Waveform cost (µs per joint task)", fontsize=8.0)
    ax2.set_title("(b) Unit submitted waveform cost (log scale)", fontsize=8.2, fontweight="bold", pad=22)
    ax2.yaxis.grid(True, which="major", linestyle=":", alpha=0.55, zorder=0)
    ax2.spines["top"].set_visible(False)
    ax2.spines["right"].set_visible(False)

    OUT_PDF.parent.mkdir(parents=True, exist_ok=True)
    fig.subplots_adjust(left=0.075, right=0.985, top=0.80, bottom=0.17)
    fig.savefig(OUT_PDF, format="pdf")
    plt.close(fig)
    print(f"Wrote {OUT_PDF}")


if __name__ == "__main__":
    main()
