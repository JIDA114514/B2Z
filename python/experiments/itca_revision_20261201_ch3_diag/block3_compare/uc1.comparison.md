# UC1 跨模式对比（点 B，策略 budget）

| 模式 | Run | K | 首次联合解析 | 计划内联合解析 | 提交有效波形 µs | 未用预算 µs | µs/成功任务 | BLE 信道 |
| --- | ---: | ---: | --- | --- | ---: | ---: | ---: | ---: |
| JC | 2808 | 3 | 87/100 (87.0%) | 100/100 (100.0%) | 556800 | 43200 | 5568.0 | 3 |
| LC | 2809 | 2 | 15/100 (15.0%) | 26/100 (26.0%) | 580800 | 19200 | 22338.5 | 39 |
| LC_CH3 | 2807 | 2 | 43/100 (43.0%) | 70/100 (70.0%) | 580800 | 19200 | 8297.1 | 3 |

## 配对差值

- **JC_vs_LC**：条件状态=unknown，信道混杂=True，具备协议归因条件=False，计划内解析率差=0.74，提交波形差=-24000 µs，差异项=无，缺失证据=['conditions.topology', 'conditions.tx_power', 'conditions.firmware_build', 'conditions.attenuation']
- **JC_vs_LC_CH3**：条件状态=unknown，信道混杂=False，具备协议归因条件=False，计划内解析率差=0.30000000000000004，提交波形差=-24000 µs，差异项=无，缺失证据=['conditions.topology', 'conditions.tx_power', 'conditions.firmware_build', 'conditions.attenuation']

- JC/SC BLE runs on ch3 (2410 MHz) while LC BLE runs on ch39 (2480 MHz); JC vs LC reliability differences include RF channel effects.
- Submitted waveform length is a design/DMA proxy, not measured RF occupancy or energy.
- Single rounds do not establish statistical significance; use >=3 alternating blocks for confirmatory claims.
