# Progress 2 completed evidence and remaining project work

## Completed on the physical ESP32 (20 December 2026)

- New dashboard review and actual clean replay: 236/236 accepted, 100% accuracy, four-class macro-F1 1.0.
- Operator-controlled dedicated 2.4 GHz hotspot outage: 40/40 accepted, new MQTT LWT and matching board/model reconnect, continued at sequence 6. Replay paused during loss.
- Controlled alert recovery: 20 healthy / 20 outer race / 20 healthy, 60/60 accepted, trigger on third fault and clear on fifth healthy, no resets.
- Actual bench photograph and live dashboard captures in `docs/evidence/progress2/screenshots/20261220/`. Exact separate close-up markings not independently legible.
- Both exact supplied university logo images installed.
- Updated report and reproducibility instructions. No new ZIP is required.

## Remaining beyond the measured Progress 2 tests

- Obtain separate B/C/instructor signatures and independent healthy sampling-clock evidence. No signatures or G6 freeze are inferred.
- All-236 UART feature parity is still not measured (20 diagnostic windows measured; full 236-class validation is separate).
- Dedicated inner-race/ball alert recovery tests are optional later experiments; the full clean validation covers all four classes.
- Implement and measure bounded pipelined replay, then test rates 5 / 5.86 / 10 windows/s; existing stop-and-wait transport is not continuous acquisition.
- Build a production configuration without diagnostic raw-window assets and measure size/DRAM/IRAM.
- Complete V2-V5, obtain a three-member G6 freeze, then perform final 3 HP tests. No 3 HP waveform was opened by the Progress 2 workflow.

See `docs/PROGRESS2_PC_GUIDE.md` for exact commands and `docs/evidence/progress2/SCREENSHOT_INDEX.md` for evidence.
