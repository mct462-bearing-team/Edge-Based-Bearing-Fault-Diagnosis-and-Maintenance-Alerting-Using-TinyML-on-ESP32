# Progress 2 technical report (20 December 2026)

Current deliverable: `MCT462_Progress2_Technical_Report.pdf`. Appendix H contains the genuine follow-up evidence. No new ZIP is required; existing earlier packages, if present, are historical and not the current submission. `DELIVERY_SHA256SUMS.txt` verifies the current PDF only. The older `SHA256SUMS.txt` belongs to the historical archive, not this revision.

- Train: 442 windows; 2 HP validation: 236; 3 HP final: 237 metadata-only.
- V1 raw/gzip: 6788/5350 bytes; 20-window true device parity, all 17 features passed.
- Repeat clean 236/236 OK; accuracy/macro-F1 1.0; achieved throughput 1.097 windows/s.
- External hotspot outage: 6 + 34 = 40/40 OK, LWT and same-board/model reconnect.
- Alert recovery: 60/60 OK, activate after 3 faults (2.625 s), clear after 5 healthy (5.578 s), no reset.
- Technical limitations: data replay, single board, no continuous acquisition or final test. B/C/instructor signatures and independent healthy clock proof remain outstanding.

Evidence: `docs/evidence/progress2/`; reproduction: `docs/PROGRESS2_PC_GUIDE.md`.
