"""Generate deterministic synthetic windows; no CWRU data or runtime labels."""

import hashlib
import json
import zlib
from pathlib import Path

import numpy as np

from ml.feature_reference import FEATURE_NAMES, FS, N, features

OUTPUT = Path(__file__).resolve().parents[1] / "fixtures" / "golden"


def waveforms():
    t = np.arange(N, dtype=np.float64) / FS
    noise = np.empty(N, dtype=np.float64)
    state = 462
    for i in range(N):
        state = (1664525 * state + 1013904223) & 0xFFFFFFFF
        noise[i] = (state / 0xFFFFFFFF) * 2 - 1
    impulse = np.zeros(N)
    impulse[N // 2] = 1
    return (
        ("zero", np.zeros(N)),
        ("dc", np.full(N, 0.25)),
        ("sine_375hz", np.sin(2 * np.pi * 375 * t)),
        ("two_tone", 0.7 * np.sin(2 * np.pi * 750 * t) + 0.3 * np.sin(2 * np.pi * 2250 * t)),
        ("impulse", impulse),
        ("ramp", np.linspace(-1, 1, N)),
        ("alternating", np.where(np.arange(N) % 2, -1.0, 1.0)),
        ("low_amplitude", 1e-4 * np.sin(2 * np.pi * 500 * t)),
        ("high_amplitude", 4 * np.sin(2 * np.pi * 1500 * t)),
        ("deterministic_noise", noise),
    )


def generate(output=OUTPUT):
    output.mkdir(parents=True, exist_ok=True)
    records = []
    payloads = []
    for index, (name, values) in enumerate(waveforms(), 1):
        raw = np.asarray(values, dtype="<f4").tobytes()
        payloads.append(raw)
        records.append({
            "fixture_id": f"fixture-{index:02d}", "waveform": name,
            "offset_bytes": (index - 1) * N * 4,
            "payload_sha256": hashlib.sha256(raw).hexdigest(),
            "payload_crc32_iso_hdlc": f"{zlib.crc32(raw):08X}",
            "expected_features": features(np.frombuffer(raw, dtype="<f4")).tolist(),
        })
    binary = b"".join(payloads)
    (output / "windows.bin").write_bytes(binary)
    manifest = {
        "status": "provisional_G0_synthetic_only",
        "sample_count_per_window": N, "sample_rate_hz": FS,
        "sample_format": "float32 little-endian", "feature_names": FEATURE_NAMES,
        "crc_scope": "payload_only; packet header and CRC coverage await G0 approval",
        "windows_sha256": hashlib.sha256(binary).hexdigest(), "fixtures": records,
    }
    (output / "expected.json").write_text(json.dumps(manifest, indent=2) + "\n", encoding="utf-8")
    return manifest


if __name__ == "__main__":
    print(generate()["windows_sha256"])
