# M2-1 速率扫描 3095（`JC`, `period_ms=100`, `L=1`, `aux=30000 µs`）

沿用冻结 `R0` 馈线直连参数（TX1/TX2 衰减前后读回 30 dB，HackRF 4 Msps / `ci8` / LNA 16 dB / VGA 16 dB / AMP=0）。计划速率 **10.0000 条/s**（100 任务，观察窗 10.000 s）。[实际配置](manifest.json) · [串口设置记录](tx_settings.log)

- **稳定性判定**：**UNSTABLE (deadline_misses=100; failed=100; ieee_parse=0/100)**
- **IEEE 解析**：观察窗内 **0/100**（0.00%），全采集窗 0/100，窗外 0；有效命令速率 **0.0000 条/s**，IEEE 记录 goodput **0.00 B/s**。
- **BLE 与双侧联合**：BLE **0/100**，双侧联合 **0/100**（`both=0, ble_only=0, ieee_only=0, neither=100`）。
- **板端账本**：完成 **0/100**（状态 `complete`，failed=100, skipped=0），实际提交波形 13,600 µs，`deadline_misses=100`、`dma_timeouts=0`、`retune_failures=0`、`auxptr_dma_window_miss=0`。
- **板端耗时统计**：总生成中位 65332.6 µs（max 65530.3 µs）；槽末完成偏移 `finish - slot*T` 中位 66126.0 µs（min 66116.0, P95 66134.0, max 66135.0 µs）。
- **IQ 采集**：336,000,000 B（每路 168,000,000 B）；IEEE 极值 [-5, 8]（削波 0），BLE 极值 [-5, 10]（削波 0）。

[结构化扫描结果](scan_result.json) · [IQ 校验和](raw/SHA256SUMS)
