# Protocol v2: requester-accepted Progress 2 working contract

Status: **REQUESTER ACCEPTED FOR PROGRESS 2** on 14 December 2026, decision `P2-ACCEPT-20261214`. The filename retains its historical draft suffix to preserve existing links. The actual packet bytes, feature mathematics, model and normalization are unchanged. Real ESP32 parity, size, validation, faults/LWT/recovery and alert experiments have passed.

The requesting user explicitly accepted outstanding Progress 2 decisions and waived the separate unanimity workflow for this local delivery. This records the requester's approval; it does not assert B/C signatures or instructor approval. The 3 HP/G6 freeze remains sealed. See `docs/decisions/PROGRESS2_REQUESTER_ACCEPTANCE.json`.

## Why a separate version

Progress 2 D5 explicitly requests a scale factor. The v1 proposal called
bytes 60-63 reserved. v2 makes them float32LE scale=1.0, changes magic/version
and isolates topics under `mct462/v2/`. A v1 parser must reject v2 packets.
The paired PC/device v2 implementation has been tested and is accepted for this Progress 2 delivery.

| Offset | Format | Value / purpose |
| --- | --- | --- |
| 0-3 | bytes | `MCT2` |
| 4 | u8 | 2 |
| 5 | u8 | flags=0 |
| 6-7 | u16LE | header bytes=64 |
| 8-23 | UUID bytes | random RFC4122 UUIDv4 run ID |
| 24-39 | UUID bytes | random RFC4122 UUIDv4 window ID |
| 40-43 | u32LE | neutral 0-based seq |
| 44-45 | u16LE | sample count=2048 |
| 46 | u8 | format=1, IEEE754 float32LE |
| 47 | u8 | reserved=0 |
| 48-51 | u32LE | sampling rate=12000 Hz |
| 52-55 | u32LE | payload bytes=8192 |
| 56-59 | u32LE | CRC-32/ISO-HDLC |
| 60-63 | float32LE | scale=1.0; reject all other values in this version |
| 64-8255 | 2048 float32LE | finite raw DE samples in source amplitude units |

CRC covers bytes 0-55 + 60-8255 (everything except the CRC field).
Reflected polynomial 0xEDB88320; init/xorout 0xffffffff;
ASCII `123456789` check=CBF43926. No labels, filenames, HP, split or block
markers are encoded in IDs, headers, control or input topics.

## Topics and run control

Prefix `mct462/v2/`. MQTT 3.1.1 QoS 1, application idempotency; no persistent
session assumption. `control`, `ack`, `window`, `receipt`, `result`, `health`
are not retained. `status` is retained; configure offline LWT before CONNECT.

START contains action, run_id, variant=V1, model_sha, expected_count. ACK must
confirm action/run/model. Repeat START with same active ID is idempotent.
Only one active run is allowed. Initial send plus three retries; wait 2 s for
a matching valid **result**, not merely a receipt. Exact duplicate packet
resends cached result with no second inference. Reused identity with different
raw bytes is corrupted. Future seq is rejected as out_of_order.

**Explicit gap resolution proposal:** after bounded retries or a terminal
rejection, PC sends SKIP(run_id,seq,reason). It acknowledges only the current
unaccepted seq and advances next_seq without increasing accepted_unique.
This prevents one missing seq from deadlocking all following windows under
strict stop-and-wait. Duplicate SKIP is idempotent. This behavior is accepted by the requester for Progress 2; it was absent from the older hand-off. Late packets for skipped
positions are out_of_order and cannot become extra predictions.

PC drains late/cached results for a 5 s grace before END. END seals the run,
acknowledges and reports missing_final=max(0,expected_count-accepted_unique).
The pre-END grace ordering differs from the old v1 proposal and is explicit
here and covered by the requester acceptance record.

Counters: accepted_unique, rejected (sum of primary rejects), incomplete,
corrupted, duplicate, out_of_order, missing_final. A rejected arrival increments
only one of incomplete/corrupted/out_of_order. Duplicate isn't rejected and
doesn't infer again. PC counts attempts, unique results, rejected outcomes,
missing outcomes, duplicate results and invalid results independently.

Result fields: schema_version=2, execution, run_id, window_id, seq, variant,
model_sha, class_index 0..3, confidence 0..1, feature_us, normalize_us,
inference_us. For `execution=esp32`, stage times must be finite nonnegative
device measurements. For `host_simulation`, these three fields **must be null**;
only host_feature_us/host_normalize_us/host_inference_us may report PC timings.
`pc.store.validate_result` is the executable strict result-field/type check.

Rejection receipts carry accepted=false/reason; IDs recovered from a failed
CRC are explicitly untrusted rejection hints and never scored predictions.
Control errors and malformed inputs cannot invoke the model.

## Replay order and alerts

`blocks` shuffles validation recording blocks with a fixed seed and preserves
chronological offsets inside each. Alert resets happen privately on PC at
block boundaries, never on MQTT. `windows` is also available for a fully
shuffled Progress 2 replay. `alert` is the separate controlled healthy -> one
fault-recording experiment and deliberately does not reset at that transition.

The accepted Progress 2 alert triggers with >=3 nonhealthy among the last <=5 valid
predictions; clears after 5 consecutive valid healthy predictions. Missing,
rejected, duplicates and outage do not count as healthy. Validation evidence
is produced but the rule is not claimed optimized or frozen.

## Acceptance and signature record

- Requesting user / Member A: explicit approval recorded in this conversation.
- Separate B/C signatures: not recorded or imputed.
- Instructor approval: not recorded or imputed.
- Local Progress 2 acceptance: granted by requester instruction.
- Formal G0/G6 signatures and final-test access: not granted by this record.
