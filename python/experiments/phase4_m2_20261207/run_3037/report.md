# M2-1 速率扫描 3037（`pure`, `period_ms=45`, `L=1`, `aux=0 µs`）

沿用冻结 `R0` 馈线直连参数（TX1/TX2 衰减前后读回 30 dB，HackRF 4 Msps / `ci8` / LNA 16 dB / VGA 16 dB / AMP=0）。计划速率 **22.2222 条/s**（100 任务，观察窗 4.500 s）。[实际配置](manifest.json) · [串口设置记录](tx_settings.log)

- **稳定性判定**：**UNSTABLE (deadline_misses=100; failed=100; ieee_parse=0/100)**
- **IEEE 解析**：观察窗内 **0/100**（0.00%），全采集窗 0/100，窗外 0；有效命令速率 **0.0000 条/s**，IEEE 记录 goodput **0.00 B/s**。
- **板端账本**：完成 **0/100**（状态 `complete`，failed=100, skipped=0），实际提交波形 0 µs，`deadline_misses=100`、`dma_timeouts=0`、`retune_failures=0`、`auxptr_dma_window_miss=0`。
- **板端耗时统计**：总生成中位 42776.6 µs（max 42867.9 µs）；槽末完成偏移 `finish - slot*T` 中位 -2677500.0 µs（min -4905000.0, P95 -675000.0, max -450000.0 µs）。
- **IQ 采集**：119,600,000 B；IEEE 极值 [-5, 6]（削波 0）。

[结构化扫描结果](scan_result.json) · [IQ 校验和](raw/SHA256SUMS)
