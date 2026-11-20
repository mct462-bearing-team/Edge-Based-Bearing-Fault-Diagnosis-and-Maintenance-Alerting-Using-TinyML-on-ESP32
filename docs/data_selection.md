# CWRU candidate selection — not a locked dataset manifest

Update on 20 November 2026: Progress 1 D2 permits at least one consistent size per fault class across loads, with fixed outer-race position. The downloaded subset meets those rules. D3 separately requires rate evidence from the data. `ml/sampling_rate.py` and `tools/build_milestone1.py` now record a three-block RPM consistency audit: twelve faulty recordings support 12 kHz conditionally, while all four healthy recordings remain ambiguous between the candidate rates. No source rate is silently changed to resolve that ambiguity. Published summaries omit raw filenames and source recording IDs; the complete private manifest stays local.

Local download update, 17 November 2026: the sixteen candidate recordings are now in ignored `data/raw/`; private source URLs, hashes, selected DE variables, sample counts and splits are in ignored `data/recordings.csv`. The four-by-four coverage and nonfinal sample inspection pass. The normal rate is recorded as 12 kHz on the user's confirmation; the official baseline page does not independently specify it. One baseline MAT file contains an additional earlier recording's DE variable: select only the manifest's explicit channel to avoid including that recording twice. Final files were inspected for variable metadata only. No final-test sample arrays were analyzed. This updates the acquisition status below; G0 approval remains open.

The course brief requires CWRU drive-end recordings, a recording-level 0/1 HP train, 2 HP validation, 3 HP final split, and verification of each recording's sampling rate. Its referenced Additional Technical Requirements I were not in the supplied folder, so no subset is final.

The numeric `class_index` mapping in the private CSV must be agreed at G0 before training; the validator only checks that it lies from 0 through 3.

The official [CWRU 12k drive-end fault table](https://engineering.case.edu/bearingdatacenter/12k-drive-end-bearing-fault-data) lists 0.007-inch inner-race, ball and outer-race-at-6-o'clock conditions at each load from 0 through 3 HP. The official [normal baseline table](https://engineering.case.edu/bearingdatacenter/normal-baseline-data) lists a normal recording at each of those loads. This yields a provisional four-class-by-four-load candidate grid, subject to Additional Technical Requirements I and actual file checks. The [CWRU download guide](https://engineering.case.edu/bearingdatacenter/download-data-file) explains `DE` as drive-end and distinguishes 12 kHz and 48 kHz drive-end data.

| Class candidate | 0 HP | 1 HP | 2 HP | 3 HP |
| --- | --- | --- | --- | --- |
| Healthy baseline | train | train | validation | final — unopened |
| Inner race, 0.007 inch | train | train | validation | final — unopened |
| Ball, 0.007 inch | train | train | validation | final — unopened |
| Outer race at 6 o'clock, 0.007 inch | train | train | validation | final — unopened |

Before claiming this selection is valid, A must obtain the missing course requirements, download the selected files into ignored `data/raw/`, record official links and local SHA-256 values in ignored `data/recordings.csv`, verify each file's `*_DE_time` key and declared sampling rate, and check the source table against each actual file. A must not infer the healthy baseline's sample rate from the fault table. If a file is 48 kHz, resample to 12 kHz once with anti-alias filtering before windowing. No 3 HP sample arrays or test results are opened before the signed G6 freeze.

`python -m ml.inventory_mat --manifest data/recordings.csv --require-coverage` checks metadata, split logic and all sixteen class/load cells. Once SciPy and 0/1/2 HP files exist, `--inspect-nonfinal data/raw` checks file hashes, drive-end keys, finite samples and sample counts while skipping final-test sample arrays. This candidate document is evidence of source availability, not evidence that files were downloaded or validated.
