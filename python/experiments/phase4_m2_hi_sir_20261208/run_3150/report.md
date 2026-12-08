# M2-1 逐轮记录 3150（`carried`, `P=100 ms`, `L=1`, `aux=30000 µs`, `block=None`）

冻结高信干比 `R0_att16` 直连配置（TX1/TX2 衰减前后读回 16 dB，HackRF 4 Msps / `ci8` / LNA 16 / VGA 16 / AMP=0）。计划速率 **10.0000 条/s**（观察窗 10.000 s）。[配置](manifest.json) · [串口记录](tx_settings.log)

- **判定**：**PASS / STABLE**
- **IEEE 解析**：**100/100**（窗外 0），有效速率 **10.0000 条/s**（260.00 B/s）。
- **BLE 壳层**：153 B 外层 CRC-24 匹配 **100/100**，误判 `0xC1` **0** 次。
- **板端账本**：完成 **100/100**（`state=complete`），提交波形 144,000 µs，`dm=0`、`dma_to=0`、`retune_fail=0`，槽末偏移 max 89,470 µs。
- **IQ 质量**：极值 `{'ieee': [-31, 33], 'ble': [-37, 43]}`，削波 `{'ieee': 0, 'ble': 0}`。[结构化结果](run_result.json) · [SHA256](raw/SHA256SUMS)
