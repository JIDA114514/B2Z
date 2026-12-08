# M2-0 逐轮记录 3143（`JC`, `P=500 ms`, `L=6`, `aux=300000 µs`, `block=None`）

冻结高信干比 `R0_att16` 直连配置（TX1/TX2 衰减前后读回 16 dB，HackRF 4 Msps / `ci8` / LNA 16 / VGA 16 / AMP=0）。计划速率 **0.3333 条/s**（观察窗 300.000 s）。[配置](manifest.json) · [串口记录](tx_settings.log)

- **判定**：**PASS / STABLE**
- **IEEE 解析**：**100/100**（窗外 0），有效速率 **0.3333 条/s**（8.67 B/s）。
- **BLE 与联合**：BLE **100/100**，双侧联合 **100/100**（`both=100, ble_only=0, ieee_only=0, neither=0`）。
- **板端账本**：完成 **100/100**（`state=complete`），提交波形 164,800 µs，`dm=0`、`dma_to=0`、`retune_fail=0`，槽末偏移 max 367,959 µs。
- **IQ 质量**：极值 `{'ieee': [-33, 34], 'ble': [-36, 42]}`，削波 `{'ieee': 0, 'ble': 0}`。[结构化结果](run_result.json) · [SHA256](raw/SHA256SUMS)
