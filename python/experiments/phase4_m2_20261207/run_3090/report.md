# M2-1 速率扫描 3090（`carried`, `period_ms=95`, `L=1`, `aux=30000 µs`）

沿用冻结 `R0` 馈线直连参数（TX1/TX2 衰减前后读回 30 dB，HackRF 4 Msps / `ci8` / LNA 16 dB / VGA 16 dB / AMP=0）。计划速率 **10.5263 条/s**（100 任务，观察窗 9.500 s）。[实际配置](manifest.json) · [串口设置记录](tx_settings.log)

- **稳定性判定**：**UNSTABLE (ieee_parse=98/100(原因未定))**
- **IEEE 解析**：观察窗内 **98/100**（98.00%），全采集窗 98/100，窗外 0；有效命令速率 **10.3158 条/s**，IEEE 记录 goodput **268.21 B/s**。
- **BLE 壳层检查**：外层 153 B CRC-24 匹配 **100/100**，误判 `0xC1` **0** 次。
- **板端账本**：完成 **100/100**（状态 `complete`，failed=0, skipped=0），实际提交波形 144,000 µs，`deadline_misses=0`、`dma_timeouts=0`、`retune_failures=0`、`auxptr_dma_window_miss=0`。
- **板端耗时统计**：总生成中位 57071.3 µs（max 57291.4 µs）；槽末完成偏移 `finish - slot*T` 中位 88639.0 µs（min 88630.0, P95 88648.0, max 88649.0 µs）。
- **IQ 采集**：327,200,000 B（每路 163,600,000 B）；IEEE 极值 [-9, 11]（削波 0），BLE 极值 [-6, 12]（削波 0）。

[结构化扫描结果](scan_result.json) · [IQ 校验和](raw/SHA256SUMS)
