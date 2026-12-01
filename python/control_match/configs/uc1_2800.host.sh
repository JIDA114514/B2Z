# UC1 host RX & analysis commands (run_id=2800, sha256=3bab3330e4dea501...)
# Start both receivers BEFORE sending the board serial command.

# BLE receiver:
python3 python/exadv_rx/receive.py --run-id 2800 --uc1-config python/control_match/configs/uc1_2800.json --channels 3 --whitening-channels 39 --diagnostic-legacy-on-secondary --control-layout separate --sample-rate 4000000 --lna 16 --vga 16 --duration 60 --save-iq --experiment-dir python/experiments/20261201_run2800

# IEEE 802.15.4 receiver:
python3 python/zigbee_rx/control_receive.py --run-id 2800 --uc1-config python/control_match/configs/uc1_2800.json --channel 12 --control-layout separate --sample-rate 4000000 --lna 16 --vga 16 --duration 60 --save-iq --experiment-dir python/experiments/20261201_run2800

# Board serial trigger & log saver (run after both receivers start streaming):
python3 python/control_match/uc1_board_send.py --config python/control_match/configs/uc1_2800.json --experiment-dir python/experiments/20261201_run2800

# Joint analysis (after both captures and board.board.log are saved):
python3 python/control_match/uc1_analyze.py --experiment-dir python/experiments/20261201_run2800 --config python/control_match/configs/uc1_2800.json --analysis-id uc1_lc_ch3_core
