# Progress 2 requester acceptance - 14 December 2026

Decision: P2-ACCEPT-20261214. Status: REQUESTER ACCEPTED FOR PROGRESS 2.

The user explicitly instructed completion and acceptance of outstanding Progress 2 items 2-5. This records that authorization and closes the local working-decision approval requirement. It does not create signatures for other members or course staff. The older unanimity workflow is waived for this local Progress 2 acceptance at the requester's instruction; formal institutional/team signatures are not claimed.

## Accepted data policy

Healthy: assume 48 kHz, apply the existing anti-alias FIR 4:1 conversion to 12 kHz. Faults: retain the working 12 kHz policy. Split by recording before windowing; train on 0/1 HP, validate on 2 HP; normalization is fitted on training only. Existing model, normalization, arrays and recorded results are unchanged. Historical pending flags describe the state when those artifacts were created. Current acceptance is this sidecar decision.

This is an accepted processing assumption, not an independent acquisition-clock measurement. Healthy confirmed_fs_hz remains empty. The original manifest and previous R05/R12 diagnostics are preserved. The official CWRU normal page lists load/speed/downloads without an explicit healthy Fs value; the general download page lists both 12k and 48k DE acquisition. These pages do not uniquely prove the Fs of each local healthy waveform.

Sources checked: https://engineering.case.edu/bearingdatacenter/normal-baseline-data and https://engineering.case.edu/bearingdatacenter/download-data-file .

## Accepted working interface

Protocol v2: 64-byte header + 2048 raw float32LE samples; 8256 bytes total; scale=1.0; CRC-32/ISO-HDLC excluding bytes 56-59; random neutral UUIDv4 identifiers. START/SKIP/END, initial send plus 3 retries, 2 s matching-result timeout and 5 s pre-END drain. Preserve the frozen class order, 17 feature formulas and train-only normalization. Host timings remain distinct from genuine device timings.

Device parity: absolute difference <= max(1e-5, 0.01 * abs(PC feature)). Measured evidence passes all 17 features and all 20 classes. Alert: 3 of last 5 nonhealthy valid predictions; clear after 5 consecutive healthy; never count missing/rejected/duplicates as healthy.

## Reviewed evidence and boundaries

Physical ESP32 checks pass 20-window parity, 236-window validation, 20-window faults/LWT/reconnect and 118-window alert sequence. The JSON record binds the accepted model, normalization, PC codec and firmware feature/parser hashes. Clean throughput is 1.018 windows/s at a requested 5, retained as a measured limitation.

Requester / Member A approval is recorded. B/C/instructor approvals are not recorded. No final 3 HP access, G6 freeze, V2-V5 comparison or course acceptance is implied. The physical board photo remains a separate outstanding artifact.
