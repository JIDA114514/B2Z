# 文档导航

更新于 2026-12-17。历史 `YYYYMMDD_run*` 逐轮记录见[实验索引](../python/experiments/index.md)；Run 3001+ 硕士独立批次目录（`thesis_*` / `phase4_*`）见[实验归档说明](../python/experiments/README.md#硕士实验批次run-3001)与下方硕士阶段汇总报告。

## 硕士研究

- [实验记录与结果溯源](thesis/experiment_evidence_index.md)按正文表格列出采集轮次、汇总文件与复用规则，供答辩和结果复核使用。
- **论文大纲与总路线**：[硕士论文大纲](thesis/master_thesis_outline_20261130.md)（章节结构与研究范围） · [硕士实验执行计划](thesis/master_thesis_experiment_execution_plan_20261204.md)（阶段①–④顺序与验收标准）。
- **阶段①–③开发与冻结**：[阶段①联合开发计划书](thesis/phase1_joint_development_plan_20261204.md)（配置/波形/双机触发与 L1/L2/M2/M4 接口） · [阶段②实机冒烟与跨启动偏置复测报告](thesis/phase2_hardware_smoke_report_20261204.md)（`3013–3017`、`3071–3081`） · [阶段③收发基线冻结清单](thesis/phase3_transceiver_freeze_20261204.md)（固件/主机 SHA-256 与干净会话 `3082–3083` 复跑）。
- **阶段④ M1 与 M2 方案及定稿结果**：[M1 与 M2 执行方案](thesis/phase4_m1_m2_execution_plan_20261207.md) · [**阶段④ M1 与 M2 统一实验报告**](thesis/phase4_m1_m2_results_20261208.md)（汇总论文可引用的 L1 时间间距、BLE 接入代价、16 dB 受控吞吐及阶段④ M1/M2 全部实际采集轮次的 Run 索引）。
- **阶段④/⑤ M4 与 L2 方案及定稿结果**：[M4 与 L2 执行方案](thesis/phase4_m4_l2_execution_plan_20261208.md) · [**阶段④/⑤ M4 固定时间信标与 L2 回放结果**](thesis/phase4_m4_l2_results_20261208.md)（汇总无线 `R1_m4` 重校、先导 B4 冻结、三区组 500/150 µs 对照、单位成功成本及 30 份 L2 受控扰动回放结果）。
- **第 5.4.2–5.4.3 节事后分析**：[信标更新与超时规则消融](thesis/m4_beacon_ablation_20261217.md) · [逐组结果](../python/experiments/m4_beacon_ablation_20261217/summary.csv) · [单侧容差敏感性](thesis/m4_tolerance_sensitivity_20261210.md)。均复用原三区组。
- **台架校准记录**：[双 HackRF 共时钟与 P28 硬件触发对齐校准](thesis/dual_hackrf_hw_sync_calibration_20261203.md)（2026-12-03，2480 MHz、4 Msps 双收五轮中位偏置的轮间峰峰值为 0.196 µs）。
- **实验与代码约束**见[项目指引](../AGENTS.md)。引用既有实验或前作时，从下方会议冻结证据和历史实验查证。
- **分支、工作树和 Run ID 分工**见[工作流隔离记录](paper/master_thesis_and_repo_organization_plan_20261130.md)。

## ITCA 会议稿与冻结证据

会议基线为 `conf-itca-202611`（`124694a`）。返修在相邻工作树 `B2Z-conf-maint` 的 `maint/conf-uc1` 分支进行。以下入口沿用基线中的证据路径。

| 查阅内容 | 入口 |
| --- | --- |
| 会议稿与研究范围 | [英文稿、中文伴生稿与编译说明](../paper/README.md) · [会议研究计划](paper/current_research_plan.md) |
| 协议与板端接口 | [UC1/C3 设计基准](reference/unified_compact_protocol_proposal.md) · [板端接口](reference/uc1_board_interface.md)。板端、接收与分析已完成 P2 实机初验，后续证据见下列结果 |
| P2 初验，2701–2718 | [UC1 实验计划](plans/uc1_paper_experiment_plan.md) · [执行手册](plans/uc1_execution_manual.md) · [初验复核](results/uc1_p2_2701_2718_review_20261120.md) |
| P3 条件先导与 P4 对照，2719–2766 | [P2 后实验计划](plans/uc1_post_p2_experiment_plan.md) · [操作手册](plans/uc1_post_p2_operation_guide.md) · [P3 无线条件冻结](results/uc1_p3_r1_freeze_20261123.md) |
| P5 汇总与审计 | [冻结结果总表](results/uc1_p5_frozen_results_20261124.md) · [汇总 CSV/JSON](../python/experiments/p5_freeze_20261124/) · [审计建议](results/uc1_p5_audit_recommendations_20261124.md) |
| 查新与前作 | [前作全文对照与贡献表](paper/prior_work_fulltext_comparison_20261124.md) · [查新报告审查](paper/novelty_ab_claims_review_20261118.md)与[原始查新报告](paper/novelty_search_ab_claims_20261117.md)配套阅读 |

P4 的两个双侧 IQ 留样位于主工作树的 [Run 2740](../python/experiments/20261123_run2740/) 和 [Run 2742](../python/experiments/20261123_run2742/) 下。原始 IQ 由 Git 忽略，冻结标签保存已提交的稿件、方案、日志和结构化结果。P2 留样取舍见[P2 IQ 清理记录](results/uc1_p2_iq_cleanup_20261120.md)。

## 历史实验

各阶段方案保留制定时的命令和验收约束。方案中的待办按原阶段理解，当前任务以硕士论文大纲为准。

| 入口 | 阶段记录与证据 |
| --- | --- |
| [N1 跨信道双端](plans/n1_cross_channel_experiment_plan.md) | 2001–2003 已有跟随和双端任务解析；跟随覆盖不等于全槽成功 |
| [N2 分别发送对照](plans/n2_separate_transmission_experiment_plan.md) | 已有三组配对记录；减少发送操作、有效波形预算不变。见 [证据审查](paper/novelty_ab_claims_review_20261118.md) |
| [N3 时间参考](plans/n3_time_reference_experiment_plan.md) | 已有固定频点相对预测记录，Run 2204 缺同期 IEEE 数据 |
| [N4 容量](plans/n4_capacity_experiment_plan.md) / [公平对照](plans/n4_fair_comparison_plan.md) | 已有[容量与两层对照首轮结果](results/n4_two_layer_results.md)，同预算上限重发另见 UC1 P4 |
| [N5 机制](plans/n5_mechanism_experiment_plan.md) / [独立重复](plans/n5_independent_repeat_experiment_plan.md) | [2509–2517 结果](results/n5_independent_repeat_results.md)已形成机制覆盖；不再因已记录操作偏差补采该组 |
| [N5 任务规则消融](plans/n5_task_rule_ablation_execution_plan.md) | [首轮回放结果](results/n5_task_rule_ablation_results.md)已完成，含合成测试，不能当作新物理重复 |
| [N5 均一 K](plans/n5_uniform_k_experiment_plan.md) | [2518–2520 试采](results/n5_uniform_k_pilot_results.md)分别测试 K=5/3/1，各一轮，可作为重发挽回任务的先导证据 |

补充结果见 [1201–1203 时间字段](results/sync_1201_1203_review.md)和 [1703–1705 相对时间保持](results/holdover_1703_1705_review.md)。

早期方案见 [N1–N5 总路线](archive/next_stage_plan.md)、[N3 前重复手册](archive/pre_n3_repetition_manual.md)、[功能路线](archive/control_sync_function_plan.md)、[多任务初验](archive/multi_task_control_experiment_plan.md)、[1801 连续更新时间与任务](archive/integrated_sync_control_experiment_plan.md)和[早期独立时间保持](archive/independent_sync_holdover_experiment_plan.md)。

## 技术参考

- [旧性能协议与支撑实验](reference/legacy_performance_protocol.md)记录 pure/exadv 命令、板端测试语义和可选扫描。
- [v1 包格式](reference/control_sync_packet_v1_draft.md)、[接收架构评估](reference/receiver_architecture_review.md)和[早期负载调研](paper/sync_control_payload_research.md)用于追溯旧实现。
- [BLE 5.1 规范](BLE_Core_v5.1.pdf)供核对标准字段和时序。

## 目录分工

| 目录 | 内容 |
| --- | --- |
| `thesis/` | 硕士论文大纲、新增实验方案和结果汇总 |
| `paper/` | 会议研究计划、前作对照、稿件审阅与工作流隔离记录 |
| `plans/` | N1–N5 与 UC1 的实验设计、操作手册和验收约束 |
| `results/` | 既有实验汇总、冻结结果和审计记录 |
| `reference/` | 协议基准、板端接口和技术资料 |
| `archive/` | 早期研究路线和操作手册 |

## 维护约定

- 硕士研究优先级随大纲更新。新增实验汇总引用实际 Run 目录，原始配置、日志和预登记内容按原版本保留。
- 对冻结结果的复核输出写入本次分析目录。更正时另存带来源的报告，并保留原始证据。
- 文档使用相对链接，保留既有证据路径。`doc/` 根目录的两个历史入口用于兼容旧报告和元数据中的引用。
