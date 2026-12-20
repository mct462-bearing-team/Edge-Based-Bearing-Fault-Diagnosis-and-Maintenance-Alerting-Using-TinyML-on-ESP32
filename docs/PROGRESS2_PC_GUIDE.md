# Progress 2 PC implementation and hand-off

This implementation follows the newly supplied 15-page Progress 1 report.
The requester accepted the processing assumption and v2 working interface
on 14 December 2026, decision P2-ACCEPT-20261214. Separate B/C/instructor
signatures and independent original healthy-clock proof are not asserted. It does not declare a G0/G1/G2/G3 pass. Original PDFs, private source
manifest, raw files, v1 feature mathematics and prior D3 evidence are preserved.

## What changed from the earlier A work

- The old private manifest records 12 kHz even for healthy data. Those entries
  remain provenance only. `ml.prepare` explicitly adopts the new report's
  working scenario: healthy assumed 48 kHz, Kaiser FIR 4:1 decimation; faulty
  working 12 kHz. Healthy `confirmed_fs_hz` stays empty. `master_manifest.csv`
  retains previous D3 statuses, including unresolved R12, rather than erasing
  conflicting methods. An accepted source-rate disposition is still needed.
- A single pipeline validates SHA/channel/count, splits by recording before
  windowing, saves raw float32 windows, separate PC-only truth keys, feature
  matrices and count checks. It regenerates all four 0 HP plots from originals.
- Normalization is fitted on 0/1 HP only; float32 constants are used unchanged
  in training, PC simulation and the B integration header. No clipping.
- V1 FP32, learning curves, 2 HP confusion matrix, per-class metrics, model
  manifest/hash, deterministic gzip size and C array are produced.
- A separate 20-window raw validation header is shuffled and label-free.
  Expected values and ground truth stay in `data/private_runs/progress2/`.
- Draft v2 adds the explicitly requested scale field and a documented SKIP
  recovery rule. It has isolated magic/topics and is not signed v1 firmware.

## Data and final boundary

Only 0/1 HP training and 2 HP validation arrays are opened. 3 HP entries are
planned from existing manifest dimensions only (237 provisional windows).
There is no `--allow-final` override. No final predictions, scores or labels
are loaded. Never use the Progress 1 report rebuild for normal Progress 2
development: it includes a historical D3 access exception that is unnecessary
here. `tools/reproduce.py` uses the sealed Progress 2 path instead.

The current scenario has 442 training and 236 validation windows. Training
class counts are [88,118,118,118], validation [59,59,59,59]. These are not
independent recording counts. One validation recording per class, fixed fault
size and outer-race position severely limit generalization claims. Perfect
validation results, if obtained, are not deployment or final-test guarantees.

## Commands (PowerShell, repository root)

Use the existing `.venv` (Python 3.11 / TensorFlow 2.14.1). No package upgrade
is needed in the inspected environment. Install `requirements-progress2.txt`
only when recreating a new environment; cache wheels before an offline demo.

```powershell
.\.venv\Scripts\python.exe -m ml.prepare --rate-policy progress1-provisional-healthy48k-fault12k-v1
.\.venv\Scripts\python.exe -m ml.train_v1
.\.venv\Scripts\python.exe tools\run_progress2_pc.py --mode clean
.\.venv\Scripts\python.exe tools\run_progress2_pc.py --mode faults --count 20
.\.venv\Scripts\python.exe tools\run_progress2_pc.py --mode alert
.\.venv\Scripts\python.exe tools\integrity_audit.py --scope pc
.\.venv\Scripts\python.exe tools\build_progress2_report.py
```

Or rebuild the complete PC chain with `python tools/reproduce.py --rebuild`.
`--smoke` runs ten host windows and checks existing full-run evidence without
replacing the 236-window baseline summary. All replays generate fresh UUIDv4s.
The model/config/feature hashes link outputs; retraining invalidates old runs
until replay/audit is repeated. Raw source files are never modified.

## Run modes and what they prove

| Mode | Actual execution | What remains unproved |
| --- | --- | --- |
| clean | 236 validation raw windows over real loopback MQTT, Python features and real V1 TFLite on host | ESP32 features, timing, RAM/flash and Wi-Fi |
| faults | 20 windows; corrupt, incomplete, skipped seq, future seq, cached duplicate, host disconnect/LWT/reconnect | Real-board fragment parsing and recovery |
| alert | Healthy 2 HP then outer-race 2 HP; same real PC model and measured host arrival times | Real-device alert delay |

The loopback-only test broker and minimal MQTT client use Python's standard
library. No Mosquitto, paho or Streamlit was installed on the inspected PC.
`pc.mqtt` can connect to a separately installed local Mosquitto broker; that
external-broker path needs a later integration check. `pc.test_broker` is
only a loopback fixture. The separate `pc.local_broker` supports authenticated
lab LAN tests, QoS 0/1, retained status and LWT. It does not claim TLS, QoS 2
or durable persistence.

Clean replay shuffles recording blocks with fixed seed, preserving offsets
inside blocks and resetting PC alert state privately. `pc.schedule --order
windows` also supports full validation-window shuffle. The alert experiment
does not reset at the healthy-to-fault transition. The proposed rule is 3 of
last 5 nonhealthy, clearing after 5 consecutive healthy. Missing/invalid
messages and outage do not clear it. No threshold search or freeze is claimed.

## Dashboard

```powershell
.\.venv\Scripts\python.exe -m pc.dashboard
```

Open `http://127.0.0.1:8501/`. It reads the latest run's public SQLite database
only. A completed run is shown as completed, never a live green diagnosis.
The default view follows the latest run automatically. A fixed run can also
be selected using `--database runs/.../public.sqlite`. Panels cover status,
prediction/confidence, history, counts, alert, separate timings, counters and
throughput. Host simulation is prominently labelled; device timing is null.

`pc.collector` can independently collect a future device run using `--run-id`
and an external broker, into a different public database. Do not start it as a
second writer to replay's embedded collector database.

## Files and privacy

| Path | Purpose | Share policy |
| --- | --- | --- |
| `ml/prepare.py`, `ml/normalization.py`, `ml/train_v1.py` | A pipeline | Source code |
| `models/common/` | Ordered normalization constants | B hand-off |
| `models/V1/` | Exact FP32 model, hash/size manifest and C header | B hand-off |
| `data/processed/progress2/` | Prepared arrays, master manifest and parity raw header | Ignored; local only |
| `data/private_runs/progress2/` | Labels, provenance keys and expected parity outputs | Private PC evaluator only |
| `runs/progress2/` | Raw run capture, public DB, private per-window CSV and key | Ignored; local only |
| `docs/evidence/progress2/` | Sanitized aggregates/plots | Report evidence |
| `deliverables/progress2_pc/` | Report and sanitized reproducibility package | No raw data or keys |
| `output/progress2/B_Integration_Kit.zip` | 20 raw windows + model/constants | Private local hand-off; not Git |

Runtime replay reads only the neutral schedule/raw samples and private
boundary positions. The answer key is created by a separate private preparation
process and read only by a separate evaluator process after replay. The fake
edge reads the model, normalization and incoming packets, never the key.

## Real ESP32 completion

The new Progress 1 report documents ESP-IDF v6.1, ESP32-D0WD-V3 revision v3.1,
160 MHz and 4 MiB. The genuine new UART capture confirms the same working
CPU/flash configuration and identifies the exact model and firmware ELF.
The native `MCT462-board-check-idf` project is not in this checkout; the older
Arduino diagnostic is retained as historical source, not the current runtime.
Historical measurement evidence is retained. The 20 December live captures and bench photograph are now available; exact module markings are not readable in the bench photo.

Actual device experiments now completed on `esp32-e08cfe5df634`:

- 20/20 parity classes agree; all 17 measured features pass the declared tolerance.
- Full 2 HP validation: 236 OK, no missing/rejected; accuracy/macro-F1 1.0.
- Fault run: 17 OK, 2 rejected, 1 deliberately missing; actual LWT offline and
  reconnect observed; duplicate/out-of-order handling verified.
- Alert sequence: 59 healthy + 59 fault; no false alert; trigger on third fault
  window, 2.844 actual seconds from first fault send.
- Clean feature median/p95: 55.544/62.031 ms; inference: 1.180/1.945 ms.
- Clean achieved throughput: 1.018 windows/s at requested 5 windows/s. This is
  the measured transport rate, not continuous 12 kHz acquisition proof.

Run `python tools/audit_device_evidence.py` to check identities/source hashes
and these saved experiments. This technical audit does not sign team gates.
The measured report is `deliverables/progress2_pc/MCT462_Progress2_Technical_Report.pdf`.

The new `firmware/` project implements the 17 features in C++17, float32
normalization and genuine TFLite Micro inference. It includes bounded MQTT
fragment assembly, cached duplicate handling, START/SKIP/END control, device
counters, retained LWT, reconnect and UART parity/configuration commands.
Native Windows checks compare 246 windows (10 synthetic and 236 validation)
and exercise 15 packet cases. These checks are explicitly host evidence.

Run in normal Windows PowerShell with the USB board connected:

```powershell
powershell -ExecutionPolicy Bypass -File tools\flash_and_measure.ps1 -Port COM7
```

The script builds, records size, flashes and captures 20 real parity windows.
It stops on a genuine failing exit code; SDK stderr warnings do not abort it.
`tools/compare_parity.py` checks the exact 20 IDs and requires a real device
identity, features, prediction and timings. Results are saved under
`runs/device/` and sanitized aggregates under `docs/evidence/progress2/`.
The presence of firmware source is not a successful device measurement.

After genuine parity passes, configure and run the three real MQTT checks:

```powershell
.\.venv\Scripts\python.exe tools\run_all_device_checks.py --setup --port COM7
```

Enter SSID/password locally in that console and use a 2.4 GHz Wi-Fi network.
Both PC and ESP32 need to reach the PC's Wi-Fi IPv4 address. Credentials are
kept in ignored local configuration and never compiled into firmware. If
Windows asks about Python network access, allow the intended private network.
The command runs clean validation, fault/reconnect and alert checks, retaining
a dashboard at `http://127.0.0.1:8502/`. Keep its console open to review it.
Use `docs/REPORT_SCREENSHOTS.md` for the evidence capture list. The actual camera photograph is now S02 in `screenshots/20261220/`.

A/B/C approval remains required before declaring shared-contract gates.
`integrity_audit.py --scope full` also includes later V2-V5/G6 work and cannot
be used as a Progress 2-only checklist.

## Current requester acceptance and archive views

The explicit user instruction accepts the outstanding Progress 2 processing,
protocol and tolerance decisions; see docs/decisions/PROGRESS2_ACCEPTANCE.md
and its hash-bound JSON record. Historical run/preparation flags retain their
as-produced pending state. This sidecar is the current decision. Original
manifest and confirmed_fs_hz are unchanged; 3 HP remains sealed until G6.

Run tools/start_evidence_review.ps1 from ordinary PowerShell to serve the
read-only archived evidence views on http://127.0.0.1:8503/capture_pages/.
Screenshots of those pages are explicitly archived log/measurement views,
not original live terminal sessions. No test result is simulated or replaced.

## 20 December 2026 follow-up

Use the physical board and its existing V1 firmware. Configure local credentials with `tools/setup_device_network.py`; do not share them. Start the dashboard in a separate PowerShell window:

```powershell
.\.venv\Scripts\python.exe -m pc.dashboard --port 8502
```

Open `http://127.0.0.1:8502/?view=full`. In another window run the clean repeat, then reconfigure for a dedicated 2.4 GHz hotspot and run the external interruption. Disable only the dedicated hotspot when prompted, leave USB power connected, wait for the new matching LWT and restore the hotspot when prompted.

```powershell
.\.venv\Scripts\python.exe tools\run_device_validation.py --mode clean --port COM7 --rate 5 --configure-device
.\.venv\Scripts\python.exe tools\setup_device_network.py
.\.venv\Scripts\python.exe tools\run_device_validation.py --mode physical-outage --port COM7 --rate 5 --configure-device
.\.venv\Scripts\python.exe tools\run_device_validation.py --mode alert-recovery --port COM7 --rate 5
```

The last two modes are separate tests, not the historical UART-commanded `faults` or healthy-to-fault `alert` modes. Physical outage pauses at sequence 6; new specific-device MQTT offline/online events are required before resumption. Recovery uses 20/20/20 distinct 2 HP windows without a reset; the PC collector must activate on the third fault and clear on the fifth healthy. Software and hardware evidence are kept separate. See `device_physical-outage_summary.json`, `device_alert-recovery_summary.json` and the `20261220_manifest.json` screenshot index. Full clean timing, throughput and end-to-end latency use the saved private evaluator, not estimates from the dashboard.
