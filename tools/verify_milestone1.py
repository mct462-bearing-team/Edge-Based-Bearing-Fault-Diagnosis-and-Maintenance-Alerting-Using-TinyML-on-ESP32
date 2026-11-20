"""Verify report integrity and restrict final-signal reads to the D3 audit."""
import csv
import hashlib
import zipfile
from pathlib import Path
from unittest.mock import patch

import pymupdf
import build_milestone1 as build


def main():
    manifest = build.ROOT / 'data/recordings.csv'
    before = hashlib.sha256(manifest.read_bytes()).hexdigest()
    actual_loadmat = build.loadmat
    reads = []
    auditing = False
    audit_fn = build.sampling_audit
    def restricted_audit(rows):
        nonlocal auditing
        auditing = True
        try: return audit_fn(rows)
        finally: auditing = False
    def guarded_load(path, *args, **kwargs):
        path = Path(path).resolve()
        if 'final' in path.parts and not auditing:
            raise AssertionError('Final-test sample read outside D3 diagnostic')
        if not kwargs.get('variable_names'):
            raise AssertionError('Expected an explicitly selected variable')
        reads.append((path,tuple(kwargs['variable_names']),auditing))
        return actual_loadmat(path, *args, **kwargs)
    with patch.object(build, 'loadmat', guarded_load), patch.object(build.confirm_fs,'loadmat',guarded_load), patch.object(build,'sampling_audit',restricted_audit):
        build.main()
    assert sum('final' in p.parts for p,keys,inside in reads) == 8
    outside=[(p,keys) for p,keys,inside in reads if not inside]
    assert len(outside)==4 and all('train' in p.parts and keys[0].endswith('_DE_time') for p,keys in outside)
    assert before == hashlib.sha256(manifest.read_bytes()).hexdigest()
    assert build.window_count(2047) == 0
    assert build.window_count(2048) == 1
    assert build.window_count(4095) == 1
    assert build.window_count(4096) == 2
    rows = list(csv.DictReader((build.OUT/'manifest_milestone1.csv').open(encoding='utf-8-sig')))
    assert len(rows) == 16
    assert all(r['fs_evidence'] for r in rows)
    assert sum(bool(r['confirmed_fs_hz']) for r in rows)==14
    assert sum(r['confirmed_fs_hz']=='12000' for r in rows)==11
    assert sum(r['confirmed_fs_hz']=='48000' for r in rows)==3
    assert {r['report_id'] for r in rows if not r['confirmed_fs_hz']}=={'R05','R12'}
    assert all(int(r['raw_window_count']) == int(r['sample_count'])//2048 for r in rows)
    for r in rows:
        if r['confirmed_fs_hz']:
            assert int(r['target_sample_count'])==build.prepared_length(int(r['sample_count']),int(r['confirmed_fs_hz']))
            assert int(r['target_window_count'])==int(r['target_sample_count'])//2048
        else:
            assert not r['target_sample_count'] and not r['target_window_count']
    counts = list(csv.DictReader((build.OUT/'split_counts.csv').open(encoding='utf-8-sig')))
    assert len(counts) == 12 and sum(int(r['recordings']) for r in counts) == 16
    pdf = pymupdf.open(build.OUT/'MCT462_Progress1_Report.pdf')
    assert len(pdf) == 8
    text = '\n'.join(page.get_text() for page in pdf)
    for value in ['23P0409', '23P0405', '23P0413', 'Fourteen', '1.956', '42.67', 'D6']:
        assert value in text, value
    assert 'Review draft' not in text
    shared=list(csv.DictReader((build.PUBLISH/'manifest_summary.csv').open(encoding='utf-8-sig')))
    assert len(shared)==16 and 'file_name' not in shared[0] and 'source_url' not in shared[0]
    for line in (build.PUBLISH/'SHA256SUMS.txt').read_text().splitlines():
        expected,name=line.split('  ',1)
        assert hashlib.sha256((build.PUBLISH/name).read_bytes()).hexdigest()==expected
    package=build.OUT/'MCT462_Progress1_Package.zip'
    assert package.read_bytes()==(build.PUBLISH/package.name).read_bytes()
    with zipfile.ZipFile(package) as archive:
        assert archive.testzip() is None
        expected_names={line.split('  ',1)[1] for line in (build.PUBLISH/'SHA256SUMS.txt').read_text().splitlines()}
        assert set(archive.namelist())==expected_names|{'SHA256SUMS.txt'}
        assert not any(name.endswith('.mat') or name=='data/recordings.csv' for name in archive.namelist())
        for line in archive.read('SHA256SUMS.txt').decode().splitlines():
            expected,name=line.split('  ',1)
            assert hashlib.sha256(archive.read(name)).hexdigest()==expected
    print('PASS: 16 manifest rows, 14 supported rates, 2 unresolved, native/target counts and ZIP hashes verified; final-signal reads restricted to D3; input manifest unchanged')


if __name__ == '__main__': main()
