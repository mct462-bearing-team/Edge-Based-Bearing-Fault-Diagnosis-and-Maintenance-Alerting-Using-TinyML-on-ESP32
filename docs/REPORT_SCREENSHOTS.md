# Progress 2 report capture checklist

Capture only actual application/terminal views. Do not recreate terminal
images from expected values. Plots exported from actual data are figures,
not screenshots. Do not include passwords, private answer keys or raw per-
window truth columns. Current host views must retain the HOST SIMULATION
banner; they cannot replace the required physical-device views.

| ID / suggested filename | Required content | Evidence / capture point |
| --- | --- | --- |
| S01_board_serial.png | Actual chip/revision, CPU MHz, flash bytes, heap, IDF version | Genuine UART BOARD record after flashing; physical board |
| S02_board_label.jpg | Same module/carrier and physical team label | User photograph; never generated |
| S03_preparation_checks.png | Training/validation counts, final sealed, successful checks | Actual `ml.prepare` terminal; underlying preparation_summary.json |
| F01_resampling_before_after.png | 0-6 kHz spectrum before/after FIR | Exported figure docs/evidence/progress2/resampling_before_after.png |
| F02_four_class_prepared.png | Four regenerated 0 HP signals and spectra | Exported figure docs/evidence/progress2/four_class_prepared.png |
| F03_training_curves.png | Training/2 HP validation loss and accuracy | Actual V1 training output; no 3 HP |
| F04_confusion_matrix.png | V1 PC 2 HP confusion matrix with support | Actual exported matrix, not a live-device claim |
| S04_esp32_parity.png | 20 IDs, PC-vs-device feature errors, class agreement, device times | Genuine device_export.json and esp32_parity.csv; no true-class column |
| S05_mqtt_neutral_messages.png | >=10 actual input messages, neutral topics/UUIDs/header/CRC, no labels | Actual device MQTT capture; raw samples remain raw, not features |
| S06_live_dashboard_overview.png | ESP32 online, current class/confidence, alert, throughput | http://127.0.0.1:8502/ during real clean/alert run |
| S07_live_dashboard_counters.png | Counters and feature/inference timing labelled ESP32 | Same real run, bottom panels; run/model hash visible |
| S08_faults_and_reconnect.png | Actual rejected/duplicate/order/missing counters, offline then online | Real fault run, UART-commanded OUTAGE, device_faults_summary.json |
| S09_maintenance_alert.png | Healthy -> fault transition and active alert | During physical alert run; false-alert/delay values from evaluator |
| S10_device_evaluation.png | Real run confusion matrix/accuracy/recall/F1, coverage/missing | device_clean_summary.json, compare PC baseline explicitly |
| S11_build_size.png | Successful firmware build, actual binary/flash size | runs/device_build/build.log and size.log; identify model/build |

For each final screenshot record UTC time, run_id, model SHA, board_id and
firmware SHA in its caption or adjacent evidence table. Capture online and
offline states from the same physical board, not different simulated runs.
Do not crop away a simulation label or a missing/failed-result count.

## Native-device sequence

1. Run tools/flash_and_measure.ps1 from ordinary PowerShell; it saves real
   UART JSON and compares the exact 20 raw windows to the PC reference.
2. Run `.venv/Scripts/python.exe tools/run_all_device_checks.py --setup`.
   Enter Wi-Fi settings locally, not in chat. It starts an authenticated local
   broker and performs real clean, fault/outage and alert runs.
3. Open the printed live dashboard on port 8502 while the runs execute. The
   page automatically follows each run; its data source says ESP32 only when
   physical-device messages pass ID/model checks. It stays open after runs.
4. Capture S06/S07 during the clean run; S08 during the fault test; S09 after
   the healthy-to-fault transition. Stop with Ctrl+C after capture/review.

Current local Progress 2 acceptance is recorded by the requester in P2-ACCEPT-20261214. A screenshot is measurement evidence; the dated decision supplies the requester approval. Separate B/C/instructor signatures and independent healthy-clock proof are not asserted.

## Current saved evidence

- Actual live clean-run browser captures: `screenshots/S06_live_clean_dashboard.jpg`
  (complete original) and `screenshots/S06_live_clean_overview.jpg` (overview).
  Their run/model/board identities, capture times and SHA values are in
  `screenshots/capture_manifest.json`.
- `screenshots/S09_completed_alert_overview.jpg` is a genuine completed-run
  alert view. It is labelled completed and must not be described as live
  ongoing acquisition.
- `device_timing.png` and `device_alert_timeline.png` are exported figures
  calculated from actual saved device results. They are not terminal screenshots.
- The measured technical report contains the actual board/build table,
  all 17 parity errors, timing sample counts/median/p95, ten observed neutral
  MQTT headers and fault/recovery accounting. These are measured tables,
  not recreated console images.
- The original UART, build/size/flash and MQTT logs remain private under
  `runs/`. Ten actual browser screenshots now display their archived evidence
  views, with explicit archive labels and source/image hashes. They are not
  retroactively presented as live terminal sessions. The actual physical board/bench photograph is now recorded as S02 in the follow-up capture manifest.

## Completed archived evidence captures

All ten requested evidence views are captured and included in the report appendix.
These are actual browser screenshots of saved genuine logs/measurements; the
original live clean dashboard and completed alert dashboard are separate images.

| ID | Actual image | Content |
| --- | --- | --- |
| S01 | `screenshots/S01_archive_view.jpg` | Serial: original UART identity and run boundaries |
| S03 | `screenshots/S03_archive_view.jpg` | Preparation and final-data seal |
| S04 | `screenshots/S04_archive_view.jpg` | Measured PC / ESP32 feature parity |
| S04b | `screenshots/S04b_archive_view.jpg` | Twenty genuine neutral-window measurements |
| S05 | `screenshots/S05_archive_view.jpg` | Ten observed neutral MQTT input messages |
| S07 | `screenshots/S07_archive_view.jpg` | Actual device counters and stage timing |
| S08 | `screenshots/S08_archive_view.jpg` | UART-commanded Wi-Fi outage: LWT and reconnect |
| S09 | `screenshots/S09_archive_view.jpg` | Maintenance alert: measured transition |
| S10 | `screenshots/S10_archive_view.jpg` | Full device validation: coverage and confusion matrix |
| S11 | `screenshots/S11_archive_view.jpg` | Successful build, memory size and verified flash |

`archive_capture_manifest.json` binds each image SHA, HTML page SHA, original
source SHA, UTC capture time, board, firmware/model and run identities. The
Windows PowerShell UTF-16 logs are decoded with their original BOM; numeric
values and source bytes are preserved. S02 was outstanding at the archived capture date; the actual bench photograph is now in the new manifest.


Earlier archival revision: S08 generated HTML title is UART-commanded Wi-Fi outage. Original image is retained as archive; its internal title is superseded. New genuine dashboard captures are recorded below.


## 20 December 2026 genuine follow-up

See `docs/evidence/progress2/screenshots/20261220_manifest.json` for 15 actual dashboard screenshots and one bench photograph, each tied to the real run ID and image SHA-256. S12-S19 show the clean repeat, S20-S22 the external hotspot outage and reconnect, S23-S26 actual alert recovery. S02 documents the USB-powered board. Unlike S08, the new external outage used the operator-controlled hotspot and did not issue UART OUTAGE. The reference product image is not physical test evidence and is not published without its original source.
