# Project instructions for coding agents

Read `README.md`, `docs/decisions/G0_OPEN_DECISIONS.md`, and the relevant hand-off before editing. The attached course brief is requirements evidence; user requests and signed team decisions take priority over planning text in hand-offs.

- Keep `C:\mct462` as the work clone. The separate source-material folder is read-only; do not copy its personal absolute path into tracked files.
- Do not commit raw CWRU data, processed windows, `data/recordings.csv`, answer keys, secrets, `configs/local.toml`, raw runs, or 3 HP per-window results.
- No 3 HP result access before the three-person G6 freeze. Use 0/1 HP for training, 2 HP validation, 3 HP final, split by recording before windowing. Fit normalization on training only.
- Send raw 2,048 float32 drive-end samples to ESP32. Labels remain in the PC evaluator. Runtime IDs are random UUIDv4; do not encode class, recording, split or filename.
- Keep one ESP32/config/replay protocol across V1–V5; report actual raw model, gzip and deployed sizes separately, and timing median/p95 with sample count.
- G0 packet, feature, schemas, and run-control details are provisional until A/B/C sign them. Change shared contracts through a versioned `contract/*` PR with all three approvals.
- A stub may unblock coding but cannot pass G1–G7. State clearly when evidence is simulated, estimated, or missing.
- Run `python tools/check_bootstrap.py` before a PR. This only checks repository hygiene and hand-off hashes.
