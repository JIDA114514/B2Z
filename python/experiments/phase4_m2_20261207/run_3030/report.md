# M2-1 速率扫描 3030（`JC`, `period_ms=375`, `L=1`, `aux=300000 µs`）

沿用冻结 `R0` 馈线直连参数（TX1/TX2 衰减前后读回 30 dB，HackRF 4 Msps / `ci8` / LNA 16 dB / VGA 16 dB / AMP=0）。计划速率 **2.6667 条/s**（100 任务，观察窗 37.500 s）。[实际配置](manifest.json) · [串口设置记录](tx_settings.log)

- **稳定性判定**：**UNSTABLE (ieee_parse=98/100(原因未定))**
- **IEEE 解析**：观察窗内 **98/100**（98.00%），全采集窗 98/100，窗外 0；有效命令速率 **2.6133 条/s**，IEEE 记录 goodput **67.95 B/s**。
- **BLE 与双侧联合**：BLE **100/100**，双侧联合 **98/100**（`both=98, ble_only=2, ieee_only=0, neither=0`）。
- **板端账本**：完成 **100/100**（状态 `complete`，failed=0, skipped=0），实际提交波形 164,800 µs，`deadline_misses=0`、`dma_timeouts=0`、`retune_failures=0`、`auxptr_dma_window_miss=0`。
- **板端耗时统计**：总生成中位 65363.8 µs（max 65489.3 µs）；槽末完成偏移 `finish - slot*T` 中位 366985.0 µs（min 366939.0, P95 367982.0, max 368009.0 µs）。
- **IQ 采集**：820,000,000 B（每路 410,000,000 B）；IEEE 极值 [-10, 11]（削波 0），BLE 极值 [-7, 12]（削波 0）。

[结构化扫描结果](scan_result.json) · [IQ 校验和](raw/SHA256SUMS)
