# 硕士论文实验记录与结果溯源

供答辩、数据复核和论文修订使用。按正文表格查找采集轮次、分析输入和结果文件。表号随排版调整时，以括号内的 LaTeX 标签为准。原始配置、两侧解析和板端统计见[实验归档](../../python/experiments/README.md)和[逐轮索引](../../python/experiments/index.md)。

## 第三、四章的原型与无线对照

| 正文内容 | Run 与统计范围 | 核验入口 |
| --- | --- | --- |
| 原型初验与本地时间参考 | 2701–2718。2704、2707、2718 用于同 IQ 位置核验，2715–2717 用于本地参考分析 | [初验复核](../results/uc1_p2_2701_2718_review_20261120.md) |
| 表 3-5（`tab:c3-faults`） | 2714 的 7 项分片流检查与 2715 的 3 项时间处理流故障注入检查 | [冻结结果](../results/uc1_p5_frozen_results_20261124.md) |
| 无线先导及表 4-3（`tab:p4-main`） | 2719–2730 选取无线条件。2731–2766 为三个独立区组，共 36 轮、3,600 项任务 | [先导条件](../results/uc1_p3_r1_freeze_20261123.md) · [按条件汇总](../../python/experiments/p5_freeze_20261124/p5_p4_cells.csv) · [逐轮明细](../../python/experiments/p5_freeze_20261124/p5_p4_runs.csv) · [区组配对](../../python/experiments/p5_freeze_20261124/p5_p4_paired_blocks.csv) |
| 主实验长记录的跨尝试恢复 | LC-X 复用主实验接收轨迹及原提交波形总量 | [离线恢复报告与数据](../../python/experiments/itca_revision_20261201_lcx/lcx_report.md) |
| 表 4-4（`tab:ch3-diag`） | B 点 6 ms 预算，2801–2809 共 900 项任务，含 2410 MHz 同载频诊断。2800、2810 各为 10 项连通性检查，不计入分母 | [九轮诊断与五种处理结果](../../python/experiments/itca_revision_20261201_ch3_diag/ch3_diag_report.md) · [逐任务记录](../../python/experiments/itca_revision_20261201_ch3_diag/ch3_diag_tasks.csv) |

## 第三、四章的共参考间距与 BLE 接入代价

实验条件和完整批次划分见 [M1 与 M2 统一实验报告](phase4_m1_m2_results_20261208.md)。

| 正文内容 | Run 与用途 | 核验入口 |
| --- | --- | --- |
| M1 两步校准及独立留出 | 3085 拟合接收通道与解码标记偏置，3003 独立检验。3002 估计 SC 的名义间距 | [两步校准输出](../../python/experiments/phase4_m1_20261207/l1_fit/summary.json) |
| 表 3-6（`tab:uc1-l1`）与表 4-5（`tab:ch4-jc-sc-gap`） | JC 的 A 点为 3004、3008、3012，C 点为 3005、3009、3010，B 点为 3006、3007、3011。SC 的 A 点为 3018–3020 | [逐轮间距、残差与覆盖率](../../python/experiments/phase4_m1_20261207/l1_score/runs.csv) · [逐尝试记录](../../python/experiments/phase4_m1_20261207/l1_score/rows.csv) |
| 表 4-6（`tab:integration-model`） | 相同低速节奏下对照 [3141](../../python/experiments/phase4_m2_hi_sir_20261208/run_3141/)、[3142](../../python/experiments/phase4_m2_hi_sir_20261208/run_3142/)、[3143](../../python/experiments/phase4_m2_hi_sir_20261208/run_3143/) | 各轮的 `board.board.log` 和 `run_result.json`，核对提交波形与板端生成开销 |
| 表 4-7（`tab:integration-measured`） | 16 dB 发射衰减、馈线直连。3144–3155 扫描，3156–3170 分三个区组独立确认 | [逐轮吞吐与调度结果](../../python/experiments/phase4_m2_hi_sir_20261208/analysis_m2_final/runs.csv) |

## 第三、五章的固定时间信标与受控回放

[固定信标与 L2 回放报告](phase4_m4_l2_results_20261208.md)汇总实验条件、信标开销和准入结果。[M4 配置](../../python/experiments/phase4_m4_20261208/m4_specs/)和 [L2 配置](../../python/experiments/phase4_m4_20261208/l2_specs/)分别对应[实机逐任务评分](../../python/experiments/phase4_m4_20261208/analysis_m4/)与[回放逐任务评分](../../python/experiments/phase4_m4_20261208/analysis_l2/)。

| 正文内容 | Run 与统计范围 | 核验入口 |
| --- | --- | --- |
| 信标先导与独立留出 | 3174 拟合现场偏置，3052 独立检验。3053–3056 先导选型，3057–3062 为三个留出区组。无信标轮为 3057、3060、3061，B4 轮为 3058、3059、3062 | [现场校准](../../python/experiments/phase4_m4_20261208/l1_fit/summary.json) · [留出对照](../../python/experiments/phase4_m4_20261208/m4_confirmatory_summary.csv) |
| 单侧容差敏感性 | 对同一批 B4 实录事后扫描，保留原三区组 | [分析说明](m4_tolerance_sensitivity_20261210.md) · [逐档结果](m4_tolerance_sensitivity_20261210.tsv) |
| 表 5-3（`tab:ch5-m4-ablation`） | 信标更新与超时规则的事后消融复用 3057–3062 的解码事件。B4 实录用于主分析，真实无信标轮用于交叉检查 | [消融报告](m4_beacon_ablation_20261217.md) · [分组、逐任务、轨迹和时序诊断](../../python/experiments/m4_beacon_ablation_20261217/) · [回放脚本](../../python/control_match/m4_beacon_ablation.py) |
| 表 5-5（`tab:ch5-l2-matrix`） | 归档 30 份回放，正文选取 27 份。B4 三轮各取 8 种配置（L2-0 至 L2-4，其中 L2-3 含四档容差），另对 3004、3008、3012 各做一次密集命令零扰动回放 | [L2 回放报告](../../python/experiments/phase4_m4_20261208/l2_replay_report.md) |
| 表 5-6（`tab:ch5-l2-masking`）与第三章状态轨迹 | 单侧遮蔽下的 BLE 结果用三轮 L2-2 逐任务记录，按 IEEE 侧所选尝试的阶段分组。计算误差分布时剔除本侧缺预测或参考的空值，任务分类保留缺失项 | [分段误差、准入数与更新年龄](../../python/experiments/phase4_m4_20261208/l2_phase_summary.csv) · [状态转换与训练槽](../../python/experiments/phase4_m4_20261208/l2_state_transitions.csv) |

## 归档与复用约定

- 主确认性实验原始记录归档至提交 `82d56a5`。会议初稿基线标签为 `conf-itca-202611`，返修预留 2800–2999，硕士新增采集从 3001 起。依逐轮配置核对负载、调度和接收条件。
- 同一实录上的多次评分、消融和回放沿用原采集区组。表 5-3 的事后消融与表 5-5 的预登记回放分开统计，不增加独立区组。
- 复核时将本次分析结果写入独立输出目录，保留冻结记录。具体规则见[项目指引](../../AGENTS.md)。
