# M2-1 逐轮记录 3145（`carried`, `P=360 ms`, `L=1`, `aux=300000 µs`, `block=None`）

冻结高信干比 `R0_att16` 直连配置（TX1/TX2 衰减前后读回 16 dB，HackRF 4 Msps / `ci8` / LNA 16 / VGA 16 / AMP=0）。计划速率 **2.7778 条/s**（观察窗 36.000 s）。[配置](manifest.json) · [串口记录](tx_settings.log)

- **判定**：**UNSTABLE (deadline_misses=100; failed=100; ieee_parse=0/100)**
- **IEEE 解析**：**0/100**（窗外 0），有效速率 **0.0000 条/s**（0.00 B/s）。
- **BLE 壳层**：153 B 外层 CRC-24 匹配 **0/100**，误判 `0xC1` **0** 次。
- **板端账本**：完成 **0/100**（`state=complete`），提交波形 13,600 µs，`dm=100`、`dma_to=0`、`retune_fail=0`，槽末偏移 max 58,354 µs。
- **IQ 质量**：极值 `{'ieee': [-9, 10], 'ble': [-5, 11]}`，削波 `{'ieee': 0, 'ble': 0}`。[结构化结果](run_result.json) · [SHA256](raw/SHA256SUMS)
