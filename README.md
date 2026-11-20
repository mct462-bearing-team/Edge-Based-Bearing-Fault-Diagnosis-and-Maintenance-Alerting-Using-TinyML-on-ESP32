# MCT462 — Edge-Based Bearing Fault Diagnosis on ESP32

Ain Shams University, Mechatronics Engineering, Fall 2026. This private repository is the working space for the four-week project. The system will replay raw CWRU drive-end windows from a PC through local Mosquitto to one ESP32, which computes 17 features and runs TinyML inference. A PC evaluator keeps the answer key private.

**Current status:** Member A's feature reference, synthetic fixtures, data inventory and Progress 1 reporting pipeline are implemented. Sixteen CWRU files are available locally and excluded from Git. No trained diagnosis model or device benchmark is claimed. Progress 1 supplies the recording-selection rules; shared runtime contracts still require G0 agreement.

## Progress 1 deliverables

The technical report, signal figures, split counts, sanitized per-recording manifest and sampling evidence are in [deliverables/milestone1](deliverables/milestone1/). The [report](deliverables/milestone1/MCT462_Progress1_Report.pdf) contains the supplied team names/IDs and a physical ESP32 measurement section. The board diagnostic and run instructions are in [firmware/board_check](firmware/board_check/).

The report uses the extended D3 diagnostic: fourteen recordings have conditional physical-model support (eleven at 12 kHz, three at 48 kHz); R05 and R12 remain unresolved. D4 uses the per-recording supported rates for native windows. D5 distinguishes exact source-window counts from known/partial 12 kHz preparation counts. Hardware readings and the real screenshot still require the connected board. The matching submission ZIP is available in both `deliverables/milestone1/` and local `output/milestone1/`.

With the private manifest and raw data in place, install `requirements-milestone1.txt`, run `python tools/build_milestone1.py`, then `python tools/verify_milestone1.py`. Final-data waveform access is limited to the requested D3 sampling diagnostic; no final classifier evaluation or tuning is performed. Complete private manifests, raw data and original course PDFs remain local; only sanitized deliverables are published.

Member A's week-one synthetic fixtures, provisional Python feature reference and private-manifest validator are described in [the A status note](docs/WEEK1_A_STATUS.md). They are PC-side preparation, not a signed G0 contract or a real ESP32 G1 pass.

## Extended D3 sampling diagnostic

[confirm_fs.py](confirm_fs.py) compares the original harmonic decision with equal-duration missing-fundamental checks, full-record 1x-5x relative errors/prominence, missing-RPM speed-range stability, Welch roll-off, duration and supporting peer speeds. Install `requirements-d3.txt`, then run `python confirm_fs.py --publish-dir docs/evidence/d3` with the private manifest and raw recordings. Full private outputs stay in ignored `output/d3/`; [sanitized evidence](docs/evidence/d3/) includes the numeric manifest, six-case comparison, 300 dpi figure, 106-word paragraph and run instructions.

The extended rules support eleven recordings at 12 kHz and three at 48 kHz. All ten previously accepted choices remain unchanged. Two remain unresolved: one missing-RPM recording supports stable speed-range peaks under both hypotheses; one relative harmonic error advantage is 1.956, below the declared 2.0 margin. Duration and roll-off rescale with the candidate Fs and cannot supply independent timing proof. The missing-fundamental model is explicitly conditional because real sub-shaft vibration is possible. No filename/web sampling-rate table is consulted, and unresolved recordings are not resampled.

The integrated Progress 1 report and submission bundle have been updated with these results. Earlier review-named local submissions are removed after verification. D1 hardware evidence and the two unresolved D3 cases remain explicit in the current report.

## Start here

1. Open this Git checkout. New team members can clone to a short Windows path (see [Windows quick start](docs/GETTING_STARTED.md)).
2. Read [the shared hand-off](docs/handoffs/handoff_00_github_setup.pdf) and your own [member hand-off](docs/handoffs/README.md).
3. Open the [G0 decisions](docs/decisions/G0_OPEN_DECISIONS.md). A, B, and C start in parallel on W1 D1; sign the packet, feature, JSON, and run contracts by W1 D2.
4. Use short role branches `a/*`, `b/*`, `c/*`; use `contract/*` for shared contracts. Request one other member's review. A/B/C must explicitly approve a contract change.
5. Do not treat a simulator, placeholder classifier, or green bootstrap check as evidence of a real ESP32 or model gate.

| Week | Required gates | Key output |
| --- | --- | --- |
| W1 | G0, G1 | Signed contracts; ten raw-window PC → ESP32 → evaluator loop |
| W2 | G2, G3 | 17-feature parity; clean V1 on 2 HP; basic dashboard/midterm |
| W3 | G4, G5, G6 | V2–V5; fault/outage evidence; signed freeze |
| W4 | G7, G8 | One 3 HP final run per frozen variant; report and offline reproduction |

## Responsibilities and boundaries

- **A — Data/ML:** recording-level split, golden vectors, Python features, train-only normalization, V1–V5 exports.
- **B — Firmware:** ESP-IDF, packet parser, 17 edge features, TFLM, counters, recovery, device measurements.
- **C — IoT/testing:** local broker, replay, private evaluator, collector/dashboard, alerts, fault tests, audit, frozen runs.

Keep the parent course-material files as reference material. This folder is the Git clone. The course brief is **not committed** until sharing permission is confirmed. Raw `.mat` files, processed windows, private labels/answer keys, Wi-Fi passwords, local config, raw run logs, and final-test per-window results must never enter Git. Use ignored `configs/local.toml` for your own source-folder path. The four-page brief is the course authority; the PDFs are work plans; signed G0 contracts become the implementation contract.

The six required checks are: fully offline/free; ground truth on the PC only; split recordings before windowing with training-only normalization; same board/config/replay for V1–V5; raw windows to the edge; and **measured** raw/gzip/deployed size plus median/p95 timing. Do not open 3 HP results before G6 freeze.

See [repository layout](docs/REPO_LAYOUT.md), [hand-offs](docs/handoffs/README.md), and [dependency matrix](docs/handoffs/handoff_dependency_matrix.pdf). CI currently checks only bootstrap hygiene and PDF hashes. It does **not** certify feature parity, model accuracy, the six integrity constraints, or device behavior; add those tests as implementation lands.
