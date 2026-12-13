# G0 open decisions — A/B/C sign by W1 D2

**Current Progress 2 disposition: requester accepted on 14 December 2026.** See `PROGRESS2_REQUESTER_ACCEPTANCE.json` and `PROGRESS2_ACCEPTANCE.md`. The older open-decision text below is retained as history; its working-policy/contract pending state is superseded for local Progress 2 delivery by the explicit requester instruction. No B/C or instructor signature is asserted; G6/final-test controls remain in force.

**Historical status: open.** Update 13 December 2026: Progress 2 D1-D8 is now supplied, including runtime counters, fault cases and the scale-factor requirement. The new Progress 1 report documents a native ESP-IDF v6.1 board test and adopts a literature-supported but provisional healthy 48 kHz preprocessing policy. `ml.prepare` follows that explicit working scenario while preserving the old input manifest and earlier D3 statuses (including unresolved R12 under the newer harmonic test). Healthy `confirmed_fs_hz` remains empty. No automatic script result or supplied report substitutes for A/B/C runtime sign-off.

The laptop implementation and host MQTT experiments are described in `docs/PROGRESS2_PC_GUIDE.md`. `contracts/protocol_v2_draft.md` is a separate versioned proposal, because the old v1 reserved field did not carry Progress 2's scale factor and strict next-seq handling did not resolve a terminal missing window. v2 proposes scale=1, isolated magic/topics, explicit SKIP, and pre-END grace. Migration and the near-zero parity tolerance need all three approvals. No signed contract or real-board gate is claimed.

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
