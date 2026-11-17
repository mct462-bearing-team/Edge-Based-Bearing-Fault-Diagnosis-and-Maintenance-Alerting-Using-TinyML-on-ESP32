# Repository layout and owners

| Path | Owner | Purpose |
| --- | --- | --- |
| `contracts/` | A+B+C | Signed protocol, features, run control and JSON Schemas after G0 |
| `data/recordings.example.csv` | A | Tracked column template; actual `data/recordings.csv` is ignored/private |
| `data/raw/`, `data/processed/`, `data/private_runs/` | A/C | Ignored CWRU inputs, derived windows and answer keys |
| `fixtures/golden/` | A | Small synthetic label-free vectors and expected features/CRC |
| `ml/`, `models/` | A | Training/export code and measured model manifests |
| `firmware/` | B | ESP-IDF code and device tests; build output ignored |
| `iot/`, `replay/`, `collector/`, `evaluator/`, `dashboard/`, `alerts/` | C | Broker client, PC replay/evaluation, collector, UI and alert logic |
| `tools/`, `tests/` | Shared | Bootstrap and Member A environment checks plus synthetic feature, CRC and manifest tests |
| `docs/handoffs/` | Shared | Five planning PDFs and SHA256 manifest |
| `docs/decisions/`, `docs/evidence/`, `docs/report/` | Shared | G0/G6 decisions, sanitized gate evidence and report |
| `configs/local.example.toml` | Shared | Safe example; copy to ignored `configs/local.toml` |
| `runs/` | C | Ignored raw run traces, private SQLite stores and final attempts |

Create a role directory when its first implementation PR lands. Member A's fixtures and feature code remain provisional until G0 approval; no directory or hand-off PDF implies that a model, device parser or dashboard is already implemented.
