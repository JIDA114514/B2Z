# M2-2 逐轮记录 3111（`carried`, `period_ms=100`, `L=1`, `aux=30000 µs`）

沿用冻结 `R0` 馈线直连参数（TX1/TX2 衰减前后读回 30 dB，HackRF 4 Msps / `ci8` / LNA 16 dB / VGA 16 dB / AMP=0）。计划速率 **10.0000 条/s**（100 任务，观察窗 10.000 s）。[实际配置](manifest.json) · [串口设置记录](tx_settings.log)

- **稳定性判定**：**UNSTABLE (ieee_parse=96/100(原因未定))**
- **IEEE 解析**：观察窗内 **96/100**（96.00%），全采集窗 96/100，窗外 0；有效命令速率 **9.6000 条/s**，IEEE 记录 goodput **249.60 B/s**。
- **BLE 壳层检查**：外层 153 B CRC-24 匹配 **100/100**，误判 `0xC1` **0** 次。
- **板端账本**：完成 **100/100**（状态 `complete`，failed=0, skipped=0），实际提交波形 144,000 µs，`deadline_misses=0`、`dma_timeouts=0`、`retune_failures=0`、`auxptr_dma_window_miss=0`。
- **板端耗时统计**：总生成中位 57070.3 µs（max 57203.1 µs）；槽末完成偏移 `finish - slot*T` 中位 88480.5 µs（min 88468.0, P95 89477.0, max 89485.0 µs）。
- **IQ 采集**：336,000,000 B（每路 168,000,000 B）；IEEE 极值 [-11, 13]（削波 0），BLE 极值 [-10, 15]（削波 0）。

[结构化结果](m2_2_result.json) · [IQ 校验和](raw/SHA256SUMS)
