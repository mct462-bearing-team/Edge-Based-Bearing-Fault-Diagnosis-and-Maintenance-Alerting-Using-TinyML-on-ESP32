# G0 open decisions — A/B/C sign by W1 D2

**Status: open.** Progress 1 supplied the recording-selection and sampling-evidence rules (D2-D3). The selected 0.007-inch, outer-race-at-6-o'clock subset meets the selection minimum. Runtime error handling referenced as Additional Technical Requirements IV has not been independently supplied. Extended sampling diagnostics support 14 conditional rate choices; R05 and R12 remain unresolved. Neither user-supplied rates nor website headings replace D3 evidence. The current report and submission include these results; no runtime contract is signed by this evidence update.

| Decision | Proposed starting point | Required sign-off evidence |
| --- | --- | --- |
| Packet | 64-byte header + 2,048 float32LE samples at 12 kHz; CRC-32/ISO-HDLC | Offsets/CRC coverage and `123456789` test vector; A/B/C approval |
| Runtime privacy | Random UUIDv4 run/window IDs, neutral seq; no label/split/filename in MQTT | Schema and packet capture scan |
| Features | Ordered 17-feature spec with explicit FFT scaling, epsilon and tolerances | Ten synthetic golden vectors; A/B approval |
| JSON and topics | `contracts/protocol_v1.md`, `contracts/run_v1.md`, `contracts/schemas/` are proposed canonical paths | Migrate C's earlier `schemas/` and `docs/contracts/` references; one authoritative copy |
| Run control | START/END, 2 s matching-result timeout, three retries after initial send, 5 s END grace | Ten-window and duplicate/outage tests |
| Class mapping | Four indices: Healthy, Inner-race, Outer-race, Ball; exact order still to confirm | A model manifest, B output schema, C display map agree |
| Split and normalization | Recording-level 0/1 HP train, 2 HP validation, 3 HP final; training-only mean/std | A private manifest evidence and audit |
| Alert and replay | Shuffle recording blocks, chronological windows inside; PC-only boundary reset | 2 HP validation rule and no boundary on MQTT |
| Course brief sharing | Do not commit the PDF until course staff permission is confirmed | Written decision recorded here or in a linked issue |
| Freeze | G6 at W3 D5; no 3 HP results before it | A/B/C signatures, hashes, `final-frozen` tag |

Create a `contract/v1` PR with actual contract files. Each change needs a version bump, migration/test impact and explicit A, B and C approval. This document records pending decisions and does not replace the signed contracts.
