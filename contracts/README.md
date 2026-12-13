# Contracts — pending G0

Progress 2 adds `features_v1.json` (same mathematics with units/settings), a
strict result schema under `schemas_v2_draft/`, and `protocol_v2_draft.md`.
They remain draft. v2 is isolated from v1: explicit scale field, new magic/topics,
SKIP gap handling and pre-END grace. Review its migration notes and obtain all
three approvals before treating it as a firmware implementation contract.

A/B/C must sign the canonical protocol, run-control, feature and JSON schemas.
The v1 paths in the original hand-offs are historical proposals, not files that
can be assumed present. See `docs/decisions/G0_OPEN_DECISIONS.md`.

## Current Progress 2 decision

The requester explicitly accepted the tested v2 working interface, feature
order and parity tolerance on 14 December 2026, P2-ACCEPT-20261214. See
protocol_v2_draft.md (legacy filename retained) and
../docs/decisions/PROGRESS2_ACCEPTANCE.md. This is the requesting user's
approval; separate B/C/instructor signatures and G6/final-test access are
not asserted. Packet bytes and feature mathematics are unchanged.
