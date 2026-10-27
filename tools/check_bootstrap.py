"""Check tracked-file hygiene and hand-off hashes. This is NOT the six-constraint audit."""
from __future__ import annotations
from hashlib import sha256
from pathlib import Path
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[1]
FORBIDDEN_PREFIXES = (
    'data/raw/', 'data/processed/', 'data/private_runs/', 'runs/',
    'firmware/build/', 'docs/course/',
)
FORBIDDEN_NAMES = {
    'data/recordings.csv', 'configs/local.toml',
    'configs/mosquitto.local.conf', 'configs/mqtt.passwd', '.env',
}
FORBIDDEN_SUFFIXES = ('.mat', '.pem', '.key', '.sqlite', '.sqlite3', '.db')
EXPECTED_PDFS = {
    'handoff_00_github_setup.pdf', 'handoff_A_data_ml.pdf',
    'handoff_B_firmware.pdf', 'handoff_C_iot_testing.pdf',
    'handoff_dependency_matrix.pdf',
}

def main() -> int:
    problems: list[str] = []
    try:
        raw = subprocess.check_output(
            ['git', 'ls-files', '-z'], cwd=ROOT, stderr=subprocess.STDOUT
        )
    except subprocess.CalledProcessError as exc:
        print(exc.output.decode(errors='replace'), file=sys.stderr)
        return 2
    tracked = [x.decode('utf-8') for x in raw.split(b'\0') if x]
    for path in tracked:
        low = path.lower()
        if (low in FORBIDDEN_NAMES or low.startswith(FORBIDDEN_PREFIXES)
                or low.endswith(FORBIDDEN_SUFFIXES) or '/secrets/' in low):
            problems.append(f'forbidden tracked path: {path}')
    manifest = ROOT / 'docs/handoffs/SHA256SUMS.txt'
    if not manifest.is_file():
        problems.append('missing docs/handoffs/SHA256SUMS.txt')
    else:
        seen = set()
        for line in manifest.read_text(encoding='utf-8').splitlines():
            if not line.strip():
                continue
            try:
                expected, name = line.split('  ', 1)
            except ValueError:
                problems.append(f'malformed hash line: {line[:60]}')
                continue
            seen.add(name)
            item = manifest.parent / name
            if not item.is_file():
                problems.append(f'missing hand-off: {name}')
            elif sha256(item.read_bytes()).hexdigest() != expected.lower():
                problems.append(f'hand-off hash mismatch: {name}')
        if seen != EXPECTED_PDFS:
            problems.append(f'hand-off set mismatch: {sorted(seen ^ EXPECTED_PDFS)}')
    if problems:
        print('\n'.join(problems), file=sys.stderr)
        return 1
    print('Bootstrap hygiene PASS: no forbidden tracked paths; 5 PDF hashes match.')
    print('This does not verify G0-G8 or the six project integrity constraints.')
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
