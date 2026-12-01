# UC1 跨模式对比（点 B，策略 budget）

| 模式 | Run | K | 首次联合解析 | 计划内联合解析 | 提交有效波形 µs | 未用预算 µs | µs/成功任务 | BLE 信道 |
| --- | ---: | ---: | --- | --- | ---: | ---: | ---: | ---: |
| JC | 2801 | 3 | 93/100 (93.0%) | 100/100 (100.0%) | 556800 | 43200 | 5568.0 | 3 |
| LC | 2802 | 2 | 12/100 (12.0%) | 20/100 (20.0%) | 580800 | 19200 | 29040.0 | 39 |
| LC_CH3 | 2803 | 2 | 69/100 (69.0%) | 90/100 (90.0%) | 580800 | 19200 | 6453.3 | 3 |

## 配对差值

- **JC_vs_LC**：条件状态=unknown，信道混杂=True，具备协议归因条件=False，计划内解析率差=0.8，提交波形差=-24000 µs，差异项=无，缺失证据=['conditions.topology', 'conditions.tx_power', 'conditions.firmware_build', 'conditions.attenuation']
- **JC_vs_LC_CH3**：条件状态=unknown，信道混杂=False，具备协议归因条件=False，计划内解析率差=0.09999999999999998，提交波形差=-24000 µs，差异项=无，缺失证据=['conditions.topology', 'conditions.tx_power', 'conditions.firmware_build', 'conditions.attenuation']

- JC/SC BLE runs on ch3 (2410 MHz) while LC BLE runs on ch39 (2480 MHz); JC vs LC reliability differences include RF channel effects.
- Submitted waveform length is a design/DMA proxy, not measured RF occupancy or energy.
- Single rounds do not establish statistical significance; use >=3 alternating blocks for confirmatory claims.
