# Member A — week 1 hand-off status

## Current Progress 2 implementation (13 December 2026)

Week-one feature mathematics and ten synthetic fixtures are reused unchanged.
The laptop pipeline, normalization, V1 export, private parity key and PC tools
are now implemented; see `docs/PROGRESS2_PC_GUIDE.md`. The new Progress 1 report's
explicit provisional healthy48k/fault12k working policy is separate from the
older D3 diagnostics below. The old private CSV is not rewritten. Real-board
parity/device timing, source-rate acceptance and three-person contracts remain
open; host results do not close G1-G3. No 3 HP waveform is loaded by Progress 2.

## Progress 1 update on 20 November 2026

Progress 1 D2 confirms that one consistent fault size per class and a constant outer-race position are sufficient. The current sixteen-file subset meets those selection rules. The report builder now produces the team sheet, D3 rate audit, D4 signal plots, D5 counts, D6 diagram/feature rationales, local complete manifest, and sanitized shared outputs in `deliverables/milestone1/`. The physical board check source is ready; the actual readings and screenshot require a connected board.

The canonical D3 audit is `confirm_fs.py`: equal-duration harmonic/sub-shaft checks, full-record relative errors and prominence, speed-range stability without borrowed RPM, duration and Welch roll-off diagnostics. Fourteen rates have conditional support (eleven at 12 kHz, three at 48 kHz); R05 and R12 remain unresolved. D4 uses supported native rates and D5 separates stored-source counts from known/partial 12 kHz preparation counts. The report and submission ZIP match these results. No classifier sees final-test data; all-recording waveform access is restricted to the explicitly requested D3 diagnostic.

## Available now

- `ml/feature_reference.py`: provisional ordered 17-feature Python reference for finite 2,048-sample float32 windows at 12 kHz. It uses the proposed symmetric Hann window and unnormalized real FFT with DC excluded.
- `ml/generate_golden.py` and `fixtures/golden/`: ten deterministic synthetic raw windows with expected feature arrays, raw-payload SHA-256 and payload-only CRC-32 values. The fixture ID contains no class or recording identity.
- `ml/inventory_mat.py`: validates a private source-backed manifest, HP split and duplicate source hashes. Optional MAT inspection reads only training and validation samples; it deliberately skips final-test sample arrays.
- `data/recordings.example.csv`: header-only template. Real filenames, labels, source hashes and paths belong in ignored `data/recordings.csv`.
- `tests/test_week1_a.py`: repeatability, 17-feature shape and finite zero behavior, CRC vector and corruption, manifest split and duplicate checks.
- `.venv` environment: Python 3.11.9 with verified NumPy/SciPy/pytest and TensorFlow/TFMOT/TFLite synthetic train-prune-convert-infer smoke test. Direct pins and transitive lock file are committed; the environment itself is ignored.

## Still required to complete G0/G1

1. Complete G0 selection/mapping sign-off and obtain any remaining runtime requirements IV. Progress 1 supplies D2's selection rules. Sixteen official recordings are local (8 train, 4 validation, 4 final); coverage, split and source hashes pass. Earlier user-entered rate metadata is provenance only; processing uses D3 evidence. Final waveforms have been accessed only for the authorized D3 diagnostic; final classifier evaluation remains sealed.
2. A, B and C approve and version the packet layout, exact CRC coverage, feature formulas/tolerances, class mapping and run schemas in a `contract/*` PR. The fixture payload CRC is not a packet CRC.
3. B confirms that all ten windows parse and that the 17 computed values meet agreed tolerances on the real ESP32. C replays the ten windows with neutral runtime IDs and matches the responses. Until then G1 remains open.

## Run locally

From the repository root: `python -m ml.generate_golden`, `python -m pytest -q tests`, then `python tools/check_bootstrap.py`. Inventory uses `python -m ml.inventory_mat --manifest data/recordings.csv --require-coverage`; `--inspect-nonfinal data/raw` skips final waveforms. `python tools/verify_milestone1.py` rebuilds and checks the report while guarding final-waveform access to D3. No final classifier evaluation before G6 freeze.
