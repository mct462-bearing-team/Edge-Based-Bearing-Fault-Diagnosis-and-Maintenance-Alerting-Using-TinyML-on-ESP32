# Progress 2 technical report (20 December 2026)

Current deliverable: `MCT462_Progress2_Technical_Report.pdf`, 38 pages. Section 11 contains additional PC experiments including the ten-seed noise study. Appendix F contains genuine follow-up evidence; Appendix G contains artifact hashes. No new board photograph or dashboard capture was taken.

- Train: 442 windows; 2 HP validation: 236; 3 HP final: 237 metadata-only.
- V1 raw/gzip: 6788/5350 bytes; 20-window device parity; all 17 features passed.
- Both clean runs: 236/236 OK, accuracy/macro-F1 1.0, achieved 1.018 and 1.097 windows/s.
- External hotspot outage: 40/40 OK; resumed at seq 6, new LWT and same-board/model reconnect.
- Alert recovery: 60/60 OK; activate after 3 faults (2.625 s), clear after 5 healthy (5.578 s).
- Limitations: single board, replay only, no continuous acquisition or final test; independent healthy-clock evidence remains unavailable.

DELIVERY_SHA256SUMS.txt verifies the report and refreshed packages. Each archive has an internal SHA256SUMS.txt. The earlier PC-only report is historical, not the current technical submission. See docs/PROGRESS2_REPORT_REVISION_20261220.md for the before/after audit.
