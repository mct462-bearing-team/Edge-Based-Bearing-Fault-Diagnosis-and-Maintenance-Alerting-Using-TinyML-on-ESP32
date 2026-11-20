# CWRU candidate selection — not a locked dataset manifest

Update on 20 November 2026: Progress 1 D2 permits at least one consistent size per fault class across loads, with fixed outer-race position. The downloaded sixteen-file subset meets those rules. The canonical `confirm_fs.py` audit supports fourteen conditional rate choices (eleven at 12 kHz, three at 48 kHz), leaving R05 and R12 unresolved. The report, native-rate D4 plots, source/target D5 counts and submission ZIP use these results. Published summaries omit raw filenames and source recording IDs; the complete private manifest stays local.

The recordings are in ignored `data/raw/`; source URLs, hashes, selected DE variables, counts and splits are in ignored `data/recordings.csv`. Coverage and source-hash checks pass. Earlier user-entered sampling metadata is retained for provenance and never overrides `confirmed_fs_hz`. One baseline MAT container includes an earlier recording's DE variable: use only the manifest-selected channel to avoid duplication. Final waveforms are read only for the authorized D3 sampling diagnostic, without classifier evaluation. G0 approval remains open.

The course brief requires CWRU drive-end recordings, a recording-level 0/1 HP train, 2 HP validation, 3 HP final split, and verification of each recording's sampling rate. Progress 1 supplies the subset-selection requirements; team contract approval and two rate decisions remain open.

The numeric `class_index` mapping in the private CSV must be agreed at G0 before training; the validator only checks that it lies from 0 through 3.

The official [CWRU 12k drive-end fault table](https://engineering.case.edu/bearingdatacenter/12k-drive-end-bearing-fault-data) lists 0.007-inch inner-race, ball and outer-race-at-6-o'clock conditions at each load from 0 through 3 HP. The official [normal baseline table](https://engineering.case.edu/bearingdatacenter/normal-baseline-data) lists a normal recording at each of those loads. This yields a provisional four-class-by-four-load candidate grid, subject to Additional Technical Requirements I and actual file checks. The [CWRU download guide](https://engineering.case.edu/bearingdatacenter/download-data-file) explains `DE` as drive-end and distinguishes 12 kHz and 48 kHz drive-end data.

| Class candidate | 0 HP | 1 HP | 2 HP | 3 HP |
| --- | --- | --- | --- | --- |
| Healthy baseline | train | train | validation | final — classifier sealed |
| Inner race, 0.007 inch | train | train | validation | final — classifier sealed |
| Ball, 0.007 inch | train | train | validation | final — classifier sealed |
| Outer race at 6 o'clock, 0.007 inch | train | train | validation | final — classifier sealed |

For later 12 kHz preparation, supported 48 kHz recordings require anti-alias filtering and 4:1 resampling before windowing. The report's D4 uses native source windows and per-recording rates; D5 separately records exact source counts and predicted target counts. Unresolved recordings are not resampled. No final classifier predictions, model selection or diagnosis metrics are accessed before G6.

`python -m ml.inventory_mat --manifest data/recordings.csv --require-coverage` checks metadata and all sixteen class/load cells. `--inspect-nonfinal data/raw` checks nonfinal signals while skipping final arrays. `python tools/verify_milestone1.py` independently checks source hashes, canonical D3 results, exact/target counts, report and package integrity, with guarded final access limited to D3.
