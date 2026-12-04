# 阶段①计划书：硕士实验收发联合开发

2026-12-04。本阶段交付一版可以进入实机短测的候选收发软件。正式固件和采集版本在阶段②实机验证通过后于阶段③冻结。实验批次、号段和 RF 条件见[总执行计划](master_thesis_experiment_execution_plan_20261204.md)，指标与工作域见[硕士大纲](master_thesis_outline_20261130.md)。功能 A 进入开发；B、E 仅保留研究思路。

## 1. 开发顺序与接口交接

| 顺序 | 负责侧及改动位置 | 交付给下一步 |
| --- | --- | --- |
| P1 配置与参考向量 | 主机配置、板端接口。核对 [UC1 配置生成器](../../python/control_match/uc1_config.py)、[板端接口](../reference/uc1_board_interface.md)和[冻结协议](../reference/unified_compact_protocol_proposal.md) | 版本化硕士测试配置、串口字段与拒绝原因表、正常及边界测试向量、按槽期望清单。此项先于板端和接收端各自实现 |
| P2 波形与调度 | 板端。扩展 [FreeRTOS 调度](../../app_FreeRTOS/app/bluebee_perf.c)与[次信道生成器](../../app_FreeRTOS/app/ble_exadv_secondary_gen.c) | M2 三组生成物、稀疏信标调度、逐槽回显、与 P1 对拍的实际结果 |
| P3 采集与解码 | 主机采集。在 P1 完成后可与 P2 并行。复用 [BLE 接收](../../python/exadv_rx/receive.py)、[IEEE 接收](../../python/zigbee_rx/control_receive.py)和[板端串口工具](../../python/control_match/uc1_board_send.py) | 可超时退出的双机编排、两路连续 IQ 或保留绝对索引的窗口、独立解码事件、设备自检和失败日志 |
| P4 分析与回放 | 主机分析。复用 [UC1 分析](../../python/control_match/uc1_analyze.py)和[本地时间引擎](../../python/control_match/control_engine.py) | L1/L2、吞吐、预算和首项定时任务计分，可从保存的输入独立重算 |
| P5 联调交付 | 双端。合并 P2–P4，核对[工程 SDK 同步说明](../../app_FreeRTOS/README.md) | 候选源码版本、SDK 源码一致性记录、阶段②运行清单及回归结果；由用户构建、上板验证 |

## 2. P1：一轮配置如何贯通双端

每份配置同时产出板端命令、接收与分析参数、计划任务和槽表。建议以现有 UC1 配置为底，新增独立硕士版本。沿用旧 UC1 九参数入口与历史 pure/exadv 的测试头语义。具体 CLI 名称在实现时连同帮助示例登记。[旧性能协议](../reference/legacy_performance_protocol.md)

- **任务与波形**：run_id、profile、发送结构、b/z、period_ms、任务首槽间隔 L、任务数、K 或预算、V/E 提前槽数、aux_offset_us、信标网格原点与间隔（含关闭值）。记录控制器选定的实际 K 及拒绝原因。硕士单行入口使用 16 个整数参数，生成前核查串口命令行长度。
- **采集与评分**：区组、开发/校准/先导/留出角色、RF 条件、采样率、BLE/IEEE 设备与主从绑定、参考点定义、校准版本、时间容差、观察窗口、IQ 留样方式及输出目录。配置和源数据记录版本或哈希。
- **调度对拍**：以新任务首槽确定 V/E；重发用同一绝对 V/E，重算相对当前 R 的毫秒字段，检查位宽与顺序。L=1 至少覆盖 K=1 合法和连续尝试相撞的非法情形。先完整展开槽表，再核对 1024 槽、600 s、命令与尝试上限、预算、末次尝试和保护窗。三组相同任务节奏共享同一验证向量。
- **文件隔离**：输入与输出均指向本轮目录，已有输出使用新的分析目录。软件合成测试用临时目录；阶段②实机短测才使用开发 Run ID。

## 3. P2：板端能力

**M2 波形。** 同一固定 IEEE 记录分别送入独立 BlueBee、BLE 承载 BlueBee、完整 JC。以 26 B IEEE 和 26 B BLE 为首个测试向量，比较实际生成字节、白化/映射输入、CRC、有效样本、尾填充和总提交。中间组的次信道净荷为 153 B，Manufacturer AD 长度字段 139（0x8B），BlueBee 区从净荷偏移 17 开始，位于 AD 内；该模式不含 BLE 应用记录，BLE 接收与分析链仅校验外层 CRC-24 与 `pdu_len == 153` 并显式跳过 `0xC1` 应用记录提取，避免将 BlueBee 映射字节误判为未知版本。完整 JC 在相同位置先放入 26 B BLE 命令。三组有效波形依次预期 1088、1440、1648 µs。两种 BLE 承载组检查 BLE 外层 CRC-24，三组均须从波形恢复同一 IEEE 记录并独立校验。保留与现有 JC/SC/LC、旧 pure/exadv 的回归向量。

**M2 速率。** 两个 BLE 承载组默认使用 300000 µs 主次偏移；30000 µs 是可选独立测试配置。primary 构建路径须按传入 `aux_offset_us` 显式编码 BLE 5.1 `AuxPtr` 的 `Offset Units` 位（`300 µs` 与 `30 µs` 单位解耦，不再按 `rf_mode` 写死），并核对主机配置、板端等待和日志中的实际取值；拒绝不可编码偏移或来不及发完的时隙。独立 BlueBee 固定 2410 MHz；双端合法 `period_ms` 下限预检须显式计入 DMA 保护窗（`BLUEBEE_PERF_DMA_MARGIN_US = 5000 µs`）及 FreeRTOS 定时粒度。使用同一板端计时源报告生成、调谐、提交及完成/超时，分开记录静默和 DMA 占用。复用已有有界轮询。

**M4 信标。** 命令首发和重发优先。固定槽网格上的信标与任一命令尝试重合时跳过，下一信标保持原节拍。建议单测用网格 4、8、12，命令占 7、8，预期只有 4、12 发信标。核对网格候选数、冲突跳过数、实际提交与失败数。无信标对照沿用同一命令表、K、V/E 和预算上限；核算全部信标成本并报告余量。M3 复用现有 LC 显式 K 和 C3 分片功能。

## 4. P3：采集状态与计时数据

1. 自检记录两机序列号、固件、USB 拓扑及可用磁盘。Ubuntu 现场用 lsusb -t 检查；其他环境记录本机可取得的控制器信息。时钟主机尾号 3348a6c3 开 CLKOUT，从机 2926a0c3 检测输入与锁定；依[校准记录](dual_hackrf_hw_sync_calibration_20261203.md)在启动采样后核实已选参考源。设备升级属于可选的台架变更。
2. 从机以 -H 启动，持续读取 stderr 并保存原文；确认等待触发后启动主机采集。以两路输出文件字节数均 `> 0`（或管道收到首个样本块）配合有界超时作为进入数据流的就绪判据（不依赖 stderr 1 s 速率行），确认就绪后再下发板端命令；采集总样本数 `-n` 须覆盖启动前导、计划轮长及尾段余量（如 `+3~5 s`），避免截断末槽。用假的子进程或录制日志覆盖就绪、超时、提前退出和一侧断流；异常时停止已启动的进程、保存本轮状态，避免遗留占用设备的进程。
3. 各侧记录未裁剪流中的整数样本索引、窗口首索引、实际采样率、标记和完整性状态，归一到同一计时口径。按 run、任务和尝试保留独立解码及 CRC，跨侧匹配后给出两侧均成功、仅一侧成功、均失败。首次或跨 K 次的联合解析与同尝试标记测量分别计数。
4. 预算以轮长、实际采样率、通道数、样本格式和临时副本预检。4 Msps 双路复数 int8 的 300 s 原始数据约 4.8 GB。登记计数可见性；单凭文件长度只核验样本数量。保存可复算 L1 的标记窗与校准轮、可重放 L2 历史的实录。

## 5. P4：冻结前必须算通的指标

| 输出 | 算法与小样本验收 |
| --- | --- |
| L1 两步校准 | 固定差值方向为 IEEE 接收机减 BLE 接收机，并在校准配置与输出中显式绑定 `ble_serial`、`ieee_serial` 与 `sign_convention = "ieee_minus_ble"` 防止角色互换时符号反转。两路对同一 2410 MHz RF 标记使用同一算法和相同去直流预处理（同一 `dc_block_hz`）估计通道差；单路同 IQ 双解码时沿用与正式 M1 一致的 `dc_block_hz` 与同步门限，以标记实测差减独立已知物理间距估计解码器偏置。锁定两项后在留出数据上分列原始间距、扣除偏置及名义间距后的残差和覆盖率。用已知样本偏移验证符号；JC 的 400/416/608 µs 数据不逐负载拟合自身偏置。SC 若需经验名义值，先导轮单独估计。 |
| L2 因果回放 | 支持零扰动、每侧相对共同轴的初相与频偏、训练后慢变斜率、单侧遮蔽和恢复。示例两侧 +50/−50 ppm 对应约 100 ppm 相对频差。评分器独占逆映射与留出标记；引擎只见本侧当前及历史输入。零扰动回放复现基线，缺参考仍保留在分母。阶段①验证参数生效，阶段⑤锁定分布、幅度、种子、遮蔽和评分窗。 |
| M2 有效速率 | 观察窗口预先定义，按唯一 IEEE 任务计数并分别输出条/s、IEEE 记录 B/s、应用净荷 bit/s。26 B 记录的第二项应为第一项的 26 倍；应用字段含义与字节数单列，若只定义为扩展字节且 z=0，该列为 0。模型上界与实测稳定点降幅分别计算。 |
| M4 功能 A 与策略 | 报告静默后首项可用命令数/计划数，波形成本含失败、重发及信标，成功数为零记 N/A。双侧一致性仅在业务预登记为条件时计入成功。截止期和软件完成事件的误差界缺失时保留 unknown。预设短例覆盖首项成功、超差拒绝、未解码和零成功。 |

## 6. 候选版本交付检查

- **配置一致性**：用相同输入逐项核对 Python 期望槽表和板端生成的槽、尝试、V/E、信标与预算，并记录首个差异字段。包含边界合法、超容量、超时长、超预算和不可编码偏移。
- **回归**：先运行仓库已有的 UC1 生成/接收、预算、串口和引擎用例，再针对新布局、触发异常与碰撞节拍补回归。可从仓库根目录用下列现有测试作起点。Ubuntu 使用 python3，Windows 已激活的 Python 环境使用 python。

  ```text
  python -m unittest discover -s python/control_match/tests -p "test_uc1*.py"
  python -m unittest discover -s python/perf_test/tests -p "test_uc1_start.py"
  ```
- **阶段②交接**：保存候选源码标识、SDK 源码校对结果、配置生成命令、每种新路径的一组短测配置、两侧启动顺序、异常退出行为、预期串口回显与分析输出位置。清单注明 M2 以 R0 或 R2_clean 的低速三组 100/100 作为先导资格检查；冻结条件后保留失败轮。M1 时间对照及 M3/M4 采用登记的 R1 或对应条件，同时报告成功匹配覆盖率。
- **进入阶段②的判据**：上述软件对拍、生成波形独立解析、异常处理及离线评分均有可复查输出，候选源码与 SDK 一致。由用户编译上板后执行短轮、最长窗口双收和固件身份核验，再决定阶段③版本冻结。

## 7. 首批实现接口

从仓库根目录生成测试向量。示例请求应保存为 UTF-8 JSON。运行号 3013 用于示例，实机使用前从实验索引核对占用状态。

```json
{"run_id": 3013, "mode": "carried", "tasks": 3, "period_ms": 50, "aux_offset_us": 30000}
```

```text
python -m python.control_match.thesis_config request.json --output manifest.json
python -m python.control_match.thesis_capture manifest.json --output capture-preview --dry-run
```

配置入口只创建新清单。清单包含 SHA-256、板端参考命令、逐槽参考记录、收发布局、采集样本数和分析参数。短偏移预检采用整数毫秒周期，静态下限计入 5 ms DMA 保护、每个突发 10 µs 尾填充、适用的突发间隔和 1 ms 调度粒度。发生调谐或实际调度迟到时依据实机回显判定。时隙周期为 L=1 且 K=1 时，默认 V、E 位于命令首槽之后 1、2 槽。需要其他业务时间窗时显式给出提前槽数。

P2 已接入 P1 生成的 16 参数串口命令。调度复用 FreeRTOS 发送任务，波形由 `b2z_thesis_build()` 生成。

```text
b2z_thesis_start? run_id period_ms tasks b z mode policy value profile L valid_slots execute_slots aux_offset_us beacon_start_slot beacon_interval_slots run_budget_us
```

- 模式值为 JC=1、SC=2、LC=3、独立 BlueBee=5、BLE 承载 BlueBee=6。profile 0 为 core，1 为 JC 稀疏任务。首任务从槽 10 开始，此后每 L 槽开始一项任务，整轮为 10+L×tasks 槽。AuxPtr 采用能精确容纳偏移的较小单位。
- policy 0 的 value 是显式 K，policy 1 的 value 是命令尝试的每任务波形上限。后者按一次尝试的波形成本向下取整得到 K。功能 A 的配对采用相同显式 K，并以相同的非零 run_budget_us 校验**含信标的整轮波形预算**。0 表示不设独立整轮上限。信标间隔为 0 时须将原点置 0。
- 预检错误码按失败字段保留。domain 为字段范围，layout 为记录布局，profile 和 beacon 为模式或信标组合，aux_offset 为偏移，slot_guard 为时隙保护，slot_capacity 与 duration 为轮规模，k、overlap 与 ve_offsets 为尝试或时间窗，run_budget 为含信标整轮预算，command_length 为串口行长。串口解析上限为 16 项。生成器按现有 190 字符有效行长预检，旧命令仍按各自参数数量校验。
- 双机采集预览输出完整参数数组。正式采集前按台架记录核对共参考及接线。独立采集入口在新目录保存 ci8、两端 stderr 与 capture.json。联调入口在两侧数据流就绪后启动串口发送。同时指明采样率和索引零点，供后续双链离线解码接入；ci8 字节数用于数量核验。纯 BlueBee 使用 IEEE 单收，其余按配置双收。


### P2 串口日志和实机确认

- 启动时的 `CONTROL_PLAN_START`、`THESIS_CONFIG` 和 `THESIS_PLAN` 可核对配置、计划尝试、信标碰撞及全部计划波形成本。若启用整轮上限，`THESIS_BUDGET` 以秒整数和亚秒微秒分列原始整数值。预算配对时两轮的任务和 K 使用同一配置。
- 结束时，`CONTROL_PLAN_ENTRY` 给出各任务的绝对 V/E，`THESIS_SLOT` 给出每槽类别和相对时间字段，`UC1_BURST` 给出各突发的生成、提交、完成、填充和 DMA 事件。独立 BlueBee 只记一项 IEEE 突发，BLE 承载 BlueBee 的 primary/secondary 可分别核对。
- `THESIS_STATS` 的 skipped 是计划活跃槽中未进入处理的数量（包括提前结束留下的槽）。信标提交按至少一个突发成功启动计，信标完成按全部突发的 DMA 完成计。submitted_air_us 是成功启动的 DMA 波形有效长度之和，包含部分失败尝试已经提交的突发。
- 软件对拍覆盖纯 BlueBee、BLE 承载 BlueBee、JC、SC、LC 和稀疏信标，并覆盖短偏移、容量、冲突及预算拒绝。阶段②由用户构建和上板，再测实际调谐时间、保护窗及最长窗口。


### P3 自检与串联入口

在仓库根目录使用当前 Python 环境。只验证接收机、设备绑定和时钟时用 preflight。板端已烧录 P2 候选固件并确认 Run ID 后使用 record。Ubuntu 的串口示例为 /dev/ttyUSB1。Windows 11 在 RadioConda 环境使用实际 COM 端口，并确认 HackRF 工具和 pyserial 可用。

```text
python -m python.control_match.thesis_run preflight manifest.json --output check-dir
python -m python.control_match.thesis_run record manifest.json --output run-dir --port /dev/ttyUSB1
python -m python.control_match.thesis_run decode run-dir/manifest.json --raw run-dir/raw --output replay-dir
```

自检将设备序列号、固件、磁盘和可取得的 USB 拓扑写入 preflight.json。双收启用时钟主机的 CLKOUT，通过从机 CLKIN 或旧固件寄存器核验信号，再完成只收探针并核验 MS0/MS4 选择了 PLL B。从机进入等待触发后启动主机，两路收到 IQ 后才下发同一清单中的串口命令。旧固件无需为了自检升级。电缆、采样率和接收配置的变化仍按 M1 校准要求处理。

record 将串口原文、实际计划对拍、原始 IQ 和独立解码结果写入同一新目录。采集或串口出现异常时保留已生成文件。decode 使用保留的原始 IQ，核验清单哈希、样本格式、起始索引和长度后，以两端原有标准解码器独立重算。中间组 BLE 只计 CRC-24 有效且长度匹配的承载候选，IEEE 侧独立检查 FCS 和 UC1；链路观察母集按计划槽，四象限仅用于两侧都有业务记录的模式。observations.json 保留首发、计划 K 次内及同一次尝试的结果，以及两端各自的标记索引，供 L1/L2 使用。

### P4 分析入口与输入合同

以下入口读 P3 的完整轮次目录。规格文件使用 JSON，内含的相对路径从规格文件所在目录解析。每次分析使用新输出目录，生成 `summary.json` 和相应逐轮、逐事件 CSV。保留规格文件和输入哈希。

```text
python -m python.control_match.thesis_analysis l1-calibrate l1-fit.json --output l1-fit
python -m python.control_match.thesis_analysis l1-score l1-score.json --output l1-score
python -m python.control_match.thesis_analysis l2 l2-replay.json --output l2-replay
python -m python.control_match.thesis_analysis m2 m2-rate.json --output m2-rate
python -m python.control_match.thesis_analysis m4 m4-pairs.json --output m4-pairs
```

**L1 校准。** `hardware` 列出 `run` 与独立选取的 `windows`，每个窗为两端共享采样索引上的半开区间。窗口内容是两端都能观测的同一 RF 标记。单独填写 `correlation` 中的 `dc_block_hz`、`search_radius_samples`、`min_correlation`。 `decoder` 列出 JC 校准 `run`、供两条解码链共用的 `source_side`、预选 `slots`、`known_marker_spacing_us` 和 `known_spacing_evidence`。已知间距由独立向量或波形字节参考给出。可用 `hardware_holdout` 和 `decoder_holdout` 提供同格式的独立留出轮。每个分量以轮中位数的中位数校准。留出残差分布是经验测量结果。

**L1 评分。** `calibration` 指向 `l1-fit/summary.json`，`runs` 列出 JC、SC 正式轮。可额外指定 `sc_pilot_runs`，为相同负载和时序的 SC 正式轮提供独立先导名义值。输出同时给出原始间距、扣除校准偏置后的间距、相对各模式名义值的残差，以及任务和活跃槽覆盖率。绝对残差分布和带符号偏置分别报告。

**L2 因果回放。** 规格指定 `run`、`calibration`、`seed`、`clocks` 和 `policy`。每侧 `ble/ieee` 可设置 `initial_offset_us`（定值或均匀分布二端点）、`initial_ppm`、`ramp_s`、`delta_ppm`、`mask_windows_s`，时窗以采集开始为原点。遮蔽只改变模型可见的更新时间事件，已解析的命令仍保留用于观察准入。周期性样本进度按 100 ms 推进；同一个可用时间戳的整批命令用该批更新前的时钟模型判断。可用 `held_out_slots` 显式保留探测点。 `policy` 包含 `mode`（local、strict、immediate）、`side_tolerance_us`（两侧分别设置）、`local_margin_us`、`drift_bound_ppm` 和可选 `candidate_min_interval_ms`（默认 600 ms，避免密集信标使八点拟合候选始终达不到所需跨度）。可给出 `required_sides`，仅在双侧均为业务必需时登记 `cross_tolerance_us`。评分采用目标时刻 E 的留出 RF 标记，或独立提供的 `target_truth_samples` 与 `target_truth_source`。缺参考保留在分母。strict 模式保留外部参考界未知的拒绝，local 模式评价本侧参考质量。

**M2 有效速率。** 规格登记 `minimum_parse_fraction`、`minimum_blocks`（默认 3）和 `runs`。每轮填写 `run`、`role`（scan 或 confirmation）、预定 `window_samples`（IEEE 样本索引、左闭右开）和同窗的 `planned_task_ids`。如果已观察到 USB 溢出或采集异常，填写 `capture_issue`。程序按唯一成功任务统计条/s、IEEE 记录 B/s 与扩展应用净荷 bit/s。正式稳定点采用全部独立确认轮均达标的最高计划速率，并用总有效命令数除以总观察时长。30 ms 与 300 ms 分列，各自与独立 BlueBee 基线比较。每轮保留模型上界、实际提交成本及 DMA 异常。

**M4 功能 A。** 规格指定 `calibration`、`minimum_idle_ms`、冻结的 local `policy`、`required_sides`、可选 `cross_tolerance_us`，以及 `pairs` 中各区组的 `without` 和 `with` 轮。可通过每对中的 `target_references` 为对应轮指定含独立目标参考的 JSON。程序保持实录时钟坐标，采用与 L2 相同的因果门控；按命令尝试间静默判定首项，信标占槽不打断该定义。输出逐区组首项及全部定时任务的结果、超差放行与缺真值，以及按全部提交波形计算的每成功任务成本。部分失败已经提交的突发也计入成本。零成功在 JSON 中为 null，论文表记 N/A。截止期仍根据外部映射条件单独审计。

## 8. 阶段②实机短测交接清单（P5 交付记录）

### 8.1 候选源码与 SDK 一致性

- **源码基线**：`main` 分支 `21c731d` 叠加阶段①全部 P1–P5 改动（提交本次工作树后以对应 commit 作为阶段②候选版本标识，阶段③冻结时再登记实际烧录镜像 SHA-256）。
- **SDK 源码校对（5/5 逐字节一致）**：以下 5 个板端改动文件在 `app_FreeRTOS/app/` 与 `hdl/projects/antsdre310/antsdre310.sdk/app/src/app/` 间已完成逐字节比对（SHA-256 前 16 位）：
  - `ble_exadv_secondary_gen.c`：`314024f2216f686d`
  - `ble_exadv_secondary_gen.h`：`2ed60d0bad1b5e89`
  - `bluebee_perf.c`：`a8e30fc0c4b9db68`
  - `bluebee_perf.h`：`a86b2900218c959f`
  - `command.c`：`5e868b7bbaf635ba`
- **ARM 交叉编译语法核验**：使用 `arm-none-eabi-gcc -fsyntax-only -Wall -Wextra` 对 `ble_exadv_secondary_gen.c`、`bluebee_perf.c`、`command.c`（默认 `B2Z_N3_TRACE_ENABLED=1`，引入 SDK `app/src` 与 `standalone_ps7_cortexa9_0` / `FreeRTOS` 头文件）检查均为 **0 error**。由用户在 Xilinx SDK / Vitis 中构建 ELF 并烧录上板。

### 8.2 软件回归结果（213/213 全通过）

从仓库根目录执行以下 4 组命令（Ubuntu 用 `python3`，Windows 11 RadioConda 环境用 `python`）：

```text
python3 -m unittest discover -s python/control_match/tests -p "test_*.py"
python3 -m unittest discover -s python/exadv_rx/tests -p "test_*.py"
python3 -m unittest python.zigbee_rx.tests.test_zigbee_receiver
python3 -m unittest python.perf_test.tests.test_uc1_start \
  python.perf_test.tests.test_uc1_generator \
  python.perf_test.tests.test_capacity_schedule \
  python.perf_test.tests.test_compact_generator \
  python.perf_test.tests.test_b2z_control_generator \
  python.perf_test.tests.test_n3_dma_observer \
  python.perf_test.tests.test_bluebee_perf_protocol \
  python.perf_test.tests.test_thesis_decode
```

- `python/control_match/tests`：**146/146 OK**（覆盖旧 UC1/N5/控制引擎 + 新增 `test_thesis_config`、`test_thesis_capture`、`test_thesis_run`、`test_thesis_analysis`）
- `python/exadv_rx/tests`：**18/18 OK**
- `python.zigbee_rx.tests.test_zigbee_receiver`：**10/10 OK**
- `python/perf_test/tests`：**39/39 OK**（含 `b2z_thesis_configure` / `b2z_thesis_build` C/Python 逐项对拍、`test_capacity_schedule` 与真实双链离线解码闭环 `test_thesis_decode`）

### 8.3 每种新路径的阶段②短测配置

开发短测优先占用总计划预留的 `3013–3017` 与 `3071–3076`（避开 M1 正式 SC 预留号 `3018–3020`），所有 `stage` 保持默认 `"development"`。

| 路径 | Run ID | RF 条件 | 请求 JSON 关键参数（其余取默认值） | 预期串口命令（`b2z_thesis_start?`） | 预期关键计划指标 |
| --- | --- | --- | --- | --- | --- |
| 独立 BlueBee | 3013 | R0 | `mode="pure", tasks=6, period_ms=500` | `3013 500 6 0 0 5 0 1 0 6 5 6 0 0 0 0` | 46 槽 / 23 s，6 尝试，单收 ~264 MB，成本 1088 µs/次，总 6528 µs |
| BLE 承载 300 ms | 3014 | R0 | `mode="carried", tasks=6, period_ms=500, aux_offset_us=300000` | `3014 500 6 0 0 6 0 1 0 6 5 6 300000 0 0 0` | 46 槽 / 23 s，6 尝试，双收 ~528 MB，成本 1440 µs/次，总 8640 µs |
| BLE 承载 30 ms | 3015 | R0 | `mode="carried", tasks=6, period_ms=50, task_spacing_slots=1, aux_offset_us=30000` | `3015 50 6 0 0 6 0 1 0 1 1 2 30000 0 0 0` | 16 槽 / 0.8 s，6 尝试，双收 ~173 MB，成本 1440 µs/次，总 8640 µs |
| 完整 JC 300 ms | 3016 | R0 | `mode="JC", tasks=6, period_ms=500, aux_offset_us=300000` | `3016 500 6 0 0 1 0 1 0 6 5 6 300000 0 0 0` | 46 槽 / 23 s，6 尝试，双收 ~528 MB，成本 1648 µs/次，总 9888 µs |
| 完整 JC 30 ms | 3017 | R0 | `mode="JC", tasks=6, period_ms=50, task_spacing_slots=1, aux_offset_us=30000` | `3017 50 6 0 0 1 0 1 0 1 1 2 30000 0 0 0` | 16 槽 / 0.8 s，6 尝试，双收 ~173 MB，成本 1648 µs/次，总 9888 µs |
| SC 分别发送 | 3071 | R1 | `mode="SC", tasks=6, period_ms=500, aux_offset_us=300000` | `3071 500 6 0 0 2 0 1 0 6 5 6 300000 0 0 0` | 46 槽 / 23 s，6 尝试，双收 ~528 MB，成本 1648 µs/次，总 9888 µs |
| LC 未分片 | 3072 | R1 | `mode="LC", tasks=6, period_ms=500, ble_extra=0, value=2` | `3072 500 6 0 0 3 0 2 0 6 5 6 0 0 0 0` | 46 槽 / 23 s，12 尝试，双收 ~528 MB，成本 1456 µs/次，总 17472 µs |
| LC 需分片 | 3073 | R1 | `mode="LC", tasks=6, period_ms=500, ble_extra=2, value=2` | `3073 500 6 2 0 3 0 2 0 6 5 6 0 0 0 0` | 46 槽 / 23 s，12 尝试，双收 ~528 MB，成本 2152 µs/次，总 25824 µs |
| M4 稀疏无信标 | 3074 | R1 | `mode="JC", profile="sparse", tasks=4, period_ms=500, value=2, task_spacing_slots=24, valid_slots=4, execute_slots=6, run_budget_us=100000` | `3074 500 4 0 0 1 0 2 1 24 4 6 300000 0 0 100000` | 106 槽 / 53 s，8 尝试 + 0 信标，双收 ~1.01 GB，总 13184 µs |
| M4 稀疏固定信标 | 3075 | R1 | 同 3074，增设 `beacon_start_slot=2, beacon_interval_slots=8` | `3075 500 4 0 0 1 0 2 1 24 4 6 300000 2 8 100000` | 106 槽 / 53 s，8 尝试 + 9 信标（候选 13，碰撞跳过 4），总 28016 µs，余量 71984 µs |
| 最长窗口压力 | 3076 | R1 | `mode="JC", profile="sparse", tasks=16, period_ms=500, value=2, task_spacing_slots=60, valid_slots=4, execute_slots=6, beacon_start_slot=2, beacon_interval_slots=12, run_budget_us=300000` | `3076 500 16 0 0 1 0 2 1 60 4 6 300000 2 12 300000` | 970 槽 / 485 s，32 尝试 + 81 信标，双收 ~7.92 GB，总 186224 µs，余量 113776 µs |

### 8.4 运行流程、预期回显与口径备忘

1. **标准执行序列**（每轮新建独立输出目录，例如 `python/experiments/thesis_dev/run_<id>`）：
   ```text
   python3 -m python.control_match.thesis_config req_<id>.json --output manifest_<id>.json
   python3 -m python.control_match.thesis_run preflight manifest_<id>.json --output preflight_<id>
   python3 -m python.control_match.thesis_run record manifest_<id>.json --output run_<id> --port /dev/ttyUSB1
   ```
2. **双机启动顺序与异常退出**：
   - 双收模式由 `thesis_preflight` 先开主机（`...3348a6c3`）CLKOUT、验证从机（`...2926a0c3`）CLKIN 与 Si5351C PLL B 锁定并在只收探针后确认 `MS0/MS4` 选择 `PLL src B`；
   - `thesis_capture` 先启动从机 `-H`，解析其 stderr 出现 `Waiting for trigger...` 后再启动主机，等待两路 `.ci8` 均写出首批字节后才把剩余 lead 时间交接给 `uc1_board_send` 发送串口命令；
   - 任一侧采集超时、提前退出或断流时自动终止全部 `hackrf_transfer` 子进程并向板端发 `bluebee_perf_stop?`；板端返回 `THESIS_ERROR` 或串口异常时立即中止双机采集，保留已落盘日志与 `capture.json` / `preflight.json`。
3. **预期串口回显与输出目录**：
   - 启动段应见 `CONTROL_PLAN_START state=armed`、`THESIS_CONFIG schema=1`、`THESIS_PLAN`（启用整轮预算时含 `THESIS_BUDGET`）；
   - 结束段应见 `CONTROL_PLAN_STATS final=1 state=complete`、`CONTROL_PLAN_ENTRY`、全部 `THESIS_SLOT` 与 `UC1_BURST`、`THESIS_STATS final=1`、`UC1_COST_STATS` 及 `CONTROL_TIME_END`（LC 为 `COMPACT_TIME_END`）；
   - `run_<id>/` 目录固定产出：`manifest.json`、`preflight.json`、`raw/{ieee.ci8,ble.ci8,*.stderr.log,capture.json}`、`board.board.log`、`board.json`、`decode/{ieee/,ble/,observations.json}`；分析入口 `thesis_analysis` 的 `l1-calibrate`/`l1-score`/`l2`/`m2`/`m4` 输出写入独立的新分析目录（内含 `summary.json` 与逐轮/逐事件 CSV）。
4. **实机口径与监测边界**：
   - `capture.json` 显式记录 `usb_drop_counter: "unavailable_file_length_checks_sample_count_only"`，单凭文件长度只核验样本数量；阶段②最长窗口（如 Run 3076）前须核对磁盘剩余空间与 `lsusb -t` USB 控制器分离。
   - `thesis_run.py` 已按计划槽数自动放宽串口转储超时余量（`max(300.0, 0.5 * planned_slots + 120.0)` s），覆盖默认 `B2Z_N3_TRACE_ENABLED=1` 下近 1024 槽的完整 UART 输出。
   - `bluebee_perf.c` 中的 `B2Z_AUXPTR_WINDOW_US = 300u` 在 `aux_offset_us = 30000 µs`（BLE 30 µs 单位）短测下仍表示 300 µs 软件 DMA 保护窗（而非 BLE 30 µs 空口窗），实际主次间隔以 `aux_delta_us` 与双收 IQ 实测为准。
   - **RF 条件与先导资格**：正式 M2 速率扫描采用高信噪比近无损条件（`R0` 有线或 `R2_clean` 短距低衰减无线），以低速三组 100/100 作为先导资格检查，冻结条件后保留全部正式轮；M1 无线间距检验、M3 及 M4 采用登记的 `R1`（或对应无线条件），并同时报告成功匹配覆盖率与计划任务分母。
   - **进入阶段③冻结判据**：用户编译并烧录候选固件后，完成上述新路径短测与一轮代表性长窗口双收，用新采集数据实际跑通 L1 残差、M2 goodput 与 M4 首项任务评分各至少一例，且核对固件启动回显、镜像 SHA-256 与清单无误后，进入阶段③冻结。
