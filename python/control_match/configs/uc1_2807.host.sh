# UC1 host RX & analysis commands (run_id=2807, sha256=0a0933d2f05bd7e9...)
# Start both receivers BEFORE sending the board serial command.

# BLE receiver:
python3 python/exadv_rx/receive.py --run-id 2807 --uc1-config python/control_match/configs/uc1_2807.json --channels 3 --whitening-channels 39 --diagnostic-legacy-on-secondary --control-layout separate --sample-rate 4000000 --lna 16 --vga 16 --duration 330 --no-save-iq --experiment-dir python/experiments/20261201_run2807

# IEEE 802.15.4 receiver:
python3 python/zigbee_rx/control_receive.py --run-id 2807 --uc1-config python/control_match/configs/uc1_2807.json --channel 12 --control-layout separate --sample-rate 4000000 --lna 16 --vga 16 --duration 330 --no-save-iq --experiment-dir python/experiments/20261201_run2807

# Board serial trigger & log saver (run after both receivers start streaming):
python3 python/control_match/uc1_board_send.py --config python/control_match/configs/uc1_2807.json --experiment-dir python/experiments/20261201_run2807

# Joint analysis (after both captures and board.board.log are saved):
python3 python/control_match/uc1_analyze.py --experiment-dir python/experiments/20261201_run2807 --config python/control_match/configs/uc1_2807.json --analysis-id uc1_lc_ch3_core
