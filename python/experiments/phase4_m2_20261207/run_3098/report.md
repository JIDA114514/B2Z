# M2-2 逐轮记录 3098（`carried`, `period_ms=370`, `L=1`, `aux=300000 µs`）

沿用冻结 `R0` 馈线直连参数（TX1/TX2 衰减前后读回 30 dB，HackRF 4 Msps / `ci8` / LNA 16 dB / VGA 16 dB / AMP=0）。计划速率 **2.7027 条/s**（100 任务，观察窗 37.000 s）。[实际配置](manifest.json) · [串口设置记录](tx_settings.log)

- **稳定性判定**：**UNSTABLE (ieee_parse=97/100(原因未定))**
- **IEEE 解析**：观察窗内 **97/100**（97.00%），全采集窗 97/100，窗外 0；有效命令速率 **2.6216 条/s**，IEEE 记录 goodput **68.16 B/s**。
- **BLE 壳层检查**：外层 153 B CRC-24 匹配 **98/100**，误判 `0xC1` **0** 次。
- **板端账本**：完成 **100/100**（状态 `complete`，failed=0, skipped=0），实际提交波形 144,000 µs，`deadline_misses=0`、`dma_timeouts=0`、`retune_failures=0`、`auxptr_dma_window_miss=0`。
- **板端耗时统计**：总生成中位 57067.7 µs（max 57199.9 µs）；槽末完成偏移 `finish - slot*T` 中位 359316.5 µs（min 358294.0, P95 359357.0, max 359363.0 µs）。
- **IQ 采集**：811,200,000 B（每路 405,600,000 B）；IEEE 极值 [-10, 12]（削波 0），BLE 极值 [-10, 15]（削波 0）。

[结构化结果](m2_2_result.json) · [IQ 校验和](raw/SHA256SUMS)
