"""Read-only ten-seed noise robustness experiment on 2 HP validation only.

The original fixed model and normalization are never fitted or modified.
The public output is aggregate accuracy/F1, with no per-window results.
"""
import csv
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ml.feature_reference import features
from pc.common import EVIDENCE, PREP, classification, read_json, sha, write_json


def main():
    import tensorflow as tf

    model = ROOT / 'models/V1/model.tflite'
    norm_path = ROOT / 'models/common/normalization_v1.json'
    model_hash, norm_hash = sha(model), sha(norm_path)
    assert model_hash == 'db673226aecdb2c50548f3afcf4f7f3721a091e9ce71c8138f46a1fba98d2c35'
    with (EVIDENCE / 'manifest_summary.csv').open(encoding='utf-8-sig') as stream:
        rows = [r for r in csv.DictReader(stream) if r['hp'] == '2' and r['split'] == 'validation']
    assert len(rows) == 4 and {r['report_id'] for r in rows} == {'R09', 'R10', 'R11', 'R12'}
    windows, labels = [], []
    for r in rows:
        count = int(r['window_count'])
        data = np.load(PREP / (r['report_id'] + '_prepared.npy'), allow_pickle=False)
        windows.extend(data[:count * 2048].reshape(-1, 2048))
        labels.extend([int(r['class_index'])] * count)
    raw, y = np.asarray(windows), np.asarray(labels)
    assert raw.shape == (236, 2048)
    norm = read_json(norm_path)
    mean = np.asarray(norm['mean'], dtype=np.float32)
    std = np.asarray(norm['std'], dtype=np.float32)
    interpreter = tf.lite.Interpreter(model_path=str(model))
    interpreter.allocate_tensors()
    ii = interpreter.get_input_details()[0]['index']
    oi = interpreter.get_output_details()[0]['index']

    def evaluate(windows):
        predictions = []
        for w in windows:
            z = ((features(w.astype(np.float32)) - mean) / std).astype(np.float32)
            interpreter.set_tensor(ii, z.reshape(1, 17))
            interpreter.invoke()
            predictions.append(int(np.argmax(interpreter.get_tensor(oi))))
        scores = classification(y, predictions)
        return {k: scores[k] for k in ('accuracy', 'macro_f1')}

    clean = evaluate(raw)
    seeds = list(range(462, 472))
    power = np.mean(raw.astype(float) ** 2, axis=1, keepdims=True)
    by_snr = {str(snr): [] for snr in (30, 20, 10, 0)}
    for seed in seeds:
        noise = np.random.default_rng(seed).standard_normal(raw.shape)
        rms = np.maximum(np.sqrt(np.mean(noise ** 2, axis=1, keepdims=True)), 1e-12)
        for snr in (30, 20, 10, 0):
            noisy = raw + noise * np.sqrt(power / 10 ** (snr / 10)) / rms
            by_snr[str(snr)].append({'seed': seed, **evaluate(noisy)})
        print(f'Seed {seed} complete', flush=True)
    results = {}
    for snr, scores in by_snr.items():
        results[snr] = {'per_seed': scores}
        for key in ('accuracy', 'macro_f1'):
            values = np.asarray([x[key] for x in scores])
            results[snr][key + '_mean'] = float(values.mean())
            results[snr][key + '_sample_std'] = float(values.std(ddof=1))
    assert sha(model) == model_hash and sha(norm_path) == norm_hash
    write_json(EVIDENCE / 'noise_10seeds.json', {
        'execution': 'PC fixed V1, prepared 2 HP validation only', 'windows': len(raw),
        'seeds': seeds, 'standard_deviation': 'sample (ddof=1)',
        'noise_domain': 'per-window additive white Gaussian noise on prepared 12 kHz raw waveform, before features',
        'snr_definition': '10*log10(mean(signal**2)/mean(noise**2)); scaled independently per window',
        'model_sha256': model_hash, 'normalization_sha256': norm_hash, 'clean': clean, 'results': results,
        'final_waveform_reads': 0,
    })


if __name__ == '__main__':
    main()
