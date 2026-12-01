# UC1 Point B Cross-Attempt Fragment Recovery Replay (LC-X)

- **Generated UTC**: `2026-12-01T05:11:57.868620+00:00`
- **Git HEAD**: `db85f9f`
- **Script**: `python/control_match/uc1_lc_cross_attempt_replay.py` (SHA-256 `ff5ae9b0febca4a8bdb0bae9898a047484d2ced7a9fdda94ea57aaa88340fd99`)
- **Evidence Type**: `offline_cross_attempt_fragment_replay_on_archived_p4_captures`
- **P5 Cross-Check**: P5 frozen-table cross-check (`python/experiments/p5_freeze_20261124/p5_p4_runs.csv`): `all_matched=True` across `12` runs (`6` LC + `6` JC: original 4 quadrants, submitted/unused waveform durations, and C3 fragment counts).

> Read-only offline replay on archived P4 Point B LC captures (`2739/2746/2761` for `K=1`; `2742/2743/2764` for `Q=6000 µs`).
> Index coverage, conflict detection (including partial tasks and C3 metadata mismatches), and valid post-CRC+plan recovery are reported separately. `JC` (ch3) vs `LC`/`LC-X` (ch39) remains configuration-level.

## 1. Per-Run Breakdown (Point B LC: `B-K1` & `B-Q6000`)

| Run | Block | Strategy | K | Admitted C3 Frags | IEEE (`/100`) | BLE: Orig / RawInv / IndexUnion / LC-X | Joint: Orig / RawInv / IndexUnion / LC-X | Joint Gain | Conflict Tasks | Plan/Fill Reject | Orig Unit Cost (µs) | LC-X Unit Cost (µs) |
| ---: | :-: | --- | :-: | ---: | ---: | --- | --- | ---: | ---: | ---: | ---: | ---: |
| 2739 | B1 | k1 | 1 | 436 | 82/100 | 51 / 51 / 51 / 51 | 43 / 43 / 43 / 43 | +0 | 0 | 0 | 6753.5 | 6753.5 |
| 2746 | B2 | k1 | 1 | 427 | 82/100 | 44 / 44 / 44 / 44 | 36 / 36 / 36 / 36 | +0 | 0 | 0 | 8066.7 | 8066.7 |
| 2761 | B3 | k1 | 1 | 306 | 89/100 | 9 / 9 / 9 / 9 | 7 / 7 / 7 / 7 | +0 | 0 | 0 | 41485.7 | 41485.7 |
| 2742 | B1 | q6000 | 2 | 890 | 96/100 | 79 / 91 / 98 / 98 | 76 / 88 / 94 / 94 | +18 | 0 | 0 | 7642.1 | 6178.7 |
| 2743 | B2 | q6000 | 2 | 210 | 98/100 | 0 / 2 / 2 / 2 | 0 / 2 / 2 / 2 | +2 | 0 | 0 | N/A | 290400.0 |
| 2764 | B3 | q6000 | 2 | 615 | 99/100 | 17 / 26 / 45 / 45 | 17 / 26 / 44 / 44 | +27 | 0 | 0 | 34164.7 | 13200.0 |

## 2. Pooled Cell Summary & Paired Comparisons (`df=2`, $t_{0.975,2}=4.303$)

| Strategy | Mode | K | Blocks (`/100`) | Pooled (`/300`) | Mean ± SD (%) | Pooled Unit Cost (µs/task) | Paired `JC − Mode` (B1/B2/B3; Mean; 95% t-CI, pp) |
| --- | --- | :-: | --- | ---: | ---: | ---: | --- |
| k1 | JC (ch3) | 1 | 72/86/80 | 238/300 | 79.3 ± 7.0 | 2339.5 | — |
| k1 | LC orig (ch39) | 1 | 43/36/7 | 86/300 | 28.7 ± 19.1 | 10130.2 | +29/+50/+73 (+50.67; [-4.00, +105.34]) |
| k1 | LC-X offline (ch39) | 1 | 43/36/7 | 86/300 | 28.7 ± 19.1 | 10130.2 | +29/+50/+73 (+50.67; [-4.00, +105.34]) |
| q6000 | JC (ch3) | 3 | 99/100/92 | 291/300 | 97.0 ± 4.4 | 5740.2 | — |
| q6000 | LC orig (ch39) | 2 | 76/0/17 | 93/300 | 31.0 ± 39.9 | 18735.5 | +23/+100/+75 (+66.00; [-31.58, +163.58]) |
| q6000 | LC-X offline (ch39) | 2 | 94/2/44 | 140/300 | 46.7 ± 46.1 | 12445.7 | +5/+98/+48 (+50.33; [-65.29, +165.95]) |

## 3. Dynamic Verification Summary

- **B-k1 (`K_LC=1`, `K_JC=1`, `300` planned tasks)**:
  - Original same-attempt C3: BLE `104/300`, joint `86/300` (`28.7 ± 19.1%`, pooled unit cost `10130.2 µs/task`).
  - Raw invariant-only splicing (borrowing unchanged middle fragments without projection): BLE `104/300`, joint `86/300`.
  - Slot-normalized LC-X (CRC-16 + full task-plan & test-fill check): BLE matches all `104/300` index-union tasks; audit counts: `0` task(s) with conflicts (same_slot_dup=0, metadata=0, projected=0, multi_sender=0; post_proj_crc_fail=0); `0` plan mismatch(es); `0` test-fill failure(s); joint `86/300` (`28.7 ± 19.1%`, delta `+0` tasks / `+0.0 pp`, pooled unit cost `10130.2 µs/task`).
  - Paired `LC-X − LC`: `+0 / +0 / +0 pp`, mean `+0.00 pp`, 95% t-CI `[+0.00, +0.00] pp` (`df=2`, crosses zero, lies within ±100 pp).
  - Paired `JC (ch3) − LC-X (ch39)`: `+29 / +50 / +73 pp`, mean `+50.67 pp`, 95% t-CI `[-4.00, +105.34] pp` (`df=2`, crosses zero, exceeds ±100 pp); pooled unit cost for ch3 `JC` (`2339.5 µs/task`) is `76.9%` lower than ch39 `LC-X` (`10130.2 µs/task`).
- **B-q6000 (`K_LC=2`, `K_JC=3`, `300` planned tasks)**:
  - Original same-attempt C3: BLE `96/300`, joint `93/300` (`31.0 ± 39.9%`, pooled unit cost `18735.5 µs/task`).
  - Raw invariant-only splicing (borrowing unchanged middle fragments without projection): BLE `119/300`, joint `116/300`.
  - Slot-normalized LC-X (CRC-16 + full task-plan & test-fill check): BLE matches all `145/300` index-union tasks; audit counts: `0` task(s) with conflicts (same_slot_dup=0, metadata=0, projected=0, multi_sender=0; post_proj_crc_fail=0); `0` plan mismatch(es); `0` test-fill failure(s); joint `140/300` (`46.7 ± 46.1%`, delta `+47` tasks / `+15.7 pp`, pooled unit cost `12445.7 µs/task`).
  - Paired `LC-X − LC`: `+18 / +2 / +27 pp`, mean `+15.67 pp`, 95% t-CI `[-15.79, +47.12] pp` (`df=2`, crosses zero, lies within ±100 pp).
  - Paired `JC (ch3) − LC-X (ch39)`: `+5 / +98 / +48 pp`, mean `+50.33 pp`, 95% t-CI `[-65.29, +165.95] pp` (`df=2`, crosses zero, exceeds ±100 pp); pooled unit cost for ch3 `JC` (`5740.2 µs/task`) is `53.9%` lower than ch39 `LC-X` (`12445.7 µs/task`).
