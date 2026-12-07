# 单侧控制处理

- 接收侧：zigbee；Run ID：3001
- 模式：离线样本进度回放；接收程序状态：complete
- 参考误差界：N/A ms（not supplied; timed commands denied）
- 有效控制记录：44；接受任务：0；软件处理：0；取消：0

| Command ID | 已解码包 | 唯一时隙 | 状态 | 处理样本 | 原因 |
| ---: | ---: | ---: | --- | ---: | --- |
| 1 | 1 | 1 | rejected | N/A | time_quality_insufficient |
| 2 | 2 | 2 | rejected | N/A | time_quality_insufficient |
| 3 | 1 | 1 | rejected | N/A | time_quality_insufficient |
| 4 | 2 | 2 | rejected | N/A | time_quality_insufficient |
| 5 | 2 | 2 | rejected | N/A | time_quality_insufficient |
| 6 | 2 | 2 | rejected | N/A | time_quality_insufficient |
| 7 | 2 | 2 | rejected | N/A | time_quality_insufficient |
| 8 | 1 | 1 | rejected | N/A | time_quality_insufficient |
| 9 | 2 | 2 | rejected | N/A | time_quality_insufficient |
| 10 | 2 | 2 | rejected | N/A | time_quality_insufficient |
| 11 | 2 | 2 | rejected | N/A | time_quality_insufficient |
| 12 | 2 | 2 | rejected | N/A | time_quality_insufficient |
| 13 | 2 | 2 | rejected | N/A | time_quality_insufficient |
| 14 | 2 | 2 | rejected | N/A | time_quality_insufficient |
| 15 | 2 | 2 | rejected | N/A | time_quality_insufficient |
| 16 | 2 | 2 | rejected | N/A | time_quality_insufficient |
| 17 | 2 | 2 | rejected | N/A | time_quality_insufficient |
| 18 | 1 | 1 | rejected | N/A | time_quality_insufficient |
| 19 | 1 | 1 | rejected | N/A | time_quality_insufficient |
| 20 | 2 | 2 | rejected | N/A | time_quality_insufficient |
| 21 | 2 | 2 | rejected | N/A | time_quality_insufficient |
| 22 | 1 | 1 | rejected | N/A | time_quality_insufficient |
| 23 | 2 | 2 | rejected | N/A | time_quality_insufficient |
| 24 | 2 | 2 | rejected | N/A | time_quality_insufficient |
| 25 | 2 | 2 | rejected | N/A | time_quality_insufficient |

仅记录本侧软件事件；离线回放不表示实时处理。独立接收机的 IQ 样本零点不能直接相减，未校准时不报告执行同步误差。

逐事件：[control.events.jsonl](rx.control.events.jsonl)；逐任务：[control.tasks.csv](rx.control.tasks.csv)；结构化结果：[control.summary.json](rx.control.summary.json)。
