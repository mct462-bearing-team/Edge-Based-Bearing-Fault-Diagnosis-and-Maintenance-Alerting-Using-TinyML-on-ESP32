# Member A local environment and week-one reproduction

For Progress 1, install `requirements-milestone1.txt` in the project virtual environment, then run `python tools/build_milestone1.py` and `python tools/verify_milestone1.py`. The private CWRU files and `data/recordings.csv` are required only for this local end-to-end report generation. Synthetic sampling-rate tests under `tests/test_sampling_rate.py` run in CI without private data; they cover 12/48 kHz references, ambiguity, invalid inputs and noise. The D3 diagnostic does not evaluate or tune a classifier on 3 HP data.

The project checkout is location-independent. On the inspected Windows machine, Python 3.11.9 was used. A local ignored `.venv` was created with `python -m venv .venv`. Direct package pins are in `requirements-a-week1.txt`; install with `.venv/Scripts/python.exe -m pip install -r requirements-a-week1.txt`. Do not commit the environment directory or any private source path.

Run from the repository root:

```powershell
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe tools\smoke_a_environment.py
.\.venv\Scripts\python.exe -m ml.generate_golden
.\.venv\Scripts\python.exe -m pytest -q tests
.\.venv\Scripts\python.exe tools\check_bootstrap.py
```

Synthetic fixture SHA-256 for `fixtures/golden/windows.bin`: `5f8054ed22f663c4a03e4878d7947c508ac5028ad2ac90d6601c404710e7a93a`. This hash is for the 10 raw float32 windows, not a CWRU dataset or an ESP32 packet. The JSON contains per-window SHA-256 and payload CRC values.

Verified on 17 November 2026: Python 3.11.9, NumPy 1.26.4, SciPy 1.11.4, pytest 8.3.5, TensorFlow 2.14.1 and TensorFlow Model Optimization 0.8.0 in `.venv`. `pip check` found no broken requirements. Four tests passed. The synthetic 17-input/4-output model trained, underwent one pruning step, converted to TFLite and ran through the PC interpreter; output file size was 2,288 bytes. The full transitive environment is recorded in `docs/environment-a-lock.txt`. No real data or hardware gate has been tested.
