# Prompt for Claude: final report design and repository organization

> Historical planning prompt only. Superseded by the 20 December live follow-up, current README, revised report and TODO_HARDWARE. Do not regenerate old ZIPs or treat completed captures as missing.

Copy everything below into Claude Code after opening this repository.

---

You are working on the latest main branch of:
https://github.com/mct462-bearing-team/Edge-Based-Bearing-Fault-Diagnosis-and-Maintenance-Alerting-Using-TinyML-on-ESP32

Improve the presentation, navigation and organization of the completed MCT462
Progress 2 work. Deliver a polished academic technical report and a clear,
professional repository. Complete the work and verify the results; do not stop
at recommendations. Preserve all scientific findings and measured artifacts.

Read AGENTS.md, README.md, docs/PROGRESS2_PC_GUIDE.md,
docs/PROGRESS2_HANDOFF_AR.md, docs/REPORT_SCREENSHOTS.md,
docs/decisions/PROGRESS2_ACCEPTANCE.md and its JSON decision record first.
Then review tools/build_progress2_report.py, docs/evidence/progress2/,
contracts/, firmware/, ml/, pc/, models/ and the existing repository layout.

## Authoritative starting point

- Current report: deliverables/progress2_pc/MCT462_Progress2_Technical_Report.pdf
  (28 pages before your formatting changes).
- Editable report generator: tools/build_progress2_report.py. Improve the
  generator so the final PDF is reproducible, rather than manually patching
  the PDF or delivering an unrelated outline.
- Current complete package and screenshots ZIP are in that same directory.
- Actual ESP32: esp32-e08cfe5df634, ESP32-D0WD-V3 rev 3.1, 160 MHz, 4 MiB flash.
- V1 model SHA-256:
  db673226aecdb2c50548f3afcf4f7f3721a091e9ce71c8138f46a1fba98d2c35
- 20/20 physical-device parity classes agree; all 17 measured features pass
  abs(device-PC) <= max(1e-5, 0.01*abs(PC)).
- Full 2 HP validation: 236 OK, zero missing/rejected, accuracy and macro-F1 1.0.
- Fault experiment: 20 expected, 17 OK, 2 rejected, 1 deliberately missing;
  actual LWT offline/reconnect, duplicate and out-of-order evidence exists.
- Alert: 59 healthy followed by 59 fault windows, zero false alerts, third
  fault-window trigger, 2.844 observed seconds.
- Clean median/p95 feature time: 55.544/62.031 ms; inference: 1.180/1.945 ms.
  Actual transport throughput is 1.018 windows/s at requested 5 windows/s.
  Never describe the requested rate as achieved or claim continuous acquisition.
- Raw TFLite: 6788 bytes; gzip: 5350 bytes; deployed diagnostic app: 1243936
  bytes. Model size and full firmware size must remain separate.

Use the JSON/CSV evidence as the authority if a rounded value differs.
Do not retrain, resample again, flash hardware, run new experiments or tune the
alert/model just to improve the report. This task concerns presentation and
safe organization of existing work.

## Report requirements

1. Create a coherent academic document with a restrained, consistent visual
   theme, readable typography, aligned margins, clean headings, appropriate
   white space, page numbers, running headers/footers and consistent units.
   Use the real team names/IDs only where supported by the source material.
   Preserve the distinction between planned responsibilities and actual work.
2. Add an automatically generated, clickable Table of Contents with accurate
   final page numbers. Add an automatically generated Table/List of Figures
   and a List of Tables. Use multi-pass PDF generation as needed. No guessed
   page numbers, manual placeholder lists or broken PDF bookmarks.
3. Number chapters, subsections, figures, screenshots, tables and appendices
   consistently. Every indexed figure/table must have a visible matching
   caption and correct page reference. Reference important evidence in the
   narrative. Define abbreviations and technical terms once in simple English.
4. Organize the main report around problem/objectives, system architecture,
   Progress 1 reconciliation, data/split/preprocessing policy, 17 features and
   normalization, V1 training/export, firmware and MQTT protocol, evaluation,
   parity/timing/memory, faults/recovery, dashboard/alerts, limitations,
   acceptance record, reproduction and future work. Preserve all substantive
   content and provenance. Separate the PC host experiments from real ESP32
   measurements visually and in captions.
5. Put long logs, detailed parity tables, twenty UUID measurements, packet
   samples and the complete evidence capture set in clearly labelled
   appendices. Keep the main narrative focused. Avoid repeated findings,
   unnecessary blank areas, orphan headings, clipped images and unreadably
   small screenshots. Preserve full-resolution original captures separately.
6. Distinguish evidence types accurately. S06 includes actual live clean-run
   dashboard captures. The completed alert dashboard is a completed-run view.
   S01/S03/S04/S04b/S05/S07/S08/S09/S10/S11 archive screenshots are real browser
   captures of views of saved genuine logs/measurements, NOT original live
   terminal screenshots or new measurements. Never generate fake terminal
   images, erase archive/simulation labels or alter numbers in screenshots.
7. Keep P2-ACCEPT-20261214 accurate: the requesting user accepted the healthy
   48 kHz -> FIR 4:1 -> 12 kHz working assumption and v2/tolerance for local
   Progress 2. Independent healthy acquisition-clock proof is not established;
   confirmed_fs_hz remains empty. Separate B/C/instructor signatures are not
   recorded. Do not invent them or promote this to a signed G0/G6/course gate.
   Historical pending/draft fields are capture-time provenance; the sidecar
   decision is the current requester acceptance.
8. Keep the perfect controlled-subset validation result in context: one 2 HP
   recording per class, correlated windows, fixed fault configuration, no
   final 3 HP metrics or industrial generalization claim. The actual physical
   board/module photo is still missing; do not generate a substitute.

## Repository organization

- Review the latest remote main before editing. Work on a dedicated branch
  and preserve unrelated changes. Provide a concise PR with validation.
  Publication may use an isolated reviewed snapshot, leaving the original
  laptop checkout with uncommitted copies of the same work. Prefer a fresh
  checkout of published main. Compare hashes before changing Git state; do
  not reset/delete the original working copy or its ignored private data.
- Make README.md a clear landing page: project overview, architecture,
  current measured status, quick-start commands, directory map, links to the
  final report/screenshots/model/contracts, reproduction and remaining work.
- Improve docs/ navigation and add an evidence/artifact index. Clearly
  separate current deliverables from historical Progress 1 material and old
  drafts. Prefer links/indexes and targeted documentation moves over a
  disruptive reorganization of working runtime code.
- Preserve the ml/, pc/, firmware/, models/ and fixtures/ runtime paths unless
  a move is necessary and fully verified. These tools use repository-relative
  paths, and the evidence/acceptance records bind exact artifact paths/hashes.
- Do not silently change bytes, line endings or paths of accepted model,
  normalization, feature reference, protocol codec, firmware source, original
  screenshots or measured JSON/CSV evidence. These are hash-bound artifacts.
  Formatting a frozen source file can invalidate an acceptance/source hash.
  If a necessary move affects provenance, preserve the historical records and
  document the migration; never rewrite old evidence to claim a fresh test.
- Keep source, generated report outputs, public sanitized evidence and
  instructions clearly distinguished. Archive obsolete deliverables or
  remove stale links carefully, without deleting the only original.
- Never commit raw CWRU files, prepared arrays, raw runs, private evaluator
  keys, data/recordings.csv, local settings/passwords, managed SDK components,
  generated firmware raw-window headers, build caches or temporary previews.
  Inspect ZIP contents as well as ordinary files. Do not change permissions
  or publish private data. All 3 HP data/results remain sealed until a genuine
  three-person G6 freeze; this formatting task grants no final-data access.

## Verification and deliverables

- Run the repository tests, tools/check_bootstrap.py and checks that can run
  without private data. In a clean public checkout, explain which private
  reproduction/device audits require the original local data/logs. Do not
  mark them passed merely because they could not be run.
- Render the final PDF and inspect every page. Verify TOC, List of Figures,
  List of Tables, bookmarks, captions and page references against the final
  document. Check every README/internal link after any move.
- Regenerate the final complete package, separate screenshot ZIP and all
  affected checksum manifests; verify ZIP integrity and exclusions. Preserve
  accepted scientific measurements and original image files byte-for-byte.
- Deliver the final PDF, editable generator/source, final packages, improved
  README/docs indexes and a short change/validation summary. Explain remaining
  real limitations. Do not claim a new experiment, broader approval or fixed
  throughput when you only reformatted existing evidence.
