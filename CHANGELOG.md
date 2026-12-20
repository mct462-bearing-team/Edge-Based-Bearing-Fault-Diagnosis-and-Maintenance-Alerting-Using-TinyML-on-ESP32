# Progress 2 changes — 20 December 2026

Historical initial revision (before the live follow-up below): working branch progress2-fixes; no push/PR/main merge at that stage. The local working tree already contained untracked Progress 2 implementation; GitHub main has one newer commit than cached origin/main. Fetch failed DNS. See docs/PROGRESS2_BASELINE_RECONCILIATION.md for the baseline comparison.

## Report and evidence
- Preserved the exact 36-page submitted baseline (SHA-256 in reconciliation note). Rebuild with tools/build_progress2_report.py; --baseline-only recreates the exact supplied PDF. Retained the 28-page generator as a legacy source.
- Clarified role/artefact contributions, working-policy wording, mixed-precision features, actual duplicate retry sequences, throughput/duty-cycle limits, memory risks, security limitations, 2 HP model-selection caveats, references, cover, and key-results table. Instructor and actual submission date still require confirmation.
- Corrected S08 HTML/caption to UART-commanded Wi-Fi outage. The original historical image is preserved because browser screenshot creation timed out; its internal historical title is superseded by the corrected caption.
- Recreated Figure 2 from nonfinal healthy samples with 10 kHz synthetic test and Figure 5 from validated aggregate counts; drew an explicit laptop/broker/Wi-Fi/ESP32 architecture. Added metadata-only recording manifest (F) and PC-only exploratory experiments (G).
- Original 36-page page order preserved with 2 appended pages. No underlying measured values changed. Logos are extracted from baseline PDF because exact supplied WEBP bytes could not be materialized; they should be replaced when originals are available.
- Retained original genuine dashboard screenshots pending new capture. New screenshot script is provided but browser capture timed out in this environment. Reconstructed views must be labelled archival; actual fault-to-healthy recovery and physical outage require hardware.

## Dashboard
- Responsive offline layout, light/dark, status/identity, prediction and alert cards, KPI median/p95, class distribution, SVG step history, health table, recent 15 results.
- Explicit field allowlists, DOM text insertion, static route whitelist and read-only SQLite. End-to-end latency not present in public SQLite and is shown unavailable (not inferred). Alert strip reconstructed from predictions; private boundary resets unavailable. No MQTT/firmware changes.
- Added empty/missing DB, route and label-exclusion tests.

## Experiments
- No 3 HP waveform reads. Exploratory NN trained from 0/1/2 HP only, one held-out load at a time, train-only normalization. Held-out 0 HP accuracy 0.9272/macro-F1 0.8846; held-out 1 and 2 HP both 1.0.
- Logistic baseline matched reference on 2 HP (accuracy and macro-F1 1.0); no NN superiority claim. Frozen artifact's Gaussian noise test: 30/20 dB 1.0, 10 dB 0.8093, 0 dB 0.3475. Alert study exploratory, no freeze.
- Device audit PASS; pytest 41 passed; bootstrap hygiene PASS. Full reproduce --rebuild not performed in-place because it recreates accepted model/normalization and archived artifacts; retained measured baseline. The local-only experiments use the existing immutable validated arrays.

## Historical outstanding items (superseded below)
See current TODO_HARDWARE.md for the remaining project gates.

## 20 December live follow-up (supersedes outstanding items above)

- All supplied university logo assets installed. Corrected median/p95 chart legend overlap and clarified offline predictions are retained.
- Real repeat clean validation: 236/236, accuracy and four-class macro-F1 1.0; 1.097 windows/s.
- Real operator-triggered dedicated hotspot interruption: LWT, same board/model reconnect, 6 before + 34 after, zero missing/rejected; replay pauses during the external outage.
- Real alert recovery: 60/60, third fault triggers at 2.625 s, fifth healthy clears at 5.578 s, no resets.
- Genuine bench photograph and 15 actual dashboard captures; Appendix H, current summary CSV and audit cover the new runs. Historical source hashes remain verifiable via byte-identical archived source versions. No new ZIP requested.
