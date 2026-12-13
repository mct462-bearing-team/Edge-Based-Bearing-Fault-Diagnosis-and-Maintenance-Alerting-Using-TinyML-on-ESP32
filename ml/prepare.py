"""Prepare only 0/1 HP train and 2 HP validation; 3 HP is metadata-only.

The explicit Progress 1 policy is provisional: healthy 48 kHz is literature-
attributed, never silently promoted to a confirmed sample clock. Original
manifest and previous D3 evidence are preserved unchanged.
"""
import argparse
import os
import tempfile
os.environ.setdefault('MPLCONFIGDIR',os.path.join(tempfile.gettempdir(),'mct462-mpl-cache'))
import csv
import hashlib
import uuid
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from scipy.io import loadmat
from scipy.signal import resample_poly, welch

from ml.feature_reference import FS, N, features
from ml.inventory_mat import coverage_gaps, validate_manifest
from pc.common import EVIDENCE, PREP, PRIVATE, ROOT, digest, sha, write_csv, write_json

POLICY = 'progress1-provisional-healthy48k-fault12k-v1'


def prepare_recording(x, fs):
    x = np.asarray(x)
    if np.iscomplexobj(x) or x.ndim != 1 or len(x) < N or not np.isfinite(x).all():
        raise ValueError('Expected a finite real recording vector')
    if fs not in (FS, 48000):
        raise ValueError('Unsupported source rate')
    prepared = resample_poly(x.astype(np.float64), 1, 4, window=('kaiser', 5.0)) if fs == 48000 else x
    return np.asarray(prepared, dtype='<f4')


def load_nonfinal(row, raw_root):
    # This check precedes path resolution, file hashing, MAT inspection or reads.
    if row['split'] not in ('train', 'validation') or int(row['hp']) == 3:
        raise ValueError('Final samples are sealed before G6; no override in this tool')
    root = Path(raw_root).resolve()
    path = (root / row['file_name']).resolve()
    if not path.is_relative_to(root) or 'final' in [p.lower() for p in path.parts]:
        raise ValueError('Unsafe or final source path')
    if sha(path) != row['source_sha256'].lower():
        raise ValueError('Source SHA mismatch')
    obj = loadmat(path, variable_names=[row['channel_key']])
    if row['channel_key'] not in obj:
        raise ValueError('Selected DE channel absent')
    a = np.asarray(obj[row['channel_key']])
    if np.iscomplexobj(a) or sum(s > 1 for s in a.shape) > 1:
        raise ValueError('Selected DE channel is not a real vector')
    x = a.reshape(-1)
    if len(x) != int(row['sample_count']) or not np.isfinite(x).all():
        raise ValueError('Source sample count/nonfinite mismatch')
    return x


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument('--manifest', type=Path, default=ROOT/'data/recordings.csv')
    p.add_argument('--raw-root', type=Path, default=ROOT/'data/raw')
    p.add_argument('--rate-policy', required=True, choices=[POLICY])
    args = p.parse_args(argv)
    original_hash = sha(args.manifest)
    rows = validate_manifest(args.manifest)
    if coverage_gaps(rows):
        raise ValueError('Incomplete class/load coverage')
    old = {r['report_id']: r for r in csv.DictReader((ROOT/'docs/evidence/d3/manifest_summary.csv').open(encoding='utf-8-sig'))}
    PREP.mkdir(parents=True, exist_ok=True)
    PRIVATE.mkdir(parents=True, exist_ok=True)
    EVIDENCE.mkdir(parents=True, exist_ok=True)
    arrays, keys = {s: [] for s in ('train', 'validation')}, {s: [] for s in ('train', 'validation')}
    master, summaries, counts = [], [], []
    figures, reads = {}, []
    for index, row in enumerate(rows, 1):
        rid, split, cls = f'R{index:02d}', row['split'], int(row['class_index'])
        source_fs = 48000 if cls == 0 else FS
        rate_status = 'PROVISIONAL_48K_NOT_CONFIRMED' if cls == 0 else 'PROGRESS1_REPORTED_12K_SOURCE_SUPPORT'
        target_count = (int(row['sample_count']) + 3)//4 if source_fs == 48000 else int(row['sample_count'])
        item = dict(row, report_id=rid, original_manifest_rate_is_provenance_only=True,
                    source_fs_assumed_hz=source_fs if cls == 0 else '', working_source_fs_hz=source_fs,
                    confirmed_fs_hz=old[rid]['confirmed_fs_hz'] if cls != 0 else '',
                    fs_status=rate_status, previous_d3_status=old[rid]['fs_status'],
                    previous_d3_supported_fs_hz=old[rid]['confirmed_fs_hz'],
                    fs_evidence='Progress 1 report, sections 4 and 6; processing policy does not replace prior diagnostic evidence',
                    prepared_fs_hz=FS, prepared_samples=target_count, window_count=target_count//N,
                    tail=target_count % N, preprocessing='FIR polyphase Kaiser beta=5, up=1 down=4' if cls == 0 else 'identity',
                    execution='DEFERRED_G6_METADATA_ONLY' if split == 'final' else 'prepared_from_original_MAT')
        if split != 'final':
            x = load_nonfinal(row, args.raw_root)
            reads.append(rid)
            prepared = prepare_recording(x, source_fs)
            if len(prepared) != target_count:
                raise ValueError('Unexpected prepared length')
            out = PREP/f'{rid}_prepared.npy'
            np.save(out, prepared, allow_pickle=False)
            item['prepared_sha256'] = sha(out)
            if int(row['hp']) == 0:
                figures[cls] = (x, source_fs, prepared)
            for offset in range(0, len(prepared)-N+1, N):
                # A new opaque UUID for each preparation; runtime replay generates fresh UUIDs again.
                keys[split].append(dict(window_id=str(uuid.uuid4()), recording_id=rid,
                                        offset=offset, class_index=cls, split=split))
                arrays[split].append(prepared[offset:offset+N])
        master.append(item)
        summaries.append({k: item[k] for k in ('report_id','hp','class_index','split','sample_count','working_source_fs_hz','source_fs_assumed_hz','confirmed_fs_hz','fs_status','previous_d3_status','prepared_fs_hz','prepared_samples','window_count','tail','execution')})
    for split in arrays:
        windows = np.asarray(arrays[split], dtype='<f4')
        expected = sum(r['window_count'] for r in master if r['split'] == split)
        if windows.shape != (expected, N) or len({k['window_id'] for k in keys[split]}) != expected:
            raise ValueError('Window count/ID mismatch')
        np.save(PREP/f'{split}_windows.npy', windows, allow_pickle=False)
        np.save(PREP/f'{split}_features.npy', np.stack([features(w) for w in windows]), allow_pickle=False)
        # The key/labels are never put in public replay schedules or model input headers.
        write_json(PRIVATE/f'{split}_key.json', keys[split])
        np.save(PRIVATE/f'{split}_labels.npy', np.array([k['class_index'] for k in keys[split]], dtype=np.int32), allow_pickle=False)
    for split in ('train','validation','final'):
        for cls in range(4):
            selected = [r for r in master if r['split'] == split and int(r['class_index']) == cls]
            counts.append(dict(split=split, class_index=cls, recordings=len(selected), windows=sum(r['window_count'] for r in selected), status='metadata_only_deferred' if split == 'final' else 'prepared'))
    fields = list(dict.fromkeys(k for row in master for k in row))
    write_csv(PREP/'master_manifest.csv', [{k:r.get(k,'') for k in fields} for r in master], fields)
    write_csv(EVIDENCE/'manifest_summary.csv', summaries)
    write_csv(EVIDENCE/'split_counts.csv', counts)
    fig, axes = plt.subplots(4, 2, figsize=(10, 9), constrained_layout=True)
    for cls, (_, _, prepared) in figures.items():
        w = prepared[:N]
        axes[cls, 0].plot(np.arange(N)/FS*1000,w,lw=.7)
        axes[cls, 1].plot(np.fft.rfftfreq(N,1/FS),np.abs(np.fft.rfft(w))/N,lw=.7)
        axes[cls,0].set(title=f'Class {cls}, 0 HP',xlim=(0,N/FS*1000),ylim=(-4,4),xlabel='Time (ms)',ylabel='Source unit')
        axes[cls,1].set(xlim=(0,6000),ylim=(0,.4),xlabel='Frequency (Hz)',ylabel='Magnitude / N')
    fig.savefig(EVIDENCE/'four_class_prepared.png',dpi=180); plt.close(fig)
    x, fs, prepared = figures[0]
    fig, ax = plt.subplots(figsize=(8,4),constrained_layout=True)
    for a, rate, label in [(x,fs,'Before, assumed 48 kHz'),(prepared,FS,'After FIR decimation, nominal 12 kHz')]:
        f,power=welch(a,fs=rate,nperseg=8192,scaling='density')
        ax.semilogy(f,np.maximum(power,1e-20),label=label)
    ax.set(xlim=(0,6000),xlabel='Frequency (Hz)',ylabel='PSD (source unit squared / Hz)',title='Healthy 0 HP: explicit provisional source-rate policy')
    ax.legend();fig.savefig(EVIDENCE/'resampling_before_after.png',dpi=180);plt.close(fig)
    if sha(args.manifest) != original_hash:
        raise RuntimeError('Original manifest changed')
    summary=dict(policy=POLICY,status='PROVISIONAL_PC_ONLY',source_manifest_sha256=original_hash,
                 preparation_code_sha256=sha(Path(__file__)),split_assigned_before_windowing=True,
                 original_manifest_unchanged=True,loaded_recordings=reads,loaded_hp=[0,1,2],final_waveform_reads=0,
                 total_windows={s:sum(r['windows'] for r in counts if r['split']==s) for s in ('train','validation','final')},
                 final_counts_metadata_only=True,window_samples=N,hop_samples=N,target_fs_hz=FS,
                 source_rate_acceptance_pending=True,source_sample_unit='CWRU source acceleration unit; calibration not inferred',
                 private_artifact_hashes={f'{s}_{kind}':sha(PREP/f'{s}_{kind}.npy') for s in ('train','validation') for kind in ('windows','features')},
                 counts=counts)
    summary['preparation_id']=digest(summary)
    write_json(EVIDENCE/'preparation_summary.json',summary)
    print('PREPARED',summary['total_windows'],'final waveform reads=0; provisional rate policy')
    return summary


if __name__ == '__main__':
    main()
