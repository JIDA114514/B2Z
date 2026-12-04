# 阶段③收发版本冻结清单（2026-12-04）

2026-12-04。依据[总执行计划第 1/3 节](master_thesis_experiment_execution_plan_20261204.md#3-候选固件功能确认与冻结清单)、[阶段①计划书](phase1_joint_development_plan_20261204.md)与[阶段②实机验证报告](phase2_hardware_smoke_report_20261204.md)编制。本清单冻结**收发固件、主机软件与台架仪器基线（阶段③）**，与后续依据先导数据锁定的策略/信标/L2 扰动参数（阶段⑤）解耦。

> **阶段③验收通过。** Run 3082 通过板端调度、双链和输出隔离核查，接收轴粗检超门槛。原轮已归档，按原配置补采的 Run 3083 通过全部复跑判据。进入阶段④后先做 M1 正式校准和独立留出检验，留出通过后再采正式间距对照。

---

## 1. 源码与板端固件产物

| 项目 | 登记值 |
| --- | --- |
| 仓库与分支 | `B2Z` / `main` |
| 收发代码冻结基线 | `72985d2`（阶段① P1–P5 全部板端/主机代码与 213/213 回归通过） |
| 阶段②验证归档基线 | `9609500`（含 16 轮实机短测、Run 3076 最长窗口与 20 轮跨启动偏置复核） |
| 编译配置 | Xilinx SDK / Vitis `Debug` 配置，默认 `B2Z_N3_TRACE_ENABLED=1` |
| 启动打包描述 | [app_system.bif](../../hdl/projects/antsdre310/antsdre310.sdk/app_system/_ide/bootimage/app_system.bif)（`fsbl.elf` + `system_top.bit` + `Debug/app.elf`） |

### 1.1 板端二进制镜像校验和

| 产物 | 相对路径 | 大小 (B) | 修改时间 | SHA-256 |
| --- | --- | ---: | --- | --- |
| **启动镜像 `BOOT.bin`** | [BOOT.bin](../../hdl/projects/antsdre310/antsdre310.sdk/app_system/_ide/bootimage/BOOT.bin) | 5,640,784 | 2026-12-04 13:59 | `11a57362737ce041a105022ac98d69b0506fc4621b204d74f83b3460c0d10c15` |
| **应用镜像 `app.elf`** | [Debug/app.elf](../../hdl/projects/antsdre310/antsdre310.sdk/app/Debug/app.elf) | 3,080,036 | 2026-12-04 13:48 | `e169bf7bc295b1a4342915e9768066ec34fa62fc553a544a6fb786e6a2137e51` |
| 引导加载 `fsbl.elf` | `hdl/projects/antsdre310/antsdre310.sdk/system_top/export/system_top/sw/system_top/boot/fsbl.elf` | 510,812 | 2026-12-01 15:12 | `06d615a47f523f339604cf23a6671a9e666cbc6ea8c6c0d1f8403a5b16b4cd2c` |
| 逻辑比特流 `system_top.bit` | `hdl/projects/antsdre310/antsdre310.sdk/app/_ide/bitstream/system_top.bit` | 4,045,670 | 2026-07-13 20:34 | `7f502c37e924b6b1989d28e3562e0d6f19f35703bf0762ec4a378d923d428a03` |

### 1.2 SDK 实际编译源码一致性（5/5 逐字节同步）

以下 5 个改动文件在 [app_FreeRTOS/app/](../../app_FreeRTOS/app/) 与 `hdl/projects/antsdre310/antsdre310.sdk/app/src/app/` 间逐字节一致：

| 文件 | SHA-256 |
| --- | --- |
| `ble_exadv_secondary_gen.c` | `314024f2216f686ddc3d602f0cb8948d37ddb2b77f9e5e15a035e39d0eaf4031` |
| `ble_exadv_secondary_gen.h` | `2ed60d0bad1b5e89197a76feae97db1c2d958693432ee3350a1ddb92014b7289` |
| `bluebee_perf.c` | `a8e30fc0c4b9db68d8f56c44ecf043e17ed89ee2c5369a593d75234ab630a093` |
| `bluebee_perf.h` | `a86b2900218c959fa9c0bd296efea0a6fbc13923134f5fe75b106f71aa50c583` |
| `command.c` | `5e868b7bbaf635bab4d56307fc74ff42c1363827b5ecc243fb54d108efed9f41` |

- **板端串口启动身份核验**：串口 `/dev/ttyUSB1`（115200 8N1）执行 `help?` 应见 `b2z_thesis_start?`，执行 `bluebee_perf_status?` 应见 `state=idle`；默认发射衰减 `tx1_attenuation=10000`、`tx2_attenuation=10000`（10 dB），空闲 LO `2480 MHz`。

---

## 2. 主机环境与冻结脚本版本

| 依赖项 | 冻结版本 |
| --- | --- |
| 操作系统与内核 | Ubuntu Linux `7.0.0-44-generic` (`x86_64`) |
| Python | `3.14.4` |
| NumPy / SciPy / pyserial | `2.3.5` / `1.16.3` / `3.5` |
| HackRF 工具与库 | `hackrf_info 2026.01.3` / `libhackrf 2026.01.3 (0.9.2)` |
| 回归验证 | 4 组套件合计 **213/213 OK**（`control_match` 146、`exadv_rx` 18、`zigbee_rx` 10、`perf_test` 39） |

### 2.1 核心主机脚本 SHA-256

| 模块 | SHA-256 |
| --- | --- |
| [python/control_match/thesis_config.py](../../python/control_match/thesis_config.py) | `ba1b547baff96edf7f8944429716f4aa866a27a92780709e1172ff10bba8f6b9` |
| [python/control_match/thesis_preflight.py](../../python/control_match/thesis_preflight.py) | `ab5c811e1c9d76dc27c6d495f72f3ca780b6861bd77a365ac2ad820220d666a2` |
| [python/control_match/thesis_capture.py](../../python/control_match/thesis_capture.py) | `aebc7981abe50b64b423a17b66d933a4915c589a938c4a493c5b0f37a892e5e5` |
| [python/control_match/thesis_run.py](../../python/control_match/thesis_run.py) | `fd97d0b150ae4e70c1f1af317b814d06670993c626ec746e6fe672586c659a95` |
| [python/control_match/thesis_l1.py](../../python/control_match/thesis_l1.py) | `a87a139a4136ff93b5952e4af4dcecf018ff09c1cf9aec199de7d3b948d91bd7` |
| [python/control_match/thesis_l2.py](../../python/control_match/thesis_l2.py) | `eba44bebb5f8c18f390f5afc9e4c12620d2a5a89c0d11fece17b3fd15b4984cb` |
| [python/control_match/thesis_analysis.py](../../python/control_match/thesis_analysis.py) | `9287c7c3b0d70af436d888602ac2b9ea3febccf0519d5cd3e266c719812b5d0b` |
| [python/control_match/uc1_board_send.py](../../python/control_match/uc1_board_send.py) | `1e8cc15b2148cf46d4b9d42a4ef3125c521fb7d66428a94efa08794cbd0680c4` |
| [python/exadv_rx/receive.py](../../python/exadv_rx/receive.py) | `81c81f7d182ea64d88861b212c4694f909555a0726aa83bbf170979465703b82` |
| [python/zigbee_rx/control_receive.py](../../python/zigbee_rx/control_receive.py) | `8037765f2746f3aa3c58faa1d5685815a08608d4c6a5120cd59f7a9f5f776c4b` |

---

## 3. 仪器、接线与台架基线

| 项目 | 冻结配置 |
| --- | --- |
| 发送机 | AntSDR E310（Zynq-7020 / AD9363），使用自身独立晶振，串口 `/dev/ttyUSB1` |
| **IEEE 接收机（时钟与触发主机）** | HackRF One `000000000000000017c467dc3348a6c3`，FW **`2023.01.1 (API:1.07)`**；`CLKOUT` 输出 10 MHz，`P28 Pin 15` 输出硬件触发 |
| **BLE 接收机（时钟与触发从机）** | HackRF One `000000000000000017c467dc2926a0c3`，FW **`2021.03.1 (API:1.04)`**（明确决定**暂不升级**）；`CLKIN` 接收 10 MHz，`P28 Pin 16` 接收 `-H` 硬件触发 |
| 预检要求 | 每轮双收由 `thesis_preflight` 开启主机 CLKOUT、校验从机 CLKIN / Si5351C PLL B 锁定并在只收探针后核实 `MS0/MS4 = PLL src B`；重上电或重插 USB 后须自动重过 `preflight` |
| 采样与格式 | 固定 `4,000,000 Hz`（`4 Msps`），`ci8`（每侧 8 MB/s，双收 16 MB/s），`amp=0`、`antenna_enable=0` |
| 符号与解码约定 | 固定 `sign_convention = "ieee_minus_ble"`；独立离线解码（`dc_block_hz = 1000`），本侧先校验再跨侧匹配 |
| USB 拓扑与丢样边界 | 阶段②于 `Bus 001` 完成 495 s 双收，7.92 GB 与计划长度一致，设备无可审计的 USB 丢样计数（阶段④若条件允许优先将两台 HackRF 分插至不同 USB 根控制器，否则保持并记录实际 `lsusb -t`）；`capture.json` 固定记录 `usb_drop_counter = "unavailable_file_length_checks_sample_count_only"` |
| M1 逐轮粗检门控 | 正式 M1 采用独立校准轮拟合的固定 $\Delta t_{\text{HW}}$（禁止逐轮/逐包事后重对齐）；每轮定位同一 RF 标记做粗偏置核查，有效标记不足记“不可判定”，相对冻结 $\Delta t_{\text{HW}}$ 偏离 `> 2 µs` 记“接收轴偏置异常”，保留原 Run ID 统计并换新 Run ID 重采（详见[阶段②报告第 7.3 节](phase2_hardware_smoke_report_20261204.md#73-台架处置决定与阶段准入)） |

---

## 4. 阶段④允许调整的参数与已验证边界

连续采集期间**仅允许通过 `thesis_config` 请求 JSON 或实验接线调整以下已验证参数**，不得改动冻结固件、协议格式、解码器与核心评分逻辑：

| 参数 | 允许范围 / 已验证安全区间 | 实机验证依据与约束 |
| --- | --- | --- |
| `mode` | `pure` / `carried` / `JC` / `SC` / `LC` | 阶段② 11 条路径全部实机通过 |
| `profile` | `core`（全模式）/ `sparse`（仅 `JC`） | 阶段② `core` 与 `sparse` 全部通过 |
| `ble_extra` (`b`), `ieee_extra` (`z`) | `0 ≤ b ≤ 26`, `0 ≤ z ≤ 6`, `b + 4z ≤ 26`；`pure`/`carried` 固定 `b=0` | M1 固定 `A (0,0)`、`C (2,6)`、`B (26,0)`，名义间距分别为 400、416、608 µs。`(2,0)` 用于 M3 固定 `z=0` 的 LC 分片门槛对照 |
| `aux_offset_us` | `300000`（标准默认）或 `30000`（可选短偏移测试）；`pure`/`LC` 为 `0` | 两种偏移单位（300 / 30 µs）均已实机通过；`30000 µs` 下 `B2Z_AUXPTR_WINDOW_US=300u` 仅作板端软件保护窗 |
| `period_ms` | 满足静态保护窗，且考虑 Zynq-7020 实时合成耗时：<br>• `aux=300 ms`：建议 `≥ 380–500 ms`<br>• `aux=30 ms`（`carried`/`JC`）：120 ms 短测通过，100 ms 待测，稳定下限由 M2 扫描确定<br>• `pure`（无主次偏移）：实测合成 `42.5 ms`，建议 **`≥ 55–60 ms`** | 实测 `gfsk` 耗时：`pure ≈ 42.5 ms`、`carried ≈ 56.5 ms`、`JC/SC ≈ 64.7 ms`，LO 调频 `≈ 0.83 ms`；`Run 3017`（50 ms）触发 `deadline_miss`，`Run 3077/3015`（120 ms）0 违约 |
| `task_spacing_slots` (`L`), `tasks`, `K`, `valid_slots`, `execute_slots` | `10 + L × tasks ≤ 1024` 槽、总时长 `≤ 600 s`、`1 ≤ K ≤ 4`、`K ≤ L`、`valid ≥ K-1`、`execute > valid` | `Run 3076` 已实机验证至 `970 槽 / 485 s` 无超时 |
| `beacon_start_slot`, `beacon_interval_slots`, `run_budget_us` | 仅 `JC + sparse` 启用；`interval=0` 时 `start=0`；整轮计划波形 `≤ run_budget_us` | `Run 3074/3075/3076/3080/3081` 实机验证碰撞跳过与预算审计；注意 `control_engine` 需 8 个更新点完成建链 |
| `lna`, `vga` | HackRF 合法步进（LNA `0..40` 步进 8，VGA `0..62` 步进 2），单批次内冻结不变 | R1 无线实测推荐 `lna=32, vga=20`（接收侧量化端点计数见逐轮摘要）；`R0` 有线或 `R2_clean` 按不削波且高 SNR 原则开批前冻结 |
| `rf_condition`, `stage`, `block`, `calibration_id` | 如实登记（`rf_condition`：`R0` / `R2_clean` / `R1`；`stage` 固定枚举 `development` / `calibration` / `pilot` / `held_out`；`iq_retention`：`full` / `windows`） | 失败重试一律递增新 Run ID，不覆盖原目录 |

---

## 5. Run ID 占用扣除与阶段④号段规划

### 5.1 已占用编号（只读保留，正式采集避开）

- **会议历史与返修**：`1001–2766`、`2800–2810`（2800–2999 保留给会议返修）。
- **阶段②开发短测已占用**：`3013–3017`、`3071–3081`（共 16 轮，归档于 [thesis_dev_20261204](../../python/experiments/thesis_dev_20261204/)）。

### 5.2 阶段④正式批次预留号段（按[总执行计划第 4 节](master_thesis_experiment_execution_plan_20261204.md#4-冻结后连续实机安排)）

| 批次 | 预留号段 | 推荐 RF 条件 | 主要内容与顺序 | 留样策略 |
| --- | --- | --- | --- | --- |
| 冻结复跑校验 | `3082`、`3083`（均已占用） | `R1` | 干净会话 `JC` 短测。3082 粗检异常，3083 同配置补采通过 | 均保留双侧完整 IQ、日志和逐窗结果 |
| **M1（校准与时间对照）** | `3001–3012` + `3018–3020` | `R1`（校准轮另注实际条件） | 3 轮校准拟合/SC 先导/独立留出 + 3 个交替区组（`JC-A/C/B` + `SC-A` 交替） | **校准轮与留出轮保留完整双路 `.ci8`**；其余轮保留可复算标记窗或完整 IQ |
| **M2（三组代价与速率）** | `3021–3038`（超额从 `3084` 起顺延，逐轮核对未占用编号） | `R0` 或 `R2_clean`（低速三组 100/100 为先导资格） | `pure` / `carried` / `JC` 同任务节奏对照；`300 ms` 与 `30 ms` 分列；各组最高稳定点 3 区组交替复测 | 先完成离线解码与质量检查，代表性工作点留样，其余按磁盘计划处理 |
| **M3（可选分片/重发）** | `3041–3046` | `R1` | 仅当策略选参确需新证据时测 `(1,0)` vs `(2,0)` 或 LC `K=3` vs `K=4`；证据足够则记录跳过理由 | 同上 |
| **M4（稀疏任务与功能 A）** | `3051–3070`（超额顺延） | `R1` | 先导选参并冻结阶段⑤规则与 L2 扰动表，随后 3 个独立区组验证（含无信标/固定信标配对） | **L2 回放依赖轮保留完整 `.ci8` 或可重放历史窗** |

---

## 6. 标准运行与重算 CLI 入口

从仓库根目录 `/home/jida/Desktop/antsdr/B2Z` 执行（每次采集和分析均指向**全新目录**，严禁覆盖历史目录）：

```bash
# 1. 生成版本化清单（manifest.json）
python3 -m python.control_match.thesis_config <req.json> --output <manifest.json>

# 2. 独立设备与双机时钟预检（可选单跑）
python3 -m python.control_match.thesis_run preflight <manifest.json> --output <preflight-dir>

# 3. 完整实机采集（preflight -> 硬触发双收 -> 串口发送与逐槽对拍 -> 离线独立双解码）
python3 -m python.control_match.thesis_run record <manifest.json> --output <new-run-dir> --port /dev/ttyUSB1

# 4. 仅离线重解码（不改写原采集目录）
python3 -m python.control_match.thesis_run decode <run-dir>/manifest.json --raw <run-dir>/raw --output <new-replay-dir>

# 5. P4 分析入口（每次输出到新分析目录）
python3 -m python.control_match.thesis_analysis l1-calibrate <spec.json> --output <out-dir>
python3 -m python.control_match.thesis_analysis l1-score     <spec.json> --output <out-dir>
python3 -m python.control_match.thesis_analysis l2           <spec.json> --output <out-dir>
python3 -m python.control_match.thesis_analysis m2           <spec.json> --output <out-dir>
python3 -m python.control_match.thesis_analysis m4           <spec.json> --output <out-dir>
```

---

## 7. 干净会话冻结复跑验证（进入阶段④前最后一步）

接好发送板与两台 HackRF 后，从仓库根目录使用新的 shell 会话运行。阶段④的采集和重解码也先输出到中央实验目录之外的工作盘新目录，结束后再归档至 `python/experiments/`。由接收器直接向中央实验目录写入会自动刷新公共索引。

```bash
mkdir -p build/thesis_freeze_verify_20261204
cat <<'JSON' > build/thesis_freeze_verify_20261204/req_3082.json
{
  "run_id": 3082,
  "mode": "JC",
  "tasks": 6,
  "period_ms": 120,
  "task_spacing_slots": 1,
  "aux_offset_us": 30000,
  "lna": 32,
  "vga": 20,
  "rf_condition": "R1",
  "stage": "development"
}
JSON
python3 -m python.control_match.thesis_config \
  build/thesis_freeze_verify_20261204/req_3082.json \
  --output build/thesis_freeze_verify_20261204/manifest_3082.json
bash --noprofile --norc -c '/usr/bin/python3 -m python.control_match.thesis_run record \
  build/thesis_freeze_verify_20261204/manifest_3082.json \
  --output build/thesis_freeze_verify_20261204/run_3082 \
  --port /dev/ttyUSB1'
```

### 7.1 实测与判定

2026-12-04。两轮分别在无启动配置的独立 Bash 会话执行，使用原发送板、双 HackRF 时钟和触发角色。接收配置为 2410 MHz、4 Msps、LNA 32、VGA 20，现场为 R1 无线条件。两台 HackRF 挂在 Bus 001，一台经集线器接主机，另一台直接接根集线器。完整拓扑保存在每轮的预检记录中。

| 验收项 | Run 3082 | Run 3083 同配置补采 |
| --- | --- | --- |
| 共参考预检 | 外部参考验证通过，从机触发就绪 | 外部参考验证通过，从机触发就绪 |
| 板端回显和账本 | 16/16 槽，6/6 活动槽完成，提交 9,888 µs。违约、DMA 超时、调谐失败、串口转储溢出均为 0 | 16/16 槽，6/6 活动槽完成，提交 9,888 µs。违约、DMA 超时、调谐失败、串口转储溢出均为 0 |
| 双路采集和解码 | 双侧各正常录制并处理 47,680,000 个复采样，即 95,360,000 B/侧 | 双侧各正常录制并处理 47,680,000 个复采样，即 95,360,000 B/侧 |
| 独立解码任务 | BLE 2/6，IEEE 3/6，联合 2/6 | BLE 1/6，IEEE 3/6，联合 1/6 |
| 同一 RF 标记粗偏置（IEEE 减 BLE） | 3/3 个候选窗口有效，中位数 −114.518 µs，距参照值 114.548 µs | 3/3 个候选窗口有效，中位数 −0.216 µs，距参照值 0.246 µs |
| 原始双协议起点间距 | 2 个联合槽分别为 285.25 和 285.50 µs | 1 个联合槽为 399.75 µs |
| 逐轮判定 | 接收轴偏置异常，保留本轮 | 粗检通过，满足冻结复跑条件 |

粗检采用 3079 拟合轮的 +0.030 µs 作为本次工程复跑参照，门槛为绝对差大于 2 µs。以 IEEE 链独立解出的命令索引定位候选窗，在两侧原始 IQ 上对同一波形做互相关。每窗取 6,000 个样本，搜索半径 4,000 个样本，DC 阻断 1 kHz，相关峰至少 0.70。逐窗文件同时保留了双侧均解码槽的独立交叉核对。共同标记不足的轮次记不可判定。原始双协议间距单独对照 JC 布局的 400 µs 名义值。

采集与解码期间，以 SHA-256 核对中央实验目录的公共索引和既有的小型归档文件，归档后再次核验均一致。历史文件检查覆盖 16 MiB 及以下的非 IQ、非压缩文件。两个 Run ID 的原始数据、独立解码结果、逐窗诊断和历史校验清单已归档，均保留完整双侧 IQ。

3082 复现了 3076 量级的接收轴偏置，3083 的结果显示该偏置会随独立采集启动变化。触发或接收链中的具体成因仍待确定。正式 M1 应保留逐轮粗检，先用独立拟合和留出轮验证固定补偿，再采正式间距对照。M2 速率扫描前按总计划完成低速三组各 100/100 的资格检查。

[Run 3082](../../python/experiments/thesis_freeze_verify_20261204/run_3082/) · [Run 3083](../../python/experiments/thesis_freeze_verify_20261204/run_3083/) · [既有归档校验清单](../../python/experiments/thesis_freeze_verify_20261204/history_before.sha256)

---

## 8. 冻结后异常与变更规则

1. **射频布局、天线位置、衰减器、USB 接线或增益改变**时，按影响范围重做质量检查或独立 L1 校准，不得混用变更前的 $\Delta t_{\text{HW}}$。
2. **若确需修改固件或核心收发脚本**：保留全部已采轮次不动，生成新的冻结版本号与校验和表，并按变更影响范围补跑最小对照。
3. **离线报表与分析修订**：始终从已归档原始输入输出至新的分析目录，不覆盖既有结果。
