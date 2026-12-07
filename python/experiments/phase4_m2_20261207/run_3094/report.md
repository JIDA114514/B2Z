# M2-1 速率扫描 3094（`JC`, `period_ms=105`, `L=1`, `aux=30000 µs`）

沿用冻结 `R0` 馈线直连参数（TX1/TX2 衰减前后读回 30 dB，HackRF 4 Msps / `ci8` / LNA 16 dB / VGA 16 dB / AMP=0）。计划速率 **9.5238 条/s**（100 任务，观察窗 10.500 s）。[实际配置](manifest.json) · [串口设置记录](tx_settings.log)

- **稳定性判定**：**STABLE (PASS ≥99/100 & 0 错误)**
- **IEEE 解析**：观察窗内 **100/100**（100.00%），全采集窗 100/100，窗外 0；有效命令速率 **9.5238 条/s**，IEEE 记录 goodput **247.62 B/s**。
- **BLE 与双侧联合**：BLE **99/100**，双侧联合 **99/100**（`both=99, ble_only=0, ieee_only=1, neither=0`）。
- **板端账本**：完成 **100/100**（状态 `complete`，failed=0, skipped=0），实际提交波形 164,800 µs，`deadline_misses=0`、`dma_timeouts=0`、`retune_failures=0`、`auxptr_dma_window_miss=0`。
- **板端耗时统计**：总生成中位 65342.8 µs（max 65496.4 µs）；槽末完成偏移 `finish - slot*T` 中位 97128.0 µs（min 97117.0, P95 97137.0, max 97140.0 µs）。
- **IQ 采集**：344,800,000 B（每路 172,400,000 B）；IEEE 极值 [-10, 12]（削波 0），BLE 极值 [-9, 15]（削波 0）。

[结构化扫描结果](scan_result.json) · [IQ 校验和](raw/SHA256SUMS)
