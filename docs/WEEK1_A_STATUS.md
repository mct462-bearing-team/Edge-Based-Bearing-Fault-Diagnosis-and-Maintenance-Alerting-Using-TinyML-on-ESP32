# Member A — week 1 hand-off status

## Progress 1 update on 20 November 2026

Progress 1 D2 confirms that one consistent fault size per class and a constant outer-race position are sufficient. The current sixteen-file subset meets those selection rules. The report builder now produces the team sheet, D3 rate audit, D4 signal plots, D5 counts, D6 diagram/feature rationales, local complete manifest, and sanitized shared outputs in `deliverables/milestone1/`. The physical board check source is ready; the actual readings and screenshot require a connected board.

The D3 audit uses three disjoint blocks and an RPM-anchored eight-harmonic check. Twelve faulty recordings support 12 kHz under the stated assumptions. All four healthy recordings pass both 12/48 kHz hypotheses; two also lack their own RPM scalar. Their rate confirmation remains blank. The report records these limits rather than declaring a false complete D3. No classifier sees final-test data; the all-recording signal diagnostic is limited to the sampling evidence explicitly requested for Progress 1.

## Available now

- `ml/feature_reference.py`: provisional ordered 17-feature Python reference for finite 2,048-sample float32 windows at 12 kHz. It uses the proposed symmetric Hann window and unnormalized real FFT with DC excluded.
- `ml/generate_golden.py` and `fixtures/golden/`: ten deterministic synthetic raw windows with expected feature arrays, raw-payload SHA-256 and payload-only CRC-32 values. The fixture ID contains no class or recording identity.
- `ml/inventory_mat.py`: validates a private source-backed manifest, HP split and duplicate source hashes. Optional MAT inspection reads only training and validation samples; it deliberately skips final-test sample arrays.
- `data/recordings.example.csv`: header-only template. Real filenames, labels, source hashes and paths belong in ignored `data/recordings.csv`.
- `tests/test_week1_a.py`: repeatability, 17-feature shape and finite zero behavior, CRC vector and corruption, manifest split and duplicate checks.
- `.venv` environment: Python 3.11.9 with verified NumPy/SciPy/pytest and TensorFlow/TFMOT/TFLite synthetic train-prune-convert-infer smoke test. Direct pins and transitive lock file are committed; the environment itself is ignored.

## Still required to complete G0/G1

1. Obtain the course's Additional Technical Requirements I and IV. On 17 November 2026, sixteen official CWRU recordings were downloaded locally (8 train, 4 validation, 4 final; 70,056,712 bytes). The ignored manifest passes class/load coverage, split and hash checks. Training/validation DE samples are finite; final samples remain unopened. The healthy sampling rate is user-confirmed at 12 kHz, not independently stated on the baseline source page. Selection and mapping await G0 sign-off.
2. A, B and C approve and version the packet layout, exact CRC coverage, feature formulas/tolerances, class mapping and run schemas in a `contract/*` PR. The fixture payload CRC is not a packet CRC.
3. B confirms that all ten windows parse and that the 17 computed values meet agreed tolerances on the real ESP32. C replays the ten windows with neutral runtime IDs and matches the responses. Until then G1 remains open.

## Run locally

From the repository root: `python -m ml.generate_golden`, `python -m pytest -q tests`, then `python tools/check_bootstrap.py`. For real data, copy the CSV header to ignored `data/recordings.csv`, add source-backed rows, and run `python -m ml.inventory_mat --manifest data/recordings.csv --require-coverage`. After 0/1/2 HP files are available, add `--inspect-nonfinal data/raw`. Do not open 3 HP sample arrays before G6 freeze.
