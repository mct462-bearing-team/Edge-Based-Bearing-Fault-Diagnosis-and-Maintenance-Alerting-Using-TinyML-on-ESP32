"""Validate private source metadata; never open 3 HP final-test samples.

original_sample_rate_hz is legacy provenance, not a processing authority.
Progress 2 uses ml.prepare's explicit policy/enriched derived manifest. Never
silently interpret the old healthy 12000 entries as independently confirmed.
"""
import argparse
import csv
import hashlib
from pathlib import Path

FIELDS = ("recording_id", "file_name", "source_url", "source_evidence", "source_sha256", "channel_key", "original_sample_rate_hz", "target_sample_rate_hz", "hp", "class_index", "fault_diameter", "fault_location", "split", "sample_count", "notes")
SPLIT = {0: "train", 1: "train", 2: "validation", 3: "final"}


def validate_manifest(path):
    with Path(path).open(newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        if tuple(reader.fieldnames or ()) != FIELDS:
            raise ValueError("manifest header differs from recordings.example.csv")
        rows = list(reader)
    if not rows:
        raise ValueError("manifest has no recordings")
    ids, hashes = set(), set()
    for row in rows:
        name = row["recording_id"].strip()
        sha = row["source_sha256"].lower()
        hp, rate, target, cls = (int(row[k]) for k in ("hp", "original_sample_rate_hz", "target_sample_rate_hz", "class_index"))
        if not name or name in ids or sha in hashes:
            raise ValueError("missing or duplicate recording ID/hash")
        ids.add(name); hashes.add(sha)
        if hp not in SPLIT or row["split"] != SPLIT[hp]:
            raise ValueError(f"invalid HP/split: {name}")
        if rate not in (12000, 48000) or target != 12000 or cls not in range(4):
            raise ValueError(f"invalid rate/class: {name}")
        if len(sha) != 64 or any(c not in "0123456789abcdef" for c in sha):
            raise ValueError(f"invalid SHA-256: {name}")
        if not row["source_url"].startswith("https://") or not row["source_evidence"].strip():
            raise ValueError(f"missing source evidence: {name}")
        if not row["channel_key"].endswith("_DE_time"):
            raise ValueError(f"not a drive-end channel: {name}")
    return rows


def coverage_gaps(rows):
    """Return missing (class index, motor HP) cells in the four-by-four plan."""
    present = {(int(row["class_index"]), int(row["hp"])) for row in rows}
    return sorted({(cls, hp) for cls in range(4) for hp in range(4)} - present)


def inspect_nonfinal(rows, raw_root):
    try:
        import numpy as np
        from scipy.io import loadmat
    except ImportError as exc:
        raise RuntimeError("Install SciPy and NumPy before inspecting MAT files") from exc
    root = Path(raw_root).resolve()
    for row in rows:
        if row["split"] == "final":
            continue
        path = (root / row["file_name"]).resolve()
        if not path.is_relative_to(root) or not path.is_file():
            raise ValueError(f"missing or unsafe file: {row['recording_id']}")
        if hashlib.sha256(path.read_bytes()).hexdigest() != row["source_sha256"].lower():
            raise ValueError(f"hash mismatch: {row['recording_id']}")
        obj = loadmat(path, squeeze_me=True, variable_names=[row["channel_key"]])
        keys = [k for k in obj if k.endswith("_DE_time")]
        if row["channel_key"] not in keys:
            raise ValueError(f"DE key mismatch: {row['recording_id']}")
        values = np.asarray(obj[row["channel_key"]], dtype=np.float64).reshape(-1)
        if values.size < 2048 or not np.isfinite(values).all():
            raise ValueError(f"invalid samples: {row['recording_id']}")
        if row["sample_count"] and int(row["sample_count"]) != values.size:
            raise ValueError(f"sample count mismatch: {row['recording_id']}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--manifest", default="data/recordings.csv")
    parser.add_argument("--inspect-nonfinal", metavar="RAW_DIRECTORY")
    parser.add_argument("--require-coverage", action="store_true")
    args = parser.parse_args()
    records = validate_manifest(args.manifest)
    print(f"Validated metadata for {len(records)} recordings")
    gaps = coverage_gaps(records)
    if gaps:
        print(f"Missing class/HP cells: {gaps}")
        if args.require_coverage:
            raise SystemExit("Incomplete class/load coverage")
    if args.inspect_nonfinal:
        inspect_nonfinal(records, args.inspect_nonfinal)
        print("Inspected train/validation samples; final samples unopened")
