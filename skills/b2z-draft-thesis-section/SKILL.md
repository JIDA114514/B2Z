---
name: b2z-draft-thesis-section
description: 扩写或修订 B2Z 硕士论文的指定章节。用于对齐硕士论文大纲、追溯协议与实验事实并在现有 ThesisUESTC 工程中编写 LaTeX。
---

# 扩写硕士论文章节

1. 从仓库根目录读取 `AGENTS.md`、[硕士论文大纲](../../doc/thesis/master_thesis_outline_20261130.md)和[工程说明](../../thesis/README.md)。确认节的任务、与前后章的分工、拟回答的问题及编辑范围。读取现有正文和导言区，保留作者已有术语与写作结构。
2. 写前逐项确认事实出处。包格式和字段语义查 [UC1 设计基准](../../doc/reference/unified_compact_protocol_proposal.md)。纯 BlueBee 与单侧接入/吞吐对照查[旧性能协议](../../doc/reference/legacy_performance_protocol.md)。实测与离线回放值从 [P5 冻结结果](../../doc/results/uc1_p5_frozen_results_20261124.md)、[原批次分片回放](../../python/experiments/itca_revision_20261201_lcx/lcx_report.md)、[返修九轮诊断](../../python/experiments/itca_revision_20261201_ch3_diag/ch3_diag_report.md)或相应新增实验回查到表和分母。前作差异与创新边界联查[证据分级对照](../../doc/paper/prior_work_fulltext_comparison_20261124.md)与[查新审查](../../doc/paper/novelty_ab_claims_review_20261118.md)。写双机校准、JC/SC 起点间距、BLE 接入代价或受控吞吐时，从[阶段④ M1/M2 统一实验报告](../../doc/thesis/phase4_m1_m2_results_20261208.md)回查所用条件、Run、逐轮数据与分母；写稀疏时间信标策略验证、容差敏感性或 L2 受控扰动回放（第 3.7 节、第 5 章）时，从[阶段④/⑤ M4 与 L2 结果报告](../../doc/thesis/phase4_m4_l2_results_20261208.md)与[L2 回放报告](../../python/experiments/phase4_m4_20261208/l2_replay_report.md)回查三区组指标、上下界、分段误差与状态序列；涉及固件与收发版本时对照[阶段③收发基线冻结清单](../../doc/thesis/phase3_transceiver_freeze_20261204.md)。按所写章节读取必要材料。
3. 先列出段落要回答的问题，再写机制、实验条件、结果和适用范围。明确哪些是模型推算、在线实测、离线回放或待验证方案。对于缺少证据的段落，保留作者允许的待补位置并列出所缺材料。第 1、2 章界定研究定位、前作差异及协议/台架基础；第 3 章解释复用的 BLE 结构、UC1 封装和两侧独立接收；第 4 章围绕对照条件解释集成代价和共包取舍；第 5 章按独立验证进度表述固定发送前策略；第 6 章及双语摘要/附录收敛结论、适用边界与溯源索引。
4. 把握正文写作立场、篇幅与学术语态：在不越过 `AGENTS.md` 证据边界的前提下，正文（第 1–5 章主体）以主要篇幅正面呈现实际有效的技术贡献、设计动因、实测结果与可量化取舍，避免过度中性或频频自我设限的防御性表述。段落遵循“先立结论、后附条件”，将核心机制或观测发现置于句首与主干，用正面范围界定替代连续否定式免责排比；对权衡或非单调结果主动提炼为面向系统选型的正面工程判据（Takeaway），不滞留于“未见普遍优势”。实验口径在首次出现时一次交代清楚，不足、局限与未覆盖能力不在正文各节反复穿插，而是集中收束至结尾的结论、讨论、适用条件及展望部分分析。正文使用规范学术与系统术语，避免直接写入 `P3/P4/P5`、`H6`、内部文件名或原始审计腔，具体 Run 编号与数据索引统一归入附录。
5. 在 `thesis/chapter/` 或指定的 `thesis/misc/` 文件内落稿（主工作树的 `paper/` 为冻结只读输入，会议稿修改转往返修工作树）。复用工程现有命令、公式和图表标签、上标引文 `\citing{...}`、`\usec` 宏及 `reference.bib` 键。注意 `thesis-uestc.cls` 的 `\ref{chap:...}` 已展开为“第X章”，勿写 `第\ref{chap:...}章`。新增标签使用语义前缀，并检查交叉引用。文字与图表一致，双语摘要涉及修改时保持指标与结论一致。当前 agent 若有 LaTeX 写作、排版或 `latex-compile` 技能，可调用相应能力；工程构建以 [B2Z 编译流程](../b2z-verify-references-build/SKILL.md)为准。
6. 修改获授权时编译完整入口，查看受影响页、交叉引用和引用日志。仅请求草稿时交付可合入的 LaTeX 和证据索引。汇报改动位置、主要证据以及仍待核对的事项。
