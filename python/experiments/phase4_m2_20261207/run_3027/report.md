# M2-1 速率扫描 3027（`carried`, `period_ms=360`, `L=1`, `aux=300000 µs`）

沿用冻结 `R0` 馈线直连参数（TX1/TX2 衰减前后读回 30 dB，HackRF 4 Msps / `ci8` / LNA 16 dB / VGA 16 dB / AMP=0）。计划速率 **2.7778 条/s**（100 任务，观察窗 36.000 s）。[实际配置](manifest.json) · [串口设置记录](tx_settings.log)

- **稳定性判定**：**UNSTABLE (deadline_misses=100; failed=100; ieee_parse=0/100)**
- **IEEE 解析**：观察窗内 **0/100**（0.00%），全采集窗 0/100，窗外 0；有效命令速率 **0.0000 条/s**，IEEE 记录 goodput **0.00 B/s**。
- **BLE 壳层检查**：外层 153 B CRC-24 匹配 **0/100**，误判 `0xC1` **0** 次。
- **板端账本**：完成 **0/100**（状态 `complete`，failed=100, skipped=0），实际提交波形 13,600 µs，`deadline_misses=100`、`dma_timeouts=0`、`retune_failures=0`、`auxptr_dma_window_miss=0`。
- **板端耗时统计**：总生成中位 57064.7 µs（max 57250.9 µs）；槽末完成偏移 `finish - slot*T` 中位 58293.0 µs（min 57288.0, P95 58345.0, max 58354.0 µs）。
- **IQ 采集**：793,600,000 B（每路 396,800,000 B）；IEEE 极值 [-8, 9]（削波 0），BLE 极值 [-2, 7]（削波 0）。

[结构化扫描结果](scan_result.json) · [IQ 校验和](raw/SHA256SUMS)
