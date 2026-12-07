# M2-1 速率扫描 3024（`carried`, `period_ms=400`, `L=1`, `aux=300000 µs`）

沿用冻结 `R0` 馈线直连参数（TX1/TX2 衰减前后读回 30 dB，HackRF 4 Msps / `ci8` / LNA 16 dB / VGA 16 dB / AMP=0）。计划速率 **2.5000 条/s**（100 任务，观察窗 40.000 s）。[实际配置](manifest.json) · [串口设置记录](tx_settings.log)

- **稳定性判定**：**STABLE (PASS ≥99/100 & 0 错误)**
- **IEEE 解析**：观察窗内 **100/100**（100.00%），全采集窗 100/100，窗外 0；有效命令速率 **2.5000 条/s**，IEEE 记录 goodput **65.00 B/s**。
- **BLE 壳层检查**：外层 153 B CRC-24 匹配 **100/100**，误判 `0xC1` **0** 次。
- **板端账本**：完成 **100/100**（状态 `complete`，failed=0, skipped=0），实际提交波形 144,000 µs，`deadline_misses=0`、`dma_timeouts=0`、`retune_failures=0`、`auxptr_dma_window_miss=0`。
- **板端耗时统计**：总生成中位 57081.2 µs（max 58035.3 µs）；槽末完成偏移 `finish - slot*T` 中位 359133.0 µs（min 359093.0, P95 359167.0, max 360092.0 µs）。
- **IQ 采集**：864,000,000 B（每路 432,000,000 B）；IEEE 极值 [-9, 11]（削波 0），BLE 极值 [-6, 12]（削波 0）。

[结构化扫描结果](scan_result.json) · [IQ 校验和](raw/SHA256SUMS)
