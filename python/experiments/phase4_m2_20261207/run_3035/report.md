# M2-1 速率扫描 3035（`pure`, `period_ms=55`, `L=1`, `aux=0 µs`）

沿用冻结 `R0` 馈线直连参数（TX1/TX2 衰减前后读回 30 dB，HackRF 4 Msps / `ci8` / LNA 16 dB / VGA 16 dB / AMP=0）。计划速率 **18.1818 条/s**（100 任务，观察窗 5.500 s）。[实际配置](manifest.json) · [串口设置记录](tx_settings.log)

- **稳定性判定**：**STABLE (PASS ≥99/100 & 0 错误)**
- **IEEE 解析**：观察窗内 **100/100**（100.00%），全采集窗 100/100，窗外 0；有效命令速率 **18.1818 条/s**，IEEE 记录 goodput **472.73 B/s**。
- **板端账本**：完成 **100/100**（状态 `complete`，failed=0, skipped=0），实际提交波形 108,800 µs，`deadline_misses=0`、`dma_timeouts=0`、`retune_failures=0`、`auxptr_dma_window_miss=0`。
- **板端耗时统计**：总生成中位 42754.4 µs（max 42846.8 µs）；槽末完成偏移 `finish - slot*T` 中位 45037.0 µs（min 45032.0, P95 45042.0, max 45043.0 µs）。
- **IQ 采集**：128,400,000 B；IEEE 极值 [-8, 10]（削波 0）。

[结构化扫描结果](scan_result.json) · [IQ 校验和](raw/SHA256SUMS)
