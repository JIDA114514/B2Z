# M2-1 速率扫描 3093（`JC`, `period_ms=110`, `L=1`, `aux=30000 µs`）

沿用冻结 `R0` 馈线直连参数（TX1/TX2 衰减前后读回 30 dB，HackRF 4 Msps / `ci8` / LNA 16 dB / VGA 16 dB / AMP=0）。计划速率 **9.0909 条/s**（100 任务，观察窗 11.000 s）。[实际配置](manifest.json) · [串口设置记录](tx_settings.log)

- **稳定性判定**：**STABLE (PASS ≥99/100 & 0 错误)**
- **IEEE 解析**：观察窗内 **99/100**（99.00%），全采集窗 99/100，窗外 0；有效命令速率 **9.0000 条/s**，IEEE 记录 goodput **234.00 B/s**。
- **BLE 与双侧联合**：BLE **97/100**，双侧联合 **96/100**（`both=96, ble_only=1, ieee_only=3, neither=0`）。
- **板端账本**：完成 **100/100**（状态 `complete`，failed=0, skipped=0），实际提交波形 164,800 µs，`deadline_misses=0`、`dma_timeouts=0`、`retune_failures=0`、`auxptr_dma_window_miss=0`。
- **板端耗时统计**：总生成中位 65346.6 µs（max 65494.2 µs）；槽末完成偏移 `finish - slot*T` 中位 97122.0 µs（min 97111.0, P95 97132.0, max 97135.0 µs）。
- **IQ 采集**：353,600,000 B（每路 176,800,000 B）；IEEE 极值 [-9, 12]（削波 0），BLE 极值 [-10, 15]（削波 0）。

[结构化扫描结果](scan_result.json) · [IQ 校验和](raw/SHA256SUMS)
