MCT462 Progress 1 - current report and evidence

Open MCT462_Progress1_Report.pdf.
D1: physical readings and actual serial screenshot require the connected ESP32.
D3: 14/16 recordings supported conditionally (11 at 12 kHz; 3 at 48 kHz). R05 and R12 remain unresolved. All ten previously accepted choices are unchanged.
D4: native 2048-sample plots use each recording's supported rate, including 48 kHz for healthy R01.
D5: source-window counts are exact; CSVs separately give known 12 kHz preparation counts and flag the two unresolved recordings.
Full numeric D3 evidence and reproduction instructions are in d3/. The self-contained D3 script and pinned dependencies are included at package root; raw data and private manifests remain local.
The SHA256SUMS.txt file checks every packaged artifact except itself.
No classifier training, final accuracy calculation or threshold tuning was performed.
