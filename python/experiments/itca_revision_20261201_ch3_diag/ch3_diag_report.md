# Point B (`b=26, z=0`, `Q=6000 µs`) 2410 MHz Diagnostic Mechanism Decomposition

> Scope: LC_CH3 transmits ch39-whitened ADV_NONCONN_IND C3 fragments on 2410 MHz (ch3) strictly as a controlled mechanism-isolation diagnostic; non-compliant with standard BLE advertising channels.

## 1. Mode Summary (`3 blocks × 100 tasks = 300 tasks/mode`)

| Mode | Carrier / Whitening | K | Blocks (`/100`) | Pooled (`/300`) | Mean ± SD (%) | Unit Cost (µs/task) |
| --- | --- | :-: | --- | ---: | ---: | ---: |
| JC | 2410 MHz (ch3 / w3, standard) | 3 | 100/94/100 | 294/300 | 98.0 ± 3.5 | 5681.6 |
| LC | 2480 MHz (ch39 / w39, standard) | 2 | 20/51/26 | 97/300 | 32.3 ± 16.4 | 17962.9 |
| LC-X | 2480 MHz (ch39 / w39, offline X-attempt) | 2 | 49/77/56 | 182/300 | 60.7 ± 14.6 | 9573.6 |
| LC_CH3 | 2410 MHz (ch3 / w39, diagnostic) | 2 | 90/76/70 | 236/300 | 78.7 ± 10.3 | 7383.1 |
| LC_CH3-X | 2410 MHz (ch3 / w39, diagnostic + X-attempt) | 2 | 95/89/89 | 273/300 | 91.0 ± 3.5 | 6382.4 |

## 2. Paired Mechanism Contrasts (`df=2`, $t_{0.975,2}=4.303$)

| Contrast | Block Diffs (pp) | Mean (pp) | 95% t-CI (pp) | Direction / CI Check |
| --- | --- | ---: | --- | --- |
| `LC_CH3 − LC` (2410 vs 2480 MHz carrier) | +70.0 / +25.0 / +44.0 | +46.33 | [-9.78, +102.45] | `df=2`, crosses zero, exceeds ±100 pp |
| `LC_CH3-X − LC-X` (carrier after X-attempt) | +46.0 / +12.0 / +33.0 | +30.33 | [-12.28, +72.95] | `df=2`, crosses zero, lies within ±100 pp |
| `LC-X − LC` (X-attempt on ch39) | +29.0 / +26.0 / +30.0 | +28.33 | [+23.16, +33.50] | `df=2`, does not cross zero, lies within ±100 pp |
| `LC_CH3-X − LC_CH3` (X-attempt on ch3) | +5.0 / +13.0 / +19.0 | +12.33 | [-5.11, +29.78] | `df=2`, crosses zero, lies within ±100 pp |
| `JC − LC_CH3` (same 2410 MHz: co-packaged K=3 vs C3 K=2) | +10.0 / +18.0 / +30.0 | +19.33 | [-5.67, +44.34] | `df=2`, crosses zero, lies within ±100 pp |
| `JC − LC_CH3-X` (same 2410 MHz after X-attempt) | +5.0 / +5.0 / +11.0 | +7.00 | [-1.61, +15.61] | `df=2`, crosses zero, lies within ±100 pp |
| `JC − LC` (overall Q=6000 baseline gap) | +80.0 / +43.0 / +74.0 | +65.67 | [+16.34, +115.00] | `df=2`, does not cross zero, exceeds ±100 pp |
| First-attempt (`K=1` slice) `LC_CH3 − LC` (carrier) | +57.0 / +20.0 / +28.0 | +35.00 | [-13.36, +83.36] | `df=2`, crosses zero, lies within ±100 pp |
| First-attempt (`K=1` slice) `JC − LC_CH3` (1 PDU vs 5 frags on ch3) | +24.0 / +7.0 / +44.0 | +25.00 | [-21.01, +71.01] | `df=2`, crosses zero, lies within ±100 pp |
| First-attempt (`K=1` slice) `JC − LC` (overall) | +81.0 / +27.0 / +72.0 | +60.00 | [-11.87, +131.87] | `df=2`, crosses zero, exceeds ±100 pp |
