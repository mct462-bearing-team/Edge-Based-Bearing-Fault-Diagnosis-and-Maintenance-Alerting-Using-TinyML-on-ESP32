import csv
import hashlib
import json
import tempfile
import unittest
import zlib
from pathlib import Path

import numpy as np

from ml.feature_reference import FEATURE_NAMES, FS, N, features
from ml.generate_golden import generate
from ml.inventory_mat import FIELDS, coverage_gaps, inspect_nonfinal, validate_manifest


class WeekOneTests(unittest.TestCase):
    def test_features(self):
        self.assertEqual(len(FEATURE_NAMES), 17)
        self.assertTrue(np.array_equal(features(np.zeros(N)), np.zeros(17)))
        sine = np.sin(2 * np.pi * 375 * np.arange(N) / FS)
        self.assertEqual(features(sine)[13], 375)
        with self.assertRaises(ValueError):
            features(np.zeros(N - 1))
        bad = np.zeros(N); bad[3] = np.nan
        with self.assertRaises(ValueError):
            features(bad)

    def test_golden_regeneration_and_crc(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder)
            first = generate(path)
            raw = (path / "windows.bin").read_bytes()
            self.assertEqual(len(raw), 10 * N * 4)
            self.assertEqual(first, generate(path))
            self.assertEqual(raw, (path / "windows.bin").read_bytes())
            committed = Path(__file__).resolve().parents[1] / "fixtures" / "golden"
            self.assertEqual(raw, (committed / "windows.bin").read_bytes())
            self.assertEqual(json.loads(json.dumps(first)), json.loads((committed / "expected.json").read_text(encoding="utf-8")))
            for record in first["fixtures"]:
                chunk = raw[record["offset_bytes"]:record["offset_bytes"] + N * 4]
                self.assertEqual(f"{zlib.crc32(chunk):08X}", record["payload_crc32_iso_hdlc"])
                np.testing.assert_array_equal(features(np.frombuffer(chunk, dtype="<f4")), record["expected_features"])
            self.assertEqual(f"{zlib.crc32(b'123456789'):08X}", "CBF43926")
            broken = bytearray(raw[:N * 4]); broken[7] ^= 1
            self.assertNotEqual(zlib.crc32(broken), zlib.crc32(raw[:N * 4]))

    def test_recording_split_and_duplicates(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "manifest.csv"
            rows = []
            for hp, split in ((0, "train"), (1, "train"), (2, "validation"), (3, "final")):
                row = dict.fromkeys(FIELDS, "")
                row.update(recording_id=f"r{hp}", file_name=f"r{hp}.mat", source_url="https://example.org/source", source_evidence="example", source_sha256=f"{hp:064x}", channel_key="X_DE_time", original_sample_rate_hz="12000", target_sample_rate_hz="12000", hp=str(hp), class_index="0", split=split)
                rows.append(row)
            def save():
                with path.open("w", newline="", encoding="utf-8") as stream:
                    writer = csv.DictWriter(stream, fieldnames=FIELDS); writer.writeheader(); writer.writerows(rows)
            save(); self.assertEqual(len(validate_manifest(path)), 4)
            self.assertEqual(len(coverage_gaps(validate_manifest(path))), 12)
            rows[2]["split"] = "train"; save()
            with self.assertRaisesRegex(ValueError, "HP/split"):
                validate_manifest(path)
            rows[2]["split"] = "validation"; rows[3]["source_sha256"] = rows[2]["source_sha256"]; save()
            with self.assertRaisesRegex(ValueError, "duplicate"):
                validate_manifest(path)

    def test_mat_inspection_skips_final_samples(self):
        from scipy.io import savemat
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            mat = root / "train.mat"
            savemat(mat, {"X_DE_time": np.zeros((N, 1)), "OTHER_DE_time": np.ones((N, 1))})
            train = dict.fromkeys(FIELDS, "")
            train.update(recording_id="train", file_name=mat.name,
                         source_sha256=hashlib.sha256(mat.read_bytes()).hexdigest(),
                         channel_key="X_DE_time", split="train", sample_count=str(N))
            final = dict.fromkeys(FIELDS, "")
            final.update(recording_id="final", file_name="does-not-exist.mat", split="final")
            inspect_nonfinal([train, final], root)
            train["channel_key"] = "WRONG_DE_time"
            with self.assertRaisesRegex(ValueError, "DE key mismatch"):
                inspect_nonfinal([train, final], root)


if __name__ == "__main__":
    unittest.main()
