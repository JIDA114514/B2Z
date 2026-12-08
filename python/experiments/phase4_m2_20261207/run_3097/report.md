# M2-2 逐轮记录 3097（`pure`, `period_ms=50`, `L=1`, `aux=0 µs`）

沿用冻结 `R0` 馈线直连参数（TX1/TX2 衰减前后读回 30 dB，HackRF 4 Msps / `ci8` / LNA 16 dB / VGA 16 dB / AMP=0）。计划速率 **20.0000 条/s**（100 任务，观察窗 5.000 s）。[实际配置](manifest.json) · [串口设置记录](tx_settings.log)

- **稳定性判定**：**UNSTABLE (ieee_parse=96/100(原因未定))**
- **IEEE 解析**：观察窗内 **96/100**（96.00%），全采集窗 96/100，窗外 0；有效命令速率 **19.2000 条/s**，IEEE 记录 goodput **499.20 B/s**。
- **板端账本**：完成 **100/100**（状态 `complete`，failed=0, skipped=0），实际提交波形 108,800 µs，`deadline_misses=0`、`dma_timeouts=0`、`retune_failures=0`、`auxptr_dma_window_miss=0`。
- **板端耗时统计**：总生成中位 42793.8 µs（max 43554.2 µs）；槽末完成偏移 `finish - slot*T` 中位 44641.0 µs（min 44636.0, P95 44646.0, max 45636.0 µs）。
- **IQ 采集**：124,000,000 B；IEEE 极值 [-11, 13]（削波 0）。

[结构化结果](m2_2_result.json) · [IQ 校验和](raw/SHA256SUMS)
