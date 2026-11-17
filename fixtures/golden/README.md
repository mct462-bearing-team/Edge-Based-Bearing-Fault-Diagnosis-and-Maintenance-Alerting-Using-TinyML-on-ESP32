# Member A synthetic golden fixtures — provisional G0

`windows.bin` contains ten consecutive little-endian float32 windows of 2,048 samples each at 12 kHz. Each window begins at `offset_bytes` in `expected.json`. The JSON contains the ordered 17 Python feature values, payload SHA-256 and payload-only CRC-32/ISO-HDLC. No CWRU recording, fault label or answer key is present.

Regenerate from the repository root with `python -m ml.generate_golden`, then run `python -m unittest discover -s tests -v`. The SHA-256 of the concatenated binary is recorded in `expected.json`.

**Provisional:** B and C must approve the feature formulas, tolerances, packet header and CRC coverage at G0. The CRC here covers only each raw payload. It is not a signed packet CRC. These fixtures prove repeatable PC calculations; they do not establish ESP32 parity or pass G1.
