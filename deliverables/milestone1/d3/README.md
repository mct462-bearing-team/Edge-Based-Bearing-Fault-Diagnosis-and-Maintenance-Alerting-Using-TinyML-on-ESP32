# Extended D3 evidence

This is a diagnostic package, not a completed milestone submission. The extended physical-model checks support 14 of 16 selected recordings: eleven faulty recordings at 12 kHz and three healthy recordings at 48 kHz. All ten v1 accepted choices remain unchanged. R05 and R12 retain empty confirmed-rate fields.

- R05: no recorded RPM; both sampling hypotheses contain stable, prominent peaks inside the declared motor-speed range. A duration near ten seconds favors one hypothesis heuristically, but duration and roll-off are both scaled by the assumed rate and cannot independently decide it.
- R12: the 12 kHz hypothesis has much stronger prominence, but its full-record summed-error advantage is about 1.956, below the declared 2.0 margin. Supporting peer speeds do not override that failed primary criterion.

R01 is supported by the requested missing-fundamental model, which assumes that the first prominent line is shaft-related and that competing lower lines are not genuine sub-shaft motion. R09 is supported by a unique stable speed-range line under a declared 1720-1800 RPM physical prior; no other file's RPM is substituted. R08 and R16 pass the twofold relative error/prominence test with own-RPM 1x agreement. These are conditional physical inferences, not independent acquisition-clock measurements.

Use the generated paragraph and figure together. The integrated Progress 1 PDF and submission ZIP now use this diagnostic. They also update D4 native-rate axes and distinguish exact source counts from partial 12 kHz preparation counts in D5. R05/R12 remain unresolved; D1 still requires real ESP32 measurements. Superseded local review submissions are removed after verification of the replacement.

Reproduce from the repository root using the pinned `requirements-d3.txt`, then:

```powershell
.\.venv\Scripts\python.exe confirm_fs.py --manifest data/recordings.csv --data-dir data/raw --out output/d3 --duration 10 --candidates 12000 48000 --rpm-range 1720 1800 --margin 2 --publish-dir docs/evidence/d3
```

Raw MAT files, source filenames and the complete private manifest are excluded from this directory. R01-R16 are report identifiers, not runtime MQTT identifiers. Final-recording access is confined to the explicitly requested D3 diagnostic, without classifier training, model selection or diagnosis evaluation.
