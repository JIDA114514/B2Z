# 实验归档

从 [index.md](index.md) 选择实验，再打开该目录的 `report.md`。完整结构、启动示例、统计边界和备份规则见[项目 README](../../README.md#接收结果与实验归档)。

两接收器的短命令分别为 `python3 python/exadv_rx/receive.py --run-id 10270` 和 `python3 python/zigbee_rx/receive.py --run-id 10270 --payload-len 30 --expected-packets 150`。默认使用主机本地日期建立 `YYYYMMDD_run10270/`，每次实时启动单独保存到 `captures/<接收链>/<启动时间_唯一后缀>/`。长期参数与两块 HackRF 的序列号见 [`receiver_defaults.py`](../experiment_tools/receiver_defaults.py)。

- `index.csv`：每个归档目录一行，实时、回放、分析数量分开。
- `runs.csv`：每条 BLE/ZigBee 接收记录一行；有效 PDU 数不等于目标测试包数。
- `artifacts.csv`：本机文件清单、字节数及历史文件 SHA-256/旧路径；不是外部备份证明。
- `migration.manifest.json`：375 个历史文件的迁移与完整性记录；原文件内容不变。
- `history_*`：历史采集、回放或组合分析；目录数不代表独立重复轮数。

自动生成的 `report.md` / `*.report.md` 和索引可以重建；人工观察写入 `notes.md`。旧的 `.summary.txt`、JSON 和人工报告作为历史证据保留，可能含旧路径。

```bash
python3 python/experiment_tools/manage.py index
python3 python/experiment_tools/manage.py locate python/exadv_rx/results/rx_20261026_161955_853914.ci8
python3 python/experiment_tools/manage.py verify
```

实验归档及兼容结果目录中的 JSON、CSV、JSONL 和文本日志现在允许进入 Git，包括完整逐包解码记录、对照条件、比较结果、逐突发成本、取时阶段、关联表和异常日志。具体包括 `rx.packets.jsonl`、`conditions.json`、`comparison.json`、`plan.bursts.csv`、`timing.*.csv`、`follow.audit.json` 和控制台/回放日志。

完整 IQ（`.ci8`、`.cf32`、`.iq`）、缓存、锁文件和临时文件仍忽略，关键 IQ 需要外部备份。逐包记录应保留完整负载、校验结果和采样索引；它不能替代 IQ 的重新解调能力。更改忽略规则只使文件可被 Git 发现，不等于已经提交或推送。较大的长期逐包记录可先查看单文件体积，再决定独立归档或外部备份；不要通过删除完整负载来缩小关键证据。

## 硕士实验批次（Run 3001+）

Run 3001+ 硕士阶段实验由 `python/control_match/thesis_run.py` 独立归档到按批次命名的目录中，**不写入**旧 `manage.py` 自动生成的 `index.md` / `runs.csv`。统一对外引用口径见[阶段④ M1 与 M2 统一实验报告](../../doc/thesis/phase4_m1_m2_results_20261208.md)与[阶段④/⑤ M4 固定时间信标与 L2 回放结果](../../doc/thesis/phase4_m4_l2_results_20261208.md)。

| 批次目录 | 占用 Run ID | 内容与入口 |
| --- | --- | --- |
| `thesis_dev_20261204/` | `3013–3017`、`3071–3081` | 阶段②实机冒烟、长稳压测与跨启动偏置复测；见[阶段②冒烟报告](../../doc/thesis/phase2_hardware_smoke_report_20261204.md)。 |
| `thesis_freeze_verify_20261204/` | `3082–3083` | 阶段③收发基线冻结干净会话复跑；见[阶段③冻结清单](../../doc/thesis/phase3_transceiver_freeze_20261204.md)。 |
| `phase4_m1_20261207/` | `3001–3012`、`3018–3020`、`3085` | M1 双 HackRF 共参考 L1 校准与 JC/SC 间距三区组正式实验；见[M1 原始报告](phase4_m1_20261207/report.md)。 |
| `phase4_m2_20261207/` | `3021–3038`、`3086–3136` | M2 30 dB 增益先导、扫描及低余量确认回退记录；见[M2-0](phase4_m2_20261207/m2_0_qualification_report.md) · [M2-1](phase4_m2_20261207/m2_1_scan_report.md) · [M2-2](phase4_m2_20261207/m2_2_confirmation_report.md)。 |
| `phase4_m2_hi_sir_20261208/` | `3137–3170` | M2 发射衰减安全探针及 16 dB（`R0_att16`）正式定稿批次（5/5 三区组全确认）；见[定稿报告](phase4_m2_hi_sir_20261208/m2_hi_sir_final_report.md)。 |
| `phase4_m4_20261208/` | `3051–3062`、`3171–3174` | M4 无线 `R1_m4` 重校、先导 B4 冻结、三区组稀疏信标对照及 30 份 L2 受控扰动回放；见[M4/L2 汇总报告](../../doc/thesis/phase4_m4_l2_results_20261208.md) · [L2 回放报告](phase4_m4_20261208/l2_replay_report.md)。 |
| [`m4_beacon_ablation_20261217/`](m4_beacon_ablation_20261217/) | 复用 3057–3062 | 事后分析，含 [分组结果](m4_beacon_ablation_20261217/summary.csv)、[逐任务结果](m4_beacon_ablation_20261217/tasks.csv)、[决策轨迹](m4_beacon_ablation_20261217/traces.jsonl)、[异常诊断](m4_beacon_ablation_20261217/diagnostics.csv) 和 [输入摘要](m4_beacon_ablation_20261217/inputs.json)。 |

## 阶段综合报告

- [阶段④ M1 与 M2 统一实验报告](../../doc/thesis/phase4_m1_m2_results_20261208.md)：论文第 2–4 章可引用的 L1 时间间距、BLE 接入代价与 16 dB 受控有效吞吐汇总。
- [阶段④/⑤ M4 固定时间信标与 L2 回放结果](../../doc/thesis/phase4_m4_l2_results_20261208.md)：论文第 3.5 节与第 5 章可引用的稀疏业务固定信标三区组对照、500/150 µs 容差边界、单位成功波形成本及 30 份 L2 回放汇总。
- [信标更新与超时规则消融](../../doc/thesis/m4_beacon_ablation_20261217.md)（第 5.4.3 节事后补充）。12 份 B4 回放与 9 份真实无信标复核，沿用原三区组。
- [N4 两层公平对照首轮报告](../../doc/results/n4_two_layer_results.md)：2401–2406 与 2411–2416 的联合解析、成本、适用范围及证据限制；[CSV/JSON 与图表](n4_two_layer_summary/README.md)。该汇总不代表新增实验轮次。
