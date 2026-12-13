# Progress 2 implementation and measured validation

Status: REQUESTER ACCEPTED FOR PROGRESS 2; see P2-ACCEPT-20261214.

- Training windows: 442; validation: 236; final: 237 metadata-only.
- V1 parameters: 1172; raw/gzip bytes: 6788/5350.
- 2 HP validation accuracy: 1.000000; macro-F1: 1.000000.
- Full raw MQTT host replay: {'OK': 236, 'MISSING': 0, 'REJECTED': 0}; matches PC baseline.
- Fault run: {'OK': 17, 'MISSING': 1, 'REJECTED': 2}; host LWT/reconnect and cached duplicate verified.
- Alert delay: 3 windows / 0.14 host seconds.
- Final waveform reads: 0. Device measurements: see firmware_build.json, esp32_parity_summary.json and device_*_summary.json.

Read docs/PROGRESS2_PC_GUIDE.md and docs/PROGRESS2_HANDOFF_AR.md.

Actual Progress 2 device experiment audit passed: True.
Physical board photo remains pending. The requester accepted the processing assumption and working contract; separate B/C/instructor signatures are not recorded.
