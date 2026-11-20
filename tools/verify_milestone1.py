"""Verify the local report pipeline without permitting final-test sample reads."""
import csv
import hashlib
from pathlib import Path
from unittest.mock import patch

import pymupdf
import build_milestone1 as build


def main():
    manifest = build.ROOT / 'data/recordings.csv'
    before = hashlib.sha256(manifest.read_bytes()).hexdigest()
    actual_loadmat = build.loadmat
    reads = []
    def guarded_load(path, *args, **kwargs):
        path = Path(path).resolve()
        if 'final' in path.parts:
            raise AssertionError('Final-test sample array read attempted')
        if not kwargs.get('variable_names'):
            raise AssertionError('Expected an explicitly selected variable')
        reads.append(path)
        return actual_loadmat(path, *args, **kwargs)
    with patch.object(build, 'loadmat', guarded_load):
        build.main()
    assert len(reads) == 4 and all('train' in p.parts for p in reads)
    assert before == hashlib.sha256(manifest.read_bytes()).hexdigest()
    assert build.window_count(2047) == 0
    assert build.window_count(2048) == 1
    assert build.window_count(4095) == 1
    assert build.window_count(4096) == 2
    rows = list(csv.DictReader((build.OUT/'manifest_milestone1.csv').open(encoding='utf-8-sig')))
    assert len(rows) == 16
    assert all(not r['confirmed_fs_hz'] and r['fs_evidence'] for r in rows)
    assert all(int(r['raw_window_count']) == int(r['sample_count'])//2048 for r in rows)
    counts = list(csv.DictReader((build.OUT/'split_counts.csv').open(encoding='utf-8-sig')))
    assert len(counts) == 12 and sum(int(r['recordings']) for r in counts) == 16
    pdf = pymupdf.open(build.OUT/'MCT462_Progress1_Review_Draft.pdf')
    assert len(pdf) == 7
    text = '\n'.join(page.get_text() for page in pdf)
    for value in ['23P0409', '23P0405', '23P0413', 'Not confirmed from the data', '355', 'D6']:
        assert value in text, value
    print('PASS: 16 manifest rows, 12 count cells, 7 PDF pages, 4 training-only waveform reads, no final waveform reads, original manifest unchanged')


if __name__ == '__main__': main()
