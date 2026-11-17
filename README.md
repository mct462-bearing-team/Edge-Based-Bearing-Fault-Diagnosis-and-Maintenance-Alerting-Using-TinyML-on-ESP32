# MCT462 — Edge-Based Bearing Fault Diagnosis on ESP32

Ain Shams University, Mechatronics Engineering, Fall 2026. This private repository is the working space for the four-week project. The system will replay raw CWRU drive-end windows from a PC through local Mosquitto to one ESP32, which computes 17 features and runs TinyML inference. A PC evaluator keeps the answer key private.

**Current status:** repository bootstrap, hand-off plans and Member A's provisional PC-side week-one preparation. No CWRU data, trained model, firmware, device benchmark, or final-test result is present. The course brief's referenced “Additional Technical Requirements I and IV” were unavailable at inspection; G0 must resolve them before the protocol becomes final.

Member A's week-one synthetic fixtures, provisional Python feature reference and private-manifest validator are described in [the A status note](docs/WEEK1_A_STATUS.md). They are PC-side preparation, not a signed G0 contract or a real ESP32 G1 pass.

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
