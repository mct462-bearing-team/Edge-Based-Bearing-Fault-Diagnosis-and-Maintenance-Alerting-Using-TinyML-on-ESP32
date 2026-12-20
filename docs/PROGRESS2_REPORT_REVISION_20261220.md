# Progress 2 report revision audit — 20 December 2026

Source: local 44-page `deliverables/progress2_pc/MCT462_Progress2_Technical_Report.pdf` before editing
(SHA-256 `c01ae99b2da2aa03774e921c8bffd1cc67047682a76b2e53248f0225bc939f3a`).
The separate supplied Library attachment could not be materialized (workspace reservation failed);
the current local 44-page document is the comparison source. No original measured value was
overwritten. All new values below are recorded or computed from documented evidence.

## Numeric changes and additions

| Quantity | Before | After / evidence |
| --- | --- | --- |
| PDF pages | 44 | 38 (layout only) |
| Clean validation | Historical and repeat in separate tables | Both columns: 236/0/0 OK/rejected/missing, 1.0000 accuracy/macro-F1; same numbers |
| Clean duplicate results | 13 Dec: 1; 20 Dec: 0, in separate passages | 1 / 0 in the same table |
| Elapsed time | Repeat 215.2 s; historical not tabulated | 231.8 / 215.2 s (historical_device_clean_20261213.json and device_clean_summary.json) |
| Feature median/p95 (ms) | 55.544/62.031; 55.344/60.669 | Same, 13 Dec / 20 Dec |
| Inference median/p95 (ms) | 1.180/1.945; 1.177/2.853 | Same |
| End-to-end median/p95 (ms) | 1164/1422; 1109/1375 | Same |
| Requested/achieved rate | 5/1.018; 5/1.097 windows/s | Same |
| Clean heap low-water | 24,900 B historical | 24,900 / 25,348 B; repeat value added from device_clean_summary.json |
| External outage heap | 19,476 B in limitations | Same, additionally Table 13 |
| Outage timing | 13.25 s prompt to offline; 28.94 s offline to online | Same numbers; actual switch timestamp not instrumented, so not claimed as direct switch-to-event timing |
| Alert recovery | seq 22 / 2.625 s; seq 44 / 5.578 s | Same, plus derived signal-time delay 3 × 0.171 s ≈ 0.51 s |
| Leave-one-load-out 0 HP | 0.9272 accuracy; 0.8846 macro-F1 (206 windows) | Same; also executive summary and limitations |
| Seed 462 clean, 30 dB, 20 dB | 1.0000 accuracy and macro-F1 each | Same; 30/20 dB ten-seed means 1.0000 ± 0.0000 each |
| Seed 462 10 dB | 0.8093 accuracy; 0.7769 macro-F1 | Original preserved; ten-seed means 0.7996 ± 0.0094 and 0.7612 ± 0.0152 |
| Seed 462 0 dB | 0.3475 accuracy; 0.2199 macro-F1 | Original preserved; ten-seed means 0.3453 ± 0.0115 and 0.2185 ± 0.0111 |
| Seeds | 462 | 462–471 (10); sample SD ddof=1; 236 windows each, no 3 HP reads |
| Model SHA-256 | db673226… | db673226aecdb2c50548f3afcf4f7f3721a091e9ce71c8138f46a1fba98d2c35 |
| Firmware ELF SHA-256 | e81f2051… | e81f2051e6547f4c4df1c083acd40722e30749c8df399dbd49eec6fcb19f112c |

Original values not above remain unchanged (including Table 1 member artifacts, split and plan-only counts, model parameters, article references except version-specific #9/#10, parity measurements, packet fields, fault accounting, sizes, alert sequence and K-of-N results). Archive captures use existing pixels. No new dashboard/board capture.

## Section mapping

| Before | After |
| --- | --- |
| Cover and team / summary | Cover with submitted date and instructor; team/summary with roles and 0 HP result |
| Abbreviations and terms + Additional terms | Abbreviations (single alphabetical table) |
| 1. Problem, objectives and scope | 1. Introduction; 1.1 Problem and objectives; 1.2 Scope and requirement status |
| 3. Progress 1 reconciliation | 1.3 Relation to Progress 1 |
| 2. System architecture | 2. System architecture; bench photo moved here |
| 4. Data, split and preprocessing | 3. Data and preprocessing |
| 5. Features and normalization | 4. Features and normalization |
| 6. V1 model training and export | 5. V1 model training and export |
| 7. Firmware and MQTT protocol v2 (7.1, 7.2) | 6. Firmware and MQTT protocol v2 (6.1, 6.2) |
| 8. Evaluation results, evidence-type introduction | 7. Evaluation methodology and evidence types |
| 8. Evaluation results, 8.1 host and 8.2 full validation | 8. Results; 8.1 PC host replay; 8.2 ESP32 clean validation |
| 9. Parity, timing and memory (9.1–9.3) | 8.3 PC-to-device parity; 8.4 Timing and throughput; 8.5 Size and memory |
| 10. Faults and recovery | 9. Fault handling and recovery; 9.1 Injected faults; 9.2 Real external Wi-Fi outage |
| 11. Dashboard and maintenance alert | 10. Dashboard and maintenance alert (10.1 design, 10.2 rule, 10.3 healthy-to-outer-race, 10.4 recovery) |
| Appendix G. Additional PC evidence | 11. Additional PC experiments (11.1–11.4) |
| 12. Limitations | 12. Limitations |
| 13. Acceptance and review record | 13. Acceptance record |
| 14–16 Conclusion and future work; Reproduction; References | 14–16 unchanged titles; cleaned content and IEEE list |
| Appendices A, B, C | A, B, C same titles |
| Appendix D. Evidence captures | D, reduced to two captures |
| Appendix E. Artifact register | G. Artifact register, last |
| Appendix F. Recording manifest | E. Recording manifest |
| Appendix H. Live validation follow-up (H.1–H.5) | F. Live validation follow-up (F.1 clean, F.2 outage, F.3 alert recovery) |

## Figure mapping

| Old | New |
| --- | --- |
| 1 Architecture | 1 Architecture |
| H11 Bench photograph | 2 Cropped physical bench |
| 2 Healthy spectrum | 3 Healthy spectrum |
| 3 Four classes | 4 Four classes |
| 4 Training curves | 5 Training curves |
| 5 Confusion matrix | 6 Confusion matrix |
| 6 Timing distributions | 7 Historical clean timing distributions |
| 8 Original dashboard | 8 and 9, existing H1/H2 repeat views |
| 9 Original completed alert dashboard | 10 and 11, existing H9/H10 recovery views |
| 7 Healthy-to-fault timeline | 12 Historical healthy-to-fault timeline |
| D1 Serial | D1 Serial identity and boundaries |
| D2 Preparation | Removed optional archive view |
| D3–D9 (including D7) | Removed from report; numeric evidence retained elsewhere |
| D10 Build and flash | D2 Verified build, size and flash |
| H1, H2 | 8, 9 |
| H3 | F1 |
| H4, H5, H6 | F2, F3, F4 |
| H7, H8 | F5, F6 |
| H9, H10 | 10, 11 |
| H11 | 2 |

Figure IDs are sequential in reading order (after moving bench and dashboard evidence), rather than preserving stale IDs. All lists use actual page locations.

## Table mapping

| Old | New |
| --- | --- |
| 1 Team roles and delivered artifacts | 1, unchanged roles/artifacts |
| 2 Requirement status | 2, D4/D8 updated |
| 3 Device configuration | 3 |
| 4 Split | 4 |
| 5 Features | 5 |
| 6 Validation/export | 6 |
| 7 Per-class metrics | 7 |
| 8 Protocol | 8 |
| 9 Evidence types | 9 |
| 10 Host replay | 10 |
| 11 Device replay outcomes + H2 repeat timings | 11 Clean validation original/repeat, fault/alert outcomes moved to 14/15 |
| 12 Clean-run timing | 12 Clean-run timing (both runs) |
| 13 Size/memory | 13, added measured repeat/outage heap |
| 14 Fault accounting | 14; 14a external hotspot interruption |
| 15 Alert experiment | 15 with explicit outcomes |
| G1 Load holdout | 15a |
| G2 Logistic | 15b |
| G3 Noise | 15c, retains seed 462 plus ten-seed repeat |
| G4 K-of-N | 15d |
| 16 Progress 2 acceptance record | 16 |
| 17 Reproduction | 17 |
| 18 Sources | No table; IEEE reference list |
| A1, B1, C1 | A1, B1, C1 |
| E1 Artifact hashes | G1, last |
| F1 Recording manifest | E1; Fault diameter (in), Fault location |
| H1 Follow-up experiments | F1; OK/rejected/missing order |
| H2 Repeat timing | 11/12, no separate appendix timing table |

## Evidence and reference decisions

- URL [9]: ESP-IDF v6.1 documentation for ESP32, verified version-specific.
- URL [10]: Espressif ESP Component Registry esp-tflite-micro v1.4.1, matching firmware/dependencies.lock, verified version-specific.
- Original 44-page local PDF retained under ignored tmp before editing. Original 36-page historical baseline not overwritten.
- No model retraining, firmware build/flash, source waveform access at 3 HP, new screenshot or new board photo.
