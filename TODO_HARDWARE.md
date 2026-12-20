# TODO for team (needs hardware / confirmation)

Run from the project root in PowerShell. Use your actual serial port (COM7 is example). Do not open final 3 HP data or apply protocol changes without the required team approvals.

## Existing commands — run with connected board
1. Photograph physical ESP32, module and bench setup (S02), label board/module and cabling. Photograph manually; no script can establish this.
2. Capture genuine terminal/Serial Monitor/build screenshots. Use:
   powershell -ExecutionPolicy Bypass -File tools\flash_and_measure.ps1 -Port COM7
   .\.venv\Scripts\python.exe tools\run_all_device_checks.py --setup --port COM7
   The latter opens the live dashboard at http://127.0.0.1:8502/?view=full. Capture in-progress clean, active alert, completed state. Keep run ID / model / firmware identity, status and timing in image.
3. Regenerate archive pages from actual stored logs:
   .\.venv\Scripts\python.exe tools\build_capture_pages.py
   .\.venv\Scripts\python.exe tools\capture_dashboard_archives.py
   The second is an archived reconstruction, not a live capture. If headless Edge cannot run, use browser DevTools > Capture full size screenshot on the locally served page. Do not replace a genuine image by a simulated measurement.
4. Reaudit existing device evidence:
   .\.venv\Scripts\python.exe tools\audit_device_evidence.py

## Experiments requiring additional test implementation (not run)
- All-236 UART parity: current flash/session pipeline uses 20 diagnostic raw windows. First add a non-final-only streamed parity harness, then run the regular flash/session commands above against the new harness and compare all 236 using tools/compare_parity.py. Do not claim the present 20-window command measures all 236.
- Physical Wi-Fi outage: current fault run command is UART-commanded; implement an externally triggered physical-outage test hook, then power off/unplug access point, restore it and capture broker status/sequence recovery. Current command is only the UART-commanded control test:
  .\.venv\Scripts\python.exe tools\run_device_validation.py --mode faults --port COM7 --rate 5
- Fault-to-healthy alert clear, inner-race and ball runs: extend the nonfinal schedule generator to support these explicitly, then run:
  .\.venv\Scripts\python.exe tools\run_device_validation.py --mode alert --port COM7 --rate 5
  Current alert mode is healthy then outer race only; no clear-after-five measurement claimed.
- Pipelined transport: create an isolated experimental versioned contract branch and add bounded in-flight replay/receiver handling, then run rate sweep at 5 / 5.86 / 10 windows/s using the new experimental command. Current stop-and-wait sequence constraints do not support this test; do not claim it by raising rate alone.
- Production build without raw-window diagnostic asset: add a separate diagnostic-assets-off build configuration in an isolated branch, then run:
  powershell -ExecutionPolicy Bypass -File tools\flash_and_measure.ps1 -BuildOnly
  The existing build includes diagnostic raw windows and is not production size. Record actual size and DRAM/IRAM separately.
- Obtain signatures B/C/instructor and confirm actual submission date and instructor name. Do not invent signatures.
- Place the exact supplied university images at pc/static/logos/ainshams_foe.png and pc/static/logos/uel.png. Existing assets were extracted from baseline and are not the exact newly attached images.

## Final rebuild
.\.venv\Scripts\python.exe tools\build_progress2_report.py
.\.venv\Scripts\python.exe tools\package_progress2.py
.\.venv\Scripts\python.exe -m pytest -q
.\.venv\Scripts\python.exe tools\check_bootstrap.py
