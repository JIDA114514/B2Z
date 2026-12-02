# UC1 跨模式对比（点 B，策略 budget）

| 模式 | Run | K | 首次联合解析 | 计划内联合解析 | 提交有效波形 µs | 未用预算 µs | µs/成功任务 | BLE 信道 |
| --- | ---: | ---: | --- | --- | ---: | ---: | ---: | ---: |
| JC | 2806 | 3 | 59/100 (59.0%) | 94/100 (94.0%) | 556800 | 43200 | 5923.4 | 3 |
| LC | 2804 | 2 | 32/100 (32.0%) | 51/100 (51.0%) | 580800 | 19200 | 11388.2 | 39 |
| LC_CH3 | 2805 | 2 | 52/100 (52.0%) | 76/100 (76.0%) | 580800 | 19200 | 7642.1 | 3 |

## 配对差值

- **JC_vs_LC**：条件状态=unknown，信道混杂=True，具备协议归因条件=False，计划内解析率差=0.42999999999999994，提交波形差=-24000 µs，差异项=无，缺失证据=['conditions.topology', 'conditions.tx_power', 'conditions.firmware_build', 'conditions.attenuation']
- **JC_vs_LC_CH3**：条件状态=unknown，信道混杂=False，具备协议归因条件=False，计划内解析率差=0.17999999999999994，提交波形差=-24000 µs，差异项=无，缺失证据=['conditions.topology', 'conditions.tx_power', 'conditions.firmware_build', 'conditions.attenuation']

- JC/SC BLE runs on ch3 (2410 MHz) while LC BLE runs on ch39 (2480 MHz); JC vs LC reliability differences include RF channel effects.
- Submitted waveform length is a design/DMA proxy, not measured RF occupancy or energy.
- Single rounds do not establish statistical significance; use >=3 alternating blocks for confirmatory claims.
