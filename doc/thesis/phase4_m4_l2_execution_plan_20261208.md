# 阶段④/⑤ M4 稀疏时间信标与 L2 受控扰动回放详细实操计划

制定日期：2026-12-08  
适用分支：`main`（沿用[阶段③收发基线冻结清单](phase3_transceiver_freeze_20261204.md)固件与工具链，零代码修改）  
依据文档：[硕士论文大纲](master_thesis_outline_20261130.md) · [硕士实验执行计划](master_thesis_experiment_execution_plan_20261204.md) · [阶段④ M1/M2 统一实验报告](phase4_m1_m2_results_20261208.md) · [项目指引](../../AGENTS.md)

---

## 0. 计划范围、核心目标与硬性约定

本计划围绕硕士论文尚未闭环的两项**必做核心任务**展开，三区组留出结果用于检验稀疏定时策略，立即业务的策略依据另引既有实验：

1. **必做实机（M4，支撑第 5 章 5.1–5.4 节）**：切回无线部分丢包条件 `R1`，通过“2 轮 L1 重校 → 先导选参（无信标 vs. 三档固定间隔 `0x10` 信标）→ **阶段⑤策略与 L2 扰动参数表冻结** → 3 个独立交替区组留出验证”，验证固定发送前策略表及稀疏定时业务下**功能 A（固定间隔 `0x10` 纯时间信标）**的可用率收益与单位成功任务波形成本。
2. **必做离线（L2，支撑第 3.7 节与第 5.5 节）**：不新增额外硬件采集，直接基于 **M4 `with` 连续信标三区组实录**（辅以 M1 已有 `JC-A` 实录）运行冻结版 `thesis_analysis l2`，分段（正常跟踪 `tracking`、遮蔽更新 `masked`、恢复更新 `recovery`）评估本地预测误差、跨侧一致性及 `immediate` / `local` / `strict` 三种软件准入模式。
3. **明确排除项**：
   - **M3（`3041–3046`）默认跳过**：`B1 (1,0)` 有线直接承载（`run 2710`）、P4 A/B 点无线对照及确定性成本公式已满足第 4.5 节与第 5 章分界需求（仅当既有证据无法区分候选策略或支撑分片边界归因时再决定补测）。
   - **功能 B（逐任务动态切换）、功能 E（`AuxPtr` 跟随后时间连续性）**及 `AGENTS.md` 移出项不分配轮次或开发任务。

### 通用硬性约束

- **收发版本冻结**：继续使用阶段③已冻结的板端镜像（`BOOT.bin` `11a57362...`、`app.elf` `e169bf7b...`）及 `python/control_match/thesis_{config,preflight,capture,run,l1,l2,analysis}.py`，不重新编译烧录。
- **目录隔离与归档**：每轮先在 `build/phase4_m4/` 生成请求与清单，于干净会话运行 `thesis_run`，完成后连同 `raw/SHA256SUMS`、`tx_settings.{json,log}` 和逐轮报告归档至 `python/experiments/phase4_m4_20261208/run_<id>/`。
- **Run ID 递增不复用**：严格占用大纲预留的 **`3051–3070`**（共 20 号），若因跨启动 `-114.7 µs` 偏置异常或其他异常重试导致超界，顺延至当前下一空闲号 **`3171+`**，绝不复用或覆盖失败 ID。
- **磁盘空间与无损归档**：当前工作盘 `/` 剩余约 **18.86 GB**。M4-0 重校 2 轮共 `2.88 GB`，M4-1 先导 4 轮与 M4-2 正式 6 轮单轮各 `3.31 GB`（裸 IQ 合计 `35.98 GB`）。每轮完成解码与粗检，生成并核验原始文件的 SHA-256。非留样轮可用 zstd 无损压缩，流式解压核对原始散列后再释放裸文件；第三区组 with 臂保留裸 IQ。下表压缩率和净占用为估算，按首轮实测更新。校准或配对评分仍需裸文件，临时空间及处理顺序见第 6 节。

---

## 1. 现场切换至无线 `R1` 与台架固化

从 M2 馈线直连切回无线部分丢包条件 `R1` 时，按以下清单一次性落位并**在 `3051` 启动后全程严禁触碰天线与线缆**：

1. **物理接线**：
   - 拆除 M2 直连馈线，AntSDR TX1/TX2 与两台 HackRF One 恢复天线无线收发（双 HackRF 仍保持 `3348a6c3` 10 MHz CLKOUT → `2926a0c3` CLKIN；P28 Pin 15 → Pin 16 硬触发；主设备 `3348a6c3` 采 IEEE，从设备 `2926a0c3` 采 BLE）。
   - 记录天线间距、朝向并核对 `lsusb -t` 拓扑。
2. **固定无线收发参数（沿用 M1 `R1` 成功参数）**：
   - AntSDR：每轮发射前后均经 `/dev/ttyUSB1` 独立查询并确认 `tx1_attenuation=10000`、`tx2_attenuation=10000`（10 dB，等号后不加空格），写入 `tx_settings.{json,log}`。
   - 双 HackRF：`sample_rate = 4000000`、`ci8`、中心频点 `2410 MHz`、`lna = 32 dB`、`vga = 20 dB`、`amp = 0`、`antenna_enable = 0`、`rf_condition = "R1_m4"`（与 M1 的 `R1` 显式区分天线重摆后的新现场，此标签用于按现场配对；L1 另核对接收机序列号、角色、增益、采样配置与解码设置）。
3. **天线落位快速摸底（可选，不计入正式分母）**：
   - 若摆完天线后需确认无线部分丢包率落在目标区间（单次尝试双侧匹配约 **75%–92%**，既能体现真实无线丢包与重发/信标价值，又不至于过低导致无法 8 点建链），可先用 `3171` 跑 1 轮 6 任务 `JC` 短检（~18 s，0.29 GB），调至满意位置后**冻结摆放**再从 `3051` 开跑。

---

## 2. 步骤 M4-0：新无线布局 L1 两步校准与留出检验（`3051–3052`，2 轮）

因重新拆装了馈线与天线，必须在新 `R1_m4` 现场重新标定硬件通道偏置 $\Delta t_{\text{HW}}$ 与同 IQ 解码器偏置 $\Delta t_{\text{dec}}$，以生成供 `thesis_analysis l2` 与 `thesis_analysis m4` 强校验的 `l1_fit/summary.json`：

| 顺序 | Run ID | 角色 | 模式与负载 | 调度参数 | 槽数 / 时长 | 裸 IQ | 验收门禁 |
| ---: | :---: | :---: | :---: | --- | :---: | ---: | --- |
| 1 | **`3051`** | 校准拟合 (`calibration`) | `JC`, A `(0,0)` | `period=500 ms, tasks=25, K=2, L=6, aux=300 ms` | 160 / 80 s (+10 s) | 1.44 GB | `phase4_m1_check.py` 粗偏置 `abs(Δ) ≤ 2 µs`（拦截 `-114.7 µs` 异常），同次匹配 ≥ 30/50 |
| 2 | **`3052`** | 独立留出 (`calibration`) | `JC`, A `(0,0)` | 同上 | 160 / 80 s (+10 s) | 1.44 GB | 独立留出有效窗 ≥ 10；两项留出中位绝对残差与绝对残差 `P95 < 1.0 µs` |

- **异常处理**：若 `3051` 或 `3052` 触发阶段②已知的偶发跨启动 `-114.7 µs` 粗偏置异常（由 `python/control_match/phase4_m1_check.py` 立即自动检出），保留原异常轮入库，用顺延号（如 `3172`）不改配置立即补采 1 轮承接该位次。
- **离线校准命令**：
  ```bash
  python3 -m python.control_match.thesis_analysis l1-calibrate \
    python/experiments/phase4_m4_20261208/l1_fit_spec.json \
    --output python/experiments/phase4_m4_20261208/l1_fit
  ```
  确认 `l1_fit/summary.json` 满足 `P95 < 1.0 µs` 后冻结校准文件，此后所有 M4 实录及其 L2 回放均使用此 `l1_fit/summary.json`。

每次重新启动双机采集都有引入粗偏置的可能。对 3053–3062 每轮，在压缩 IQ 前运行以下粗检（将 RUN 替换为轮目录、HW 替换为 3051 拟合的有符号 `hardware_offset_us`）。校准轮初筛可引用 M1 的 −0.103083 µs。要求至少 10 个有效窗、与参考的绝对差 ≤ 2 µs、板端计数通过。保留失败记录，以空闲新号补同一位次，登记原号与替代号；正式评分始终沿用冻结补偿。

```bash
python3 -m python.control_match.phase4_m1_check RUN --reference-us HW --output RUN/timing_diagnostic.json
```

---

## 3. 步骤 M4-1：稀疏业务与功能 A 固定信标先导选参（`3053–3056`，4 轮）

### 3.1 稀疏时序与状态机/真值槽位对齐设计（已通过 `thesis_config` 与 `thesis_l2` 仿真核验）

根据冻结的接收端状态机 `ObservationClock`（`python/control_match/n5_observation.py`）与评分器 `thesis_l2.py` 的精确约束：

- **状态机硬阈值**：初始建链/重获需累积 `≥ 8` 个非探测训练点且跨度 `≥ 4,000 ms`（候选最小间隔 `candidate_min_interval_ms = 600 ms`）；稳态更新间隔 `≥ 1,000 ms`；更新年龄 `age ≤ 2,000 ms` 为 `tracking`，`2,000 < age ≤ 10,000 ms` 为 `holdover`，**`age > 10,000 ms` 进入 `stale` 并被本地准入门控拒绝**。
- **评分真值约束**：`thesis_l2._reference_targets()` 将每项任务的目标执行槽 `at_slot = first_slot + execute_slots` 自动加入 `probes`（绝不参与时钟训练），并以该槽实收 RF 标记作为真值。因此，固定 `0x10` 信标网格 `(beacon_start_slot, beacon_interval_slots)` **必须与所有任务的 `at_slot` 相位对齐**，计划相位重合仅提供观测机会。无信标臂的 E 槽静默，有信标臂也可能漏收。先按联合解析与双侧门控判定；已放行、未见已知超差且缺所需侧真值的任务记为 `unknown_truth`。

据此确定**全批统一稀疏任务模板**（`without` 与 `with` 两臂逐项任务完全一致）：

| 参数 | 冻结取值 | 物理含义与对齐依据 |
| --- | :---: | --- |
| `mode` / `profile` | `JC` / `sparse` | 唯一支持共同时间参考与固定 `0x10` 信标网格的模式 |
| `period_ms` / `aux_offset_us` | `500 ms` / `300,000 µs` | 冻结 UC1 标准调度，单次突发波形 `1,648 µs`（A 点 `b=0, z=0`） |
| `tasks` / `value` (`K`) | `16` / `2` | 每项任务 2 次尝试（覆盖部分丢包）；任务 1 位于槽 10（5 s）作热身，任务 `2–16` 共 **15 项静默后首项任务**（3 区组合计 **45 项**） |
| `task_spacing_slots` | `24`（`12.0 s`） | 相邻任务静默间隔 `11.5 s > 10.0 s`（`minimum_idle_ms = 10000`），分别记录从未建链与建链后失更；只有先建链才可能进入 stale |
| `valid_slots` / `execute_slots` | `5`（`2.5 s`）/ `6`（`3.0 s`） | 任务 `c` 的 `at_slot = 10 + 24(c-1) + 6 = 16, 40, 64, …, 376`，同时满足 `≡ 0 (mod 2)`、`≡ 1 (mod 3)`、`≡ 0 (mod 4)`！ |
| `total_slots` / 采集时长 | `394` / `197 s` (+10 s) | 单轮双路裸 IQ 精确 `3.31 GB`（`zstd` 后约 `1.1 GB`），远低于 `1024` 槽与 `600 s` 上限 |
| `run_budget_us` | `400,000 µs`（`400 ms`） | 整轮共享波形预算上限，同时合法容纳 `without`（`52.7 ms`）与三档信标候选（`215.9–351.0 ms`），如实报告未用预算 |

### 3.2 先导 4 轮执行矩阵

| 顺序 | Run ID | 臂别与候选网格 (`start`, `interval`) | 信标周期 | 计划命令尝试 | 计划 `0x10` 信标 | 计划总波形 | 检验重点 |
| ---: | :---: | :---: | :---: | ---: | ---: | ---: | --- |
| 1 | **`3053`** | `without` (`0, 0`) | 无信标 | 32 | 0 | 52.74 ms | 记录冷启动、拒绝原因和已放行但缺 E 真值的数量 |
| 2 | **`3054`** | `with-B2` (`0, 2`) | `1.0 s` | 32 | 181 | 351.02 ms | 密信标档，测量建链时间、实际 E 覆盖及额外成本 |
| 3 | **`3055`** | `with-B3` (`1, 3`) | `1.5 s` | 32 | 115 | 242.26 ms | 中间档，计划信标成本较 B2 低约 36%，记录成功进入模型的更新点及其间隔 |
| 4 | **`3056`** | `with-B4` (`0, 4`) | `2.0 s` | 32 | 99 | 215.89 ms | 省成本低频档：信标成本较 B2 降 45%，临界于 `tracking` 2 s 边界，检验 R1 丢包下建链与保持表现 |

> 注：以上四组参数均已于 2026-12-08 通过 `thesis_config.generate()` 与 `thesis_l2.score_strategy()` 合成仿真预检，三档 with 网格均覆盖全部计划 E 槽；实收真值覆盖率按侧及双侧另计。

### 3.3 阶段⑤策略与 L2 扰动参数表冻结卡口（开跑 M4-2 前必须落盘锁定）

四个先导 manifest 统一设 `stage="pilot", block=4`。先导 `3053–3056` 完成后，用 `thesis_analysis m4` 分别对 `(3053, 3054)`、`(3053, 3055)`、`(3053, 3056)` 打分，按以下预登记规则**一次性冻结阶段⑤配置**并写入 `python/experiments/phase4_m4_20261208/phase5_policy_freeze.json`：

1. **功能 A 固定信标网格选型规则**（严格遵循大纲 5.3 节次序）：
   - 主口径为双侧各 500 µs、local 门控、margin 50 µs、drift 20 ppm，跨侧差值单列。每臂在任务 2–16 中先核联合解析 ≥ 12/15。另逐臂记已证实可用数 U、已放行但缺真值的未定数 X，给出可用率界 [U/15, (U+X)/15]；已拒绝、未解析和已知超差均不能成功。两臂分别列双侧放行数及 E 真值覆盖数。无需凭空构造静默槽的 RF 时间。
   - 单轮先导只做选型。候选须达解析门槛、全轮观察到的超差放行为零、且候选 U 大于无信标臂 U+X。合格候选按全轮已证实成功任务的单位成本升序选取，平局取信标总波形较低者。若无合格档，在有已证实成功且无已知超差的档中按首项 U 降序、同分取较低成本，登记为探索性回退；若仍为空，暂停正式采集，记录失败原因。缺真值与零观测超差分别报告。

2. **业务策略总表冻结**（供第 5.1–5.4 节逐类汇总）：
   - **立即短业务**（A 点 `(0,0)`）：复用 P4 36 轮确认数据（`K=1` 下 `LC` 合并单位成本最低 `2,141.2 µs`；`Q=6 ms` 预算上限下 `JC/SC` 分配 `K=3`、`LC` 分配 `K=4`，`JC/SC` 单位成本低 14.8%–16.2%）与 M2 接入代价/吞吐定稿数据；
   - **立即长业务**（B 点 `(26,0)`）：复用 P4 与返修九轮同载频诊断数据（BLE 记录均可免分片，JC/SC 每次尝试的全部波形均为 1,856 µs，LC 含五个 BLE 分片与独立 IEEE 突发，共 2,904 µs）；
   - **定时稀疏业务**（A 点 `(0,0)`，静默间隔 `12 s`，预算 `400 ms`）：冻结为 `JC + K=2 + (start*, interval*)`，同时预登记**宽松（`500 µs`）与严格（`150 µs`）两档单侧容差**及双侧**跨侧一致性容差（`500 µs`）**（注：仅在业务明确规定跨侧容差时计入达标条件，默认同时报告不计入与计入两列；`SC`/`LC` 缺同义时间参考点，按大纲 5.4 节仅参与命令解析与成本对照，定时条件标为未验证）。
3. **L2 扰动参数表冻结**：将第 5 节的 6 组 L2 场景参数、随机种子 `20261208` 与遮蔽区间写入同一 `phase5_policy_freeze.json`。

---

## 4. 步骤 M4-2：阶段⑤冻结后的三区组独立交替留出验证（`3057–3062`，6 轮）

锁定 `phase5_policy_freeze.json` 后，**不修改天线、增益、信标间隔、预算或门控规则**，以交替顺序完成 3 个独立采集区组（每区组含 `without` 与 `with` 一对，manifest 采集前写入 `block = 1, 2, 3` 与 `stage = "held_out"`）：

| 区组 (`block`) | 顺序 1（Run ID / 臂别） | 顺序 2（Run ID / 臂别） | 共享参数 | 单轮采集 / 压缩后存储 |
| :---: | :---: | :---: | --- | --- |
| **区组 1** | **`3057`** (`without`) | **`3058`** (`with`, `start*, interval*`) | `JC, sparse, P=500 ms, tasks=16, K=2, S=24, V=5, E=6, Q=400 ms` | 3.31 GB → `zstd` ~1.1 GB |
| **区组 2** | **`3059`** (`with`, `start*, interval*`) | **`3060`** (`without`) | 同上 | 3.31 GB → `zstd` ~1.1 GB |
| **区组 3** | **`3061`** (`without`) | **`3062`** (`with`, `start*, interval*`) | 同上 | 3.31 GB（保留原始 `.ci8`） |

### 4.1 离线正式评分命令与交付指标

```bash
# 1. 宽松容差（500 us）主评分
python3 -m python.control_match.thesis_analysis m4 \
  python/experiments/phase4_m4_20261208/m4_confirm_tol500_spec.json \
  --output python/experiments/phase4_m4_20261208/analysis_m4_tol500

# 2. 严格容差（150 us）同实录补充评分（不改变实发波形，检验容差敏感性）
python3 -m python.control_match.thesis_analysis m4 \
  python/experiments/phase4_m4_20261208/m4_confirm_tol150_spec.json \
  --output python/experiments/phase4_m4_20261208/analysis_m4_tol150
```

正式 spec 示例（置于批次根目录），按实际替代号更新路径。先导每次仅填写一对，各次共用 3053，不合并为三个独立区组。正式评分可逐区组运行单对 spec，再合并逐任务表及板端成本；为 150/500 µs 各生成两份 spec，分别省略和设置 `cross_tolerance_us: 500`，四种输出目录各自唯一。

```json
{"calibration":"l1_fit/summary.json","minimum_idle_ms":10000,
 "policy":{"mode":"local","local_margin_us":50,"drift_bound_ppm":20,"side_tolerance_us":{"ble":500,"ieee":500}},
 "required_sides":["ble","ieee"],"pairs":[{"without":"run_3057","with":"run_3058"},{"without":"run_3060","with":"run_3059"},{"without":"run_3061","with":"run_3062"}]}
```

每轮及三区组合并均严格报告以下指标（均保留分子分母，零成功成本记 `N/A`）：
- **静默后首项定时任务可用数 / 计划数**（`usable_first`，单轮分母 15，三区组合并分母 45）及已证实可用率之差 `first_usable_fraction_difference`。正式结论同时给出第 3.3 节的上下界；只有 with 下界高于 without 上界时才可据此确认可用率改善。区间重叠时报告门控、确认可用数与真值覆盖，成本注明“每项已证实成功”；跨区组先求和再相除；
- **全轮定时任务分类统计**（`usable`、`rejected`、`over_tolerance`、`unknown_truth`、`not_decoded`）与所需侧质量明细（`no_prediction`、`no_truth`、`gated_out`）；
- **全部相关提交波形成本**（`submitted_waveform_us`，单独列示 `submitted_beacon_waveform_us`）、**未用预算**（`unused_submitted_budget_us`）及**单位成功定时任务波形成本**（`unit_success_waveform_us = submitted_waveform_us / usable`）；
- **双侧跨侧一致性分布**（`cross_difference_us` 的中位数/P95/最大值）与是否计入跨侧容差两套口径对照；
- **信标收益审计结论**：由三个独立留出区组的实测收益与额外信标开销直接决定，不预设必然净收益。

---

## 5. 必做离线任务：L2 受控时钟扰动、遮蔽与准入模式回放（第 3.7 节 + 第 5.5 节）

不新增硬件发射，直接以 **M4-2 `with` 臂三区组实录（`3058`、`3059`、`3062`，每轮 197 s 含连续 `0x10` 信标）** 为主输入（并以 M1 已有 `JC-A` 三区组 `3004`、`3008`、`3012` 作短跨度无信标对照；M1 三轮仅做 L2-0，沿用 M1 自身的 l1_fit/summary.json；其 90 s 采集无法覆盖 150 s 斜坡。同一实录的多组扰动归属同一采集区组），执行以下预冻结的 **6 组 L2 回放矩阵**（统一 `seed = 20261208`，标明 `evidence = "controlled_timestamp_replay"`）：

| 场景编号 | 时钟扰动配置（BLE / IEEE） | 遮蔽窗口 `mask_windows_s` | 准入模式与容差 | 对应论文分析目标 |
| :---: | --- | :---: | --- | --- |
| **`L2-0`** | 零扰动（`0 ppm`, `delta=0`） | 无 | `local`, `margin=50 µs`, `drift=20 ppm`, `tol=500 µs` | 验证 L2 零扰动基线与 M4 实录本地预测残差本底 |
| **`L2-1`** | BLE `+20 ppm, delta=+10 ppm, off=+120 µs`<br>IEEE `-20 ppm, delta=-10 ppm, off=-80 µs`<br>`ramp=[50, 150] s` | 双侧 `[60, 85] s`（25 s 遮蔽 > 10 s `stale`） | `local`, `margin=50 µs`, `drift=30 ppm`, `tol=500 µs`, `cross_tol=500 µs` | **第 3.7 节核心三段检验**：逐侧核查是否观测到 `tracking → holdover → stale → reacquiring → tracking`、误差随更新年龄变化及重获过程（图 3-4） |
| **`L2-2`** | 同 `L2-1` | 仅 IEEE 单侧 `[60, 85] s`（BLE 正常） | 同 `L2-1` | 检验双侧定时任务中**单侧失更时的本地拦截能力**与跨侧一致性变化 |
| **`L2-3`** | BLE `+50 ppm, delta=+20 ppm, off=+120 µs`<br>IEEE `-50 ppm, delta=-20 ppm, off=-80 µs`<br>`ramp=[50, 150] s` | 双侧 `[60, 85] s` | `local`, `drift=50 ppm`, 扫描 `tol ∈ {150, 250, 500, 1000} µs` | 绘制**第 5.5 节容差—可用率与超差放行曲线**，揭示包络保守界与容差收紧对可用率的定量影响 |
| **`L2-4`** | 同 `L2-1` | 双侧 `[60, 85] s` | **`immediate`**（`tol=500 µs`） | 对比**立即处理基线**：统计直接以 available_sample 作为软件决策时刻的超差放行数及缺真值数 |
| **`L2-5`** | 同 `L2-1` | 双侧 `[60, 85) s` | **`strict`**（`external_reference_bound_ms = None`） | 验证**严格外部参考门控**：在未知发送板到空口绝对参考界时 已联合解析任务均拒绝，deadline 为 unknown；未联合解析单列 not_decoded |

### L2 离线执行命令与输出交付

以下为放在 `l2_specs/` 内的 L2-1 示例。时间窗按校正后的采样轴自录制起点计秒，左闭右开；遮蔽只影响时钟更新，评分保留已有观测。L2-1/4/5 只替换 policy.mode，其余参数保持相同。L2-3 沿用 50 µs margin、500 µs 跨侧阈值，各单侧容差独立输出。固定初相是指定值，seed 留作复现记录。每区组共 9 个配置（L2-3 占四个），另列 3 个 M1 零扰动输出。

```json
{"run":"../run_3058","calibration":"../l1_fit/summary.json","seed":20261208,
 "clocks":{"ble":{"initial_offset_us":120,"initial_ppm":20,"delta_ppm":10,"ramp_s":[50,150],"mask_windows_s":[[60,85]]},
           "ieee":{"initial_offset_us":-80,"initial_ppm":-20,"delta_ppm":-10,"ramp_s":[50,150],"mask_windows_s":[[60,85]]}},
 "policy":{"mode":"local","local_margin_us":50,"drift_bound_ppm":30,"side_tolerance_us":{"ble":500,"ieee":500}},
 "required_sides":["ble","ieee"],"cross_tolerance_us":500}
```


```bash
mkdir -p python/experiments/phase4_m4_20261208/analysis_l2
python3 -m python.control_match.thesis_analysis l2 \
  python/experiments/phase4_m4_20261208/l2_specs/L2-1_run3058.json \
  --output python/experiments/phase4_m4_20261208/analysis_l2/L2-1_run3058
```

汇总输出 `python/experiments/phase4_m4_20261208/l2_replay_report.md`：
- 分段（`tracking`、`masked`、`recovery`）报告每侧预测残差分布（中位数 / P95 / 最大值及有效样本数）、跨侧差值、更新年龄、状态转换序列，以及 `usable / rejected / over_tolerance / unknown_truth / not_decoded` 各分母统计；
- 明确分层标注 **L1 物理共参考实测**、**L2 实录时间戳受控扰动回放** 与 **历史 `2715–2717` 真实单侧断馈物理记录**，不将软件回放表述为独立晶振实机同步精度。

---

## 6. 实操时间线与结题检查清单

| 阶段 | 轮次 | 预计墙钟耗时 | 磁盘净增量（含 `zstd`） | 离开条件 |
| --- | :---: | :---: | ---: | --- |
| 现场切换 + 可选短检 | 0–1 轮 (`3171`) | ~5 分钟 | ~0.3 GB | 天线落位固定、双侧匹配约 75%–92%、TX 衰减 10 dB 核验 |
| **M4-0** L1 重校 | 2 轮 (`3051–3052`) | ~6 分钟 | ~0.9 GB（`zstd`） | `l1_fit/summary.json` 留出残差 `P95 < 1.0 µs`，无 `-114.7 µs` 异常 |
| **M4-1** 先导选参 | 4 轮 (`3053–3056`) | ~18 分钟 | ~4.4 GB（`zstd`） | 产出 3 档信标对比表，落盘并冻结 `phase5_policy_freeze.json` |
| **M4-2** 三区组留出验证 | 6 轮 (`3057–3062`) | ~27 分钟 | ~8.8 GB（留 `3062` 裸 IQ） | 3 个独立区组完整完成，`thesis_analysis m4` 输出全部通过校验 |
| **L2** 离线回放矩阵 | 0 新采集（纯软件） | ~2 分钟 | < 0.05 GB | M4 共 27 份回放及 M1 三份零扰动输出完整，汇总表与分阶段统计核对无误 |
| **合计** | **12 轮实机 + 全套 L2** | **~58 分钟** | **~14.1 GB（留余 ≥ 4.7 GB）** | 撰写 `doc/thesis/phase4_m4_l2_results_20261208.md` 并同步提交 Git |

表中磁盘与耗时均为估算。冻结版 preflight/capture 仅检查裸 IQ 所需字节。操作者在每轮前核对可用空间，按本轮 manifest 的 expected_iq_bytes 另留 3 GB；压缩、恢复与正式评分另按峰值核算。校准需能读取两轮裸 IQ；M4/L2 即使用逐任务观测评分，也会检查原路径 raw/ble.ci8 和 raw/ieee.ci8 的大小。按区组保留或恢复一对裸文件（6.624 GB），完成该对四套 M4 评分及 with 臂全部 L2 回放后再释放临时副本。若余量无法同时恢复一对，优先在采完每对、尚有裸文件时评分，提前核算下一对所需空间。勿按全批压缩后的净占用判断可否开跑。三区组合并从单对输出累加分子、分母、波形成本，保留每个独立区组的结果。
