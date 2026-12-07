# 阶段④详细实验方案：M1（时间校准与跨协议间距）与 M2（接入代价与稳定速率）

2026-12-07。本方案严格承接已冻结的[阶段③收发版本清单](phase3_transceiver_freeze_20261204.md)（`abafb2a`，`BOOT.bin` `11a57362...`，`Debug/app.elf` `e169bf7b...`），细化阶段④首批两个核心实验批次 **M1** 与 **M2** 的现场接线、参数矩阵、Run ID 分配、逐轮操作 SOP、质量门控与离线分析合同。完成 M1 与 M2 并复核数据后，再决定是否追加 M3 以及如何设计 M4 先导与阶段⑤策略冻结。

---

## 0. 通用执行纪律（M1 与 M2 共同遵守）

1. **禁止改动的冻结项**：不改动板端 `BOOT.bin` / `app.elf`、不改动主机 P1–P4 核心脚本、不升级两台 HackRF 固件（主 `3348a6c3` `2023.01.1`，从 `2926a0c3` `2021.03.1`），固定 `4 Msps`、`ci8`、`sign_convention = "ieee_minus_ble"`、`dc_block_hz = 1000`。
2. **目录隔离与归档流程**：
   - 每轮先生成请求 JSON 与清单到 `build/phase4_<batch>/`，在干净会话执行 `thesis_run record` 输出到 `build/phase4_<batch>/run_<id>`（避免接收器直接写中央目录触发公共索引自动刷新）。
   - 每轮结束即登记状态，连同失败、中断和不可判定轮按原 ID 归档至 `python/experiments/phase4_<batch>_20261207/run_<id>`；每批的 `thesis_analysis` 报告写入独立的 `analysis_<tag>/` 目录。
3. **Run ID 递增不复用**：历史 `1001–2810`、阶段②开发 `3013–3017` 与 `3071–3081`、阶段③冻结复跑 `3082–3083`、天线测试 `3084`、M1 正式及补采轮和 M2 先导 `3021`、`3086–3087` 均已占用。异常重采或超出预留号段的轮次从下一空闲顺延号开始，当前为 `3088`。
4. **磁盘规划**：每轮启动前实测工作盘可用空间；M1 全 15 轮原始 IQ 约 `21.6 GB`，M2 资格+扫描+确认全套原始 IQ 合计约 `26–28 GB`。M1 跑完并归档校准/分析后，仅在本机保留校准拟合轮（`3001`）、独立留出轮（`3003`）及代表性轮次的完整 `.ci8`，其余已校验轮次的 `.ci8` 可外置备份后按需释放，按 manifest 的 `expected_iq_bytes`、归档复制临时占用和 ≥15 GB 余量核定空间。

---

## 1. 批次 M1：双机共参考校准、JC 负载间距检验与 JC/SC 对照

### 1.1 实验目标与论文对应

- **目标 1（两步校准与独立留出检验，对应第 2/3 章）**：在正式 `2410 MHz`、`4 Msps` 无线 `R1` 配置下，拟合硬件通道偏置 $\Delta t_{\text{HW}}$ 与双解码器标记偏置 $\Delta t_{\text{dec}}$，并在严格不相交的独立留出轮检验残差分布与不确定度。
- **目标 2（JC 三负载点包内间距验证，对应第 3 章）**：检验 `JC` 在 `A (0,0)`、`C (2,6)`、`B (26,0)` 三个代表点的校正后跨协议间距是否收敛于名义公式 $(400+8b)\,\mu\text{s}$（`400 / 416 / 608 µs`），并报告逐轮匹配覆盖率。
- **目标 3（同载频 JC vs SC 离散度对照，对应第 4 章）**：在相同任务、相同 2410 MHz 载频与相同无线区组下，对比 `JC-A` 与 `SC-A` 的起点间距、实测均值及相对各自名义值（`SC-A` 由独立先导轮 `3002` 估计经验名义值）的离散程度。

### 1.2 现场准备与固定配置

- **物理台架**：接入 AntSDR（`/dev/ttyUSB1`）与双 HackRF（`3348a6c3` 10 MHz CLKOUT → `2926a0c3` CLKIN；P28 Pin 15 → Pin 16；优先尝试分插不同 USB 根控制器，如仍共 `Bus 001` 则如实登记 `lsusb -t`）。
- **射频条件与增益**：无线 `R1`，摆放好天线并拍照/记录距离与朝向；**开始 `3001` 后整个 M1 批次内严禁触碰或移动天线与线缆**。统一冻结 `lna=32, vga=20`（若接入后希望确认摆放覆盖率，可在 `3001` 之前用下一空闲顺延号跑 1 轮 6 任务短检；一旦开跑 `3001`，全批 `binding(cfg)` 必须完全一致，否则 `thesis_l1.py` 会直接拒绝评分）。
- **公共调度参数**：全部 15 轮统一采用 `period_ms=500`、`task_spacing_slots=6`、`tasks=25`、`value=2`（`K=2`，每轮 50 次活跃尝试、160 槽 / 80 s RF、含首尾 5 s 共 90 s 采集，单轮双路 IQ 精确 `1.44 GB`）、`aux_offset_us=300000`。选 `K=2` 增加了匹配机会。逐轮报告共同 RF 有效窗口/候选窗口、双链同尝试匹配/50 和 K 内联合任务/25，P95 同时给出有效样本数。

### 1.3 M1 完整执行排期表（15 轮，已通过 `thesis_config` 校验）

> **泄露隔离说明**：`thesis_l1.py` 严格禁止 `sc_pilot_runs` 或 `runs` 出现在 `fit_run_ids` 中，且要求 `fit_run_ids` 与 `holdout_run_ids` 严格不相交。下表将 `3001`（校准拟合）、`3002`（SC-A 经验名义先导）、`3003`（独立校准留出）完全解耦。

| 顺序 | Run ID | `stage` | `block` | 模式与负载 `(b, z)` | 名义间距 (µs) | 角色与用途 | 串口参考命令（`b2z_thesis_start?`） |
| ---: | :---: | :---: | :---: | :---: | :---: | --- | --- |
| 1 | **3001** | `calibration` | `null` | `JC (0, 0)` | 400 | **校准拟合轮**：拟合 $\Delta t_{\text{HW}}$ 与同 IQ $\Delta t_{\text{dec}}$ | `3001 500 25 0 0 1 0 2 0 6 5 6 300000 0 0 0` |
| 2 | **3002** | `pilot` | `null` | `SC (0, 0)` | 经验值 | **SC-A 独立先导轮**：估计 `SC-A` 经验名义间距 | `3002 500 25 0 0 2 0 2 0 6 5 6 300000 0 0 0` |
| 3 | **3003** | `held_out` | `null` | `JC (0, 0)` | 400 | **校准独立留出轮**：检验 $\Delta t_{\text{HW}}$ 与 $\Delta t_{\text{dec}}$ 留出残差 | `3003 500 25 0 0 1 0 2 0 6 5 6 300000 0 0 0` |
| 4 | **3004** | `held_out` | `1` | `JC-A (0, 0)` | 400 | 区组 1（顺序 `A → C → B → SC`） | `3004 500 25 0 0 1 0 2 0 6 5 6 300000 0 0 0` |
| 5 | **3005** | `held_out` | `1` | `JC-C (2, 6)` | 416 | 区组 1 | `3005 500 25 2 6 1 0 2 0 6 5 6 300000 0 0 0` |
| 6 | **3006** | `held_out` | `1` | `JC-B (26, 0)` | 608 | 区组 1 | `3006 500 25 26 0 1 0 2 0 6 5 6 300000 0 0 0` |
| 7 | **3018** | `held_out` | `1` | `SC-A (0, 0)` | 由 3002 估 | 区组 1（同载频 SC 对照） | `3018 500 25 0 0 2 0 2 0 6 5 6 300000 0 0 0` |
| 8 | **3019** | `held_out` | `2` | `SC-A (0, 0)` | 由 3002 估 | 区组 2（轮换顺序 `SC → B → A → C`） | `3019 500 25 0 0 2 0 2 0 6 5 6 300000 0 0 0` |
| 9 | **3007** | `held_out` | `2` | `JC-B (26, 0)` | 608 | 区组 2 | `3007 500 25 26 0 1 0 2 0 6 5 6 300000 0 0 0` |
| 10 | **3008** | `held_out` | `2` | `JC-A (0, 0)` | 400 | 区组 2 | `3008 500 25 0 0 1 0 2 0 6 5 6 300000 0 0 0` |
| 11 | **3009** | `held_out` | `2` | `JC-C (2, 6)` | 416 | 区组 2 | `3009 500 25 2 6 1 0 2 0 6 5 6 300000 0 0 0` |
| 12 | **3010** | `held_out` | `3` | `JC-C (2, 6)` | 416 | 区组 3（轮换顺序 `C → SC → B → A`） | `3010 500 25 2 6 1 0 2 0 6 5 6 300000 0 0 0` |
| 13 | **3020** | `held_out` | `3` | `SC-A (0, 0)` | 由 3002 估 | 区组 3 | `3020 500 25 0 0 2 0 2 0 6 5 6 300000 0 0 0` |
| 14 | **3011** | `held_out` | `3` | `JC-B (26, 0)` | 608 | 区组 3 | `3011 500 25 26 0 1 0 2 0 6 5 6 300000 0 0 0` |
| 15 | **3012** | `held_out` | `3` | `JC-A (0, 0)` | 400 | 区组 3 | `3012 500 25 0 0 1 0 2 0 6 5 6 300000 0 0 0` |

- **预计耗时与磁盘**：单轮采集 90 s + UART 转储约 45 s + 双链解码约 45 s ≈ 3 min/轮，15 轮全批约 **45–55 分钟**；全批裸 IQ 合计 **21.60 GB**。

### 1.4 M1 逐轮操作 SOP 与质量门控（必须逐轮过关）

1. **逐轮采集**：每轮按 `thesis_config` 生成 `manifest_<id>.json`，在干净 bash 会话执行 `thesis_run record ... --output build/phase4_m1/run_<id> --port /dev/ttyUSB1`。
   - **中断与损坏轮**。若预检失败、采集中断、IQ 长度或完整性校验失败，停止本轮流程，按原 Run ID 归档现有清单、日志、已落盘数据和失败原因，跳过粗检，使用新编号补采。若仅离线解码失败且原始 IQ 及板端账本完整，可从原 IQ 在新目录复算。
2. **逐轮即时粗检**：采集、账本核对和独立解码均完成后，立即用与阶段③相同的口径（IEEE 独立解码锚定 `6,000` 样本窗，双路原始 IQ 去直流 `1 kHz`、搜索半径 `±4,000` 样本、相关峰 `≥ 0.70`）计算本轮 `ieee_minus_ble` 中位粗偏置并保存为 `timing_diagnostic.json`：
   - **拟合轮先行**。3001 用 0 µs 作粗检参照。各轮均要求板端计划完成、无跳槽、违约、DMA 超时或调谐失败。粗检有效窗口少于 10 个记“不可判定”，达到 10 个且绝对偏差大于 2 µs 记“接收轴偏置异常”。其余通过。失败轮保留原始证据，按同角色、下一空闲顺延号补采。
   - **后续轮次**。拟合轮通过粗检后立即用其生成只含 fit 的 spec，并执行 `l1-calibrate`。保存 `summary.json` 中的 `hardware_offset_us` 作为此后各轮粗检参照。角色表始终记录实际采用的 Run ID，包括替代原预留号的补采轮。
3. **阶段卡口（跑完前 3 轮后先算一次校准再跑区组 1–3）**：
   - 先导和留出轮通过后，在同一份 fit spec 中补入独立留出轮的 `hardware_holdout`、`decoder_holdout`，写入新输出目录重新执行 `l1-calibrate`，确认两项 fit 偏置与第一次一致。
   - 硬件与解码器两项留出结果各自要求 `n ≥ 10`、`abs(median_us) < 1 µs`、`abs_p95_us < 1 µs`。不足 10 个有效观测记不可判定；超差保留结果并复核校准，暂停正式区组。重采只使用新编号。
4. **M1 最终汇总与收口**：
   - 15 个设计位次均有通过轮后，运行 `thesis_analysis l1-score`（`calibration` 指向 `l1_fit/summary.json`，`sc_pilot_runs: ["../run_3002"]`，`runs` 填入区组 1–3 全部 12 轮）。
   - 生成 `summary.json`、`runs.csv`、`rows.csv`，核对 `JC-A/C/B` 残差与覆盖率、`SC-A` 相对先导名义值的离散度，连同所有异常重试轮次（如有）一并登记质量门控统计表。
   - **IQ 留样**。拟合、SC 先导和留出三轮（预留 3001–3003，合计 4.32 GB）保留完整双路 IQ。冻结版 `l1-score` 对先导及全部正式评分轮都会检查两侧完整 IQ。其余 12 轮（17.28 GB）优先无损压缩或备份，复跑前按原路径恢复并核对 SHA-256。若只保留窗口或逐行结果，仍能核查已有统计，但原命令无法直接从这些材料全量重算。

---

### 1.5 M1 命令与校准 spec

[phase4_m1_check.py](../../python/control_match/phase4_m1_check.py) 是阶段④新增的离线质检入口，位于阶段③冻结清单之外。它读取已落盘数据，调用冻结版的账本校验、采集校验与互相关函数。批次归档时另记该入口的版本或 SHA-256。

在仓库根目录执行，`RUN` 取当前采集目录。拟合轮用 `REF=0`，后续轮读取实际拟合结果。脚本复用冻结的相关器，将每个有效 IEEE 起点前移 2,000 样本，在两路取同一段 6,000 样本。输出逐槽保留未解码、越界、低相关峰和匹配记录。粗检成功写出 JSON 后，板端与时间判据均通过返回 0，否则返回 1。输入缺失或损坏也可能导致非零退出，此时按输入错误归档，允许缺少诊断 JSON；数据完整但有效窗不足则保留标为 `insufficient_markers` 的 JSON。

```bash
RUN=build/phase4_m1/run_3001
REF=0
python3 -m python.control_match.phase4_m1_check "$RUN" --reference-us "$REF" --output "$RUN/timing_diagnostic.json"
# 后续轮从拟合报告取参照
# FIT=python/experiments/phase4_m1_20261207/fit_only
# REF=$(python3 -c 'import json,sys; print(json.load(open(sys.argv[1]))["hardware_offset_us"])' "$FIT/summary.json")
```

以下生成器接受实际归档的拟合目录和可选留出目录。第一次只传拟合目录，第二次按顺序传拟合与留出目录。硬件细检对所有可取的候选窗使用 ±16 样本搜索半径。解码器校准固定使用 BLE 侧同一 IQ，包含全部计划活动槽，保留漏解行。将代码保存为工作目录中的 `make_fit.py`。

```python
import json
import sys
from pathlib import Path

spec = {"correlation": {"dc_block_hz": 1000, "search_radius_samples": 16, "min_correlation": 0.7}}
for directory, suffix in zip(sys.argv[1:], ("", "_holdout")):
    run = Path(directory).resolve()
    manifest = json.loads((run / "manifest.json").read_text())
    board = manifest["board"]
    if manifest["mode"] != "JC" or (board["ble_extra"], board["ieee_extra"]) != (0, 0):
        raise ValueError(f"expected JC-A (b=0, z=0) calibration input: {run}")
    diag = json.loads((run / "timing_diagnostic.json").read_text())
    if diag["manifest_sha256"] != manifest["sha256"]:
        raise ValueError(f"diagnostic belongs to a different manifest: {run}")
    if diag["timing_status"] != "pass" or not diag["board_pass"]:
        raise ValueError(f"quality check failed for {run}")
    rows = diag["rows"]
    spec["hardware" + suffix] = [{"run": str(run), "windows": [
        [r["start_sample"], r["end_sample"]] for r in rows if "start_sample" in r]}]
    spec["decoder" + suffix] = [{"run": str(run), "source_side": "ble",
        "slots": [r["slot"] for r in rows], "known_marker_spacing_us": 400,
        "known_spacing_evidence": "JC-A, b=0, fixed firmware layout (400+8b) us"}]
print(json.dumps(spec, indent=2))
```

```bash
M1=python/experiments/phase4_m1_20261207
python3 make_fit.py "$M1/run_3001" > fit_only.json
python3 -m python.control_match.thesis_analysis l1-calibrate fit_only.json --output "$M1/fit_only"
# 3003 粗检通过后执行，若有补采则替换为实际目录
python3 make_fit.py "$M1/run_3001" "$M1/run_3003" > fit_holdout.json
python3 -m python.control_match.thesis_analysis l1-calibrate fit_holdout.json --output "$M1/l1_fit"
```

## 2. 批次 M2：同 IEEE 任务三组接入代价与受控有效吞吐率

### 2.1 实验目标与论文对应（第 4.4 节）

1. **三组接入代价分解**：在相同 IEEE 任务（`26 B` IEEE 记录，`z=0`、`K=1`）下，实测并分解 **独立 BlueBee（`pure`）**、**BLE 承载 BlueBee（`carried`，153 B 净荷）**、**完整 UC1 共包（`JC`，26 B BLE + 26 B IEEE）** 三组的有效提交波形（`1,088 / 1,440 / 1,648 µs`）、板端实时生成耗时（`frame` / `mapping` / `gfsk`）、AD9361 调频耗时及 DMA 占用。
2. **双调度轨道的受控稳定有效吞吐与瓶颈定位**：
   - **轨道 A（标准冻结调度 `aux_offset_us = 300,000 µs`）**：测定 `carried` 与 `JC` 在原 UC1 300 ms 偏移下的最高稳定速率及调度硬上限；
   - **轨道 B（短偏移 `aux_offset_us = 30,000 µs` + 独立 `pure`）**：测定三组逼近 Zynq-7020 实时合成极限时的最高稳定速率及相对 `pure` 的实测降幅，并与理论波形上界（`919.1 / 694.4 / 606.8 条/s`，降幅 `24.4% / 34.0%`）逐层对照。

### 2.2 现场切换与冻结的稳定判据

- **当前 `R0` 接法**。AntSDR 的 TX1 和 TX2 各经一根馈线直连一台 HackRF 的 `ANT` 口，两条支路各用一个发射口，现场无外接固定衰减器。板端 TX1/TX2 各设 `30000 mdB`（30 dB）。通过 `tx1_attenuation?` 与 `tx2_attenuation?` 在每次发射前和结束后分别读回，将输出存入本轮日志。板端重启后重新核对设置。板端读回值和接收 IQ 峰值分别用于核对发射设置与数字削峰，当前台架没有入端功率实测记录。
- **当前接收设置**。`sample_rate=4000000`、`ci8`、`lna=16`、`vga=16`，前端放大器与天线口供电关闭。`pure` 在 2410 MHz 仅录 IEEE 侧。`carried` 和 `JC` 在 2410 MHz 启用双收，保留 `3348a6c3` 为共参考和硬触发主机、`2926a0c3` 为 BLE 从机。冻结版清单将同一组 `lna`、`vga` 用到启用的两台接收机。双收开跑前按设备序列号登记 TX1/TX2 对应的接收机，并核对两侧 IQ 削峰。3087 短检只录制了 IEEE 支路。若接线调整改变 IEEE 射频路径、衰减或增益，在最终布局下重核三组资格。
- **增益先导记录**。3021 在 LNA 8 / VGA 0 下解析 0/100，3086 在 16/10 下解析 99/100，3087 在 16/16 下通过 6 项短检，解析 6/6，I/Q 分量范围 −7 至 +9，数字量化端点计数为 0。采用 16/16 作为下一轮 100 项 `pure` 资格复测的候选，复测另用新 Run ID。若改用短距无线 `R2_clean`，在该条件下重新执行资格检查。[3021](../../python/experiments/phase4_m2_20261207/run_3021/report.md) · [3086](../../python/experiments/phase4_m2_20261207/run_3086/report.md) · [3087](../../python/experiments/phase4_m2_20261207/run_3087/report.md)
- **M2 统一口径（受 `thesis_analysis m2` 强校验）**：
  - 同一份 `m2` 正式汇总表内所有轮次使用同一 `rf_condition`（全 `R0` 或全 `R2_clean`）、`ieee_record_bytes = 26`（`ble_extra=0, ieee_extra=0`）及 `K=1`。三种模式在最终射频布局和参数下各自完成 100/100 资格检查后，再冻结发射衰减和接收增益。改参前的轮次按原条件登记为先导。
  - **单轮稳定门槛**：`tasks = 100`，`ieee` 唯一成功任务解析率 **`≥ 99/100`**（`minimum_parse_fraction = 0.99`），板端 `state == "complete"` 且 `failed = skipped = dma_timeouts = retune_failures = deadline_misses = 0`，采集无异常（`capture_quality_passed = true`）。
  - **正式稳定点判据**：同一配置在 **3 个独立交替确认区组（`block = 1, 2, 3`，`role = "confirmation"`）** 中 **3/3 全部满足稳定门槛**，并以总成功任务数除以总观察时长计算 `effective_commands_per_s`（条/s）、`ieee_record_bytes_per_s`（`26 × 条/s`）及 `application_extra_bits_per_s`（`z=0` 处为 `0.0`）。
- **预登记观察窗规则（防首尾 lead/tail 稀释速率）**：
  - 每轮计划 100 项任务的精确窗口长度为 $N_{\text{obs}} = 100 \times L \times T_{\text{slot}}\text{ (ms)} \times 4000$ 样本（即精确的 $T_{\text{obs}} = 100 \cdot L \cdot T_{\text{slot}} / 1000\text{ s}$）。
  - 取该轮最早解码的计划任务 $k \in [1, 100]$ 的 IEEE 起点样本 $s_k$，确定性地反推窗口起点：
    $$\text{start} = \max\Big(0,\; \lfloor s_k \rfloor - \big((k-1) + 0.5\big) \cdot L \cdot T_{\text{slot}} \cdot 4000\Big),\quad \text{end} = \text{start} + N_{\text{obs}}$$
  - 将整数窗口限制在采集范围内，保持长度不变。完整采集但 IEEE 零解码时固定采用 `[0, N_obs)`，注明 `zero_decode_fallback`，分母仍为全部 100 项，记录 0/100、0 条/s。对可解码轮核对 `decoded_outside_window` 并如实报告。采集损坏或中断另记质量失败；保留原轮与诊断，缺失产物不虚填为 0/100。

### 2.3 M2 分步执行排期（三步走：M2-0 资格 → M2-1 扫描 → M2-2 三区组确认）

#### 步骤 M2-0：低速 100/100 先导资格检查兼共同低速成本基准（三种模式各一轮通过）

| 顺序 | Run ID | 模式 | `period_ms` / `L` / `aux` | 计划速率 | 槽数 / 时长 | 裸 IQ | 验收要求 |
| ---: | :---: | :---: | :---: | :---: | :---: | ---: | --- |
| 1 | **3021 已占用，复测从 3088 起核对空闲号** | `pure` | `500 ms` / `L=6` / `0` | 0.333 条/s | 610 / 305 s | 2.52 GB | **必须 100/100** IEEE，0 违约/0 超时 |
| 2 | **3022** | `carried` | `500 ms` / `L=6` / `300 ms` | 0.333 条/s | 610 / 305 s | 5.04 GB | **必须 100/100** IEEE，BLE 153 B `0xC1` 误判 0 |
| 3 | **3023** | `JC` | `500 ms` / `L=6` / `300 ms` | 0.333 条/s | 610 / 305 s | 5.04 GB | **必须 100/100** IEEE（同时报 BLE 与联合） |

- **资格卡口**：若任一组未达 `100/100`，先调整 `R0`/`R2_clean` 衰减或增益并更换新号重检，在最终相同布局、衰减、增益和 RF 条件下补齐三组各 `100/100`（改参前已通过的轮次仍登记为先导） 后**冻结 M2 射频条件**（此后全部正式扫描与确认轮无论成败一律保留入库）。
- **磁盘提示**。三组各一轮合计 `12.60 GB`，先导与补采单独核算。完成解码与 `m2` 验证后，若需腾空间可仅留通过资格的 JC 轮或外置备份三轮 `.ci8`。`thesis_analysis m2` 的汇总输入为已归档的配置、日志和解码数据。

#### 步骤 M2-1：受控速率扫描定位最高稳定候选与相邻失稳边界（`role="scan"`，`L=1, tasks=100, K=1`，预留 `3024–3038`）

利用阶段②实测的 Zynq-7020 实时调制耗时（`pure 42.5 ms`、`carried 56.5 ms`、`JC 64.7 ms`，LO 调频 `0.83 ms`），直接从接近物理边界的 `L=1` 合法周期向下精准扫描（每轮仅 110 槽、时长 6–44 s、裸 IQ 仅 `0.12–0.86 GB`）：

| 轨道与模式 | 预留 Run ID | 扫描周期序列 `period_ms`（`L=1, tasks=100`） | 对应计划速率 (条/s) | 预期定位目标 |
| --- | :---: | --- | --- | --- |
| **轨道 A：`carried (300 ms)`** | `3024–3025`（按需扩） | `400 → 380 → (370 / 360)` ms | `2.50 → 2.63 → (2.70 / 2.78)` | 定位最高无违约稳定点 $P^*_{\text{c300}}$ 及相邻首个 `deadline_miss` 失败点 |
| **轨道 A：`JC (300 ms)`** | `3026–3027`（按需扩） | `400 → 380 → (375 / 370)` ms | `2.50 → 2.63 → (2.67 / 2.70)` | 定位最高无违约稳定点 $P^*_{\text{j300}}$ 及相邻首个 `deadline_miss` 失败点 |
| **轨道 B：`pure (aux=0)`** | `3028–3030`（按需扩） | `60 → 55 → 50 → (45)` ms | `16.67 → 18.18 → 20.00 → (22.22)` | 定位 `pure` 实时合成天花板 $P^*_{\text{pure}}$ 及首个 `deadline_miss` 失败点 |
| **轨道 B：`carried (30 ms)`** | `3031–3032`（按需扩） | `110 → 100 → (95 / 90)` ms | `9.09 → 10.00 → (10.53 / 11.11)` | 定位短偏移稳定点 $P^*_{\text{c30}}$ 及首个 `deadline_miss` 失败点 |
| **轨道 B：`JC (30 ms)`** | `3033–3035`（按需扩） | `120 → 110 → 105 → (100)` ms | `8.33 → 9.09 → 9.52 → (10.00)` | 定位短偏移稳定点 $P^*_{\text{j30}}$ 及首个 `deadline_miss` 失败点 |
| **可选横向同速点** | `3036` | `pure` 于 `period_ms=400, L=1`（与轨道 A 同 2.50 条/s） | `2.50` | 便于在同一 2.50 条/s 计划速率下直接横向比较三组成本与解析率 |

- **扫描停止规则**。记录达标点与相邻更快的失稳点；若已到静态调度硬下限，登记生成器拒绝原因并报告已测最高稳定点。板端账本有违约时据实报告；仅解析率低于 99% 的轮次记“解析率未达标，原因未定”。顺延编号按全批实际占用统一分配。

#### 步骤 M2-2：最高稳定候选点的 3 区组独立交替确认（`role="confirmation"`，`block = 1, 2, 3`，共 15 轮）

对 M2-1 锁定的 5 个最高稳定候选点（$P^*_{\text{pure}}$、$P^*_{\text{c300}}$、$P^*_{\text{j300}}$、$P^*_{\text{c30}}$、$P^*_{\text{j30}}$）依次使用顺延空闲 Run ID（如接在扫描末尾后的连续 15 个号），以交替顺序执行 3 个独立区组：

- **区组 1（`block=1`）**：`pure` → `carried (300 ms)` → `JC (300 ms)` → `carried (30 ms)` → `JC (30 ms)`
- **区组 2（`block=2`）**：`JC (30 ms)` → `carried (30 ms)` → `pure` → `JC (300 ms)` → `carried (300 ms)`
- **区组 3（`block=3`）**：`carried (300 ms)` → `JC (30 ms)` → `JC (300 ms)` → `pure` → `carried (30 ms)`

- **确认失败回退**。保留原候选全部确认轮。仅针对失败的模式与偏移组合，退回扫描中紧邻的、较慢且已达标的周期，用新 Run ID 完成三个独立确认轮；其他通过的组合保留原确认结果。若无更慢的已达标候选，记录该轨道未确认稳定点，另行登记补扫。
- **耗时与磁盘**。资格轮单纯采集为 3 × 315 s，即 15 分 45 秒，另计预检、串口转储、解码与核验。原全批 50 分钟仅为初估，按 3021 单收与 3022 双收的实测墙钟时间更新。每轮开跑前按实际清单核算空间，扫描扩点和补采另计。

### 2.4 M2 离线汇总与输出交付

跑完 M2-0 / M2-1 / M2-2 后，编写 `m2_rate.json` 并执行：

```bash
python3 -m python.control_match.thesis_analysis m2 \
  python/experiments/phase4_m2_20261207/analysis_m2/m2_rate.json \
  --output python/experiments/phase4_m2_20261207/analysis_m2/report
```

spec 的每条记录都应包含整数半开窗及完整任务清单。例如 3021 在完整采集且零解码时，以下 Python 表达式生成可直接序列化的条目。常规轮按第 2.2 节代入实际起止索引。资格轮在分析器使用 `scan` 角色，在实验登记表另注“资格”。`block` 在采集前写入确认轮 manifest。路径相对于 spec 所在目录。

```python
entry = {"run": "../run_3021", "role": "scan", "window_samples": [0, 1200000000],
         "planned_task_ids": list(range(1, 101))}
spec = {"minimum_parse_fraction": 0.99, "minimum_blocks": 3, "runs": [entry]}
```

核验并提取以下论文核心产出：
1. 三组通过资格的共同低速点（按实际采用的 Run ID）的逐项波形开销（`1088 / 1440 / 1648 µs`）、板端生成耗时（`frame` / `mapping` / `gfsk`）、调频与 DMA 账本分解表；
2. 扫描曲线（`role="scan"`）的计划速率 vs. 有效命令速率 / IEEE 解析率 / 失稳瓶颈来源；
3. `highest_confirmed_points_by_aux_offset_us` 中 `300000` 与 `30000` 两套调度各自 3 区组确认的最高稳定吞吐（`effective_commands_per_s`，条/s）。按该值乘 26 得 IEEE 记录 B/s，当前 z=0 的应用扩展净荷为 0 bit/s。分别报告有效速率及相对 `pure` 的实测降幅 `reduction_relative_to_pure`，与理论波形降幅（`24.4% / 34.0%`）并列汇报。

---

## 3. M1 与 M2 完成后的阶段评估与后续决策点

完成 M1（15 轮 + L1 校准/评分报告）与 M2（资格 + 扫描 + 3 区组确认 + M2 汇总报告）并归档提交后，依据实测结果共同决定下一批安排：

1. **是否需要 M3（`3041–3046`）**：核查已有 P4 结果与 M1/M2 新数据是否已足以支撑第 5 章选参；仅当 LC 分片门槛 `(1,0)` vs `(2,0)` 或 A 点 LC `K=3` vs `K=4` 确需补证时再启动 M3，否则正式记录跳过理由。
2. **启动 M4 先导（`3051+`）**：切回 `R1` 无线条件，利用 M1 实录的解析覆盖率与计划时基到接收标记的拟合频偏，设计 M4 稀疏任务先导（确定稀疏间隔、满足 8 点建链的固定信标间隔、整轮预算与 L2 扰动参数表），冻结阶段⑤策略后再跑 3 个独立留出区组。
