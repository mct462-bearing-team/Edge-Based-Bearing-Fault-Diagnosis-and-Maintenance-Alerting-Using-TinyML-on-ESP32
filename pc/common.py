"""Shared file and metric utilities; no hardware claims."""
import csv
import hashlib
import json
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
PREP = ROOT / 'data/processed/progress2'
PRIVATE = ROOT / 'data/private_runs/progress2'
EVIDENCE = ROOT / 'docs/evidence/progress2'
CLASSES = ['Healthy', 'Inner race', 'Outer race', 'Ball']


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def digest(value):
    return hashlib.sha256(json.dumps(value, sort_keys=True).encode()).hexdigest()


def write_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2, allow_nan=False) + '\n', encoding='utf-8')


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8'))


def write_csv(path, rows, fields=None):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=fields or list(rows[0]), extrasaction='raise')
        writer.writeheader()
        writer.writerows(rows)


def classification(y, pred):
    y, pred = np.asarray(y, dtype=int), np.asarray(pred, dtype=int)
    if y.shape != pred.shape or y.ndim != 1 or np.any((y < 0) | (y > 3)) or np.any((pred < 0) | (pred > 3)):
        raise ValueError('Expected matching one-dimensional class indices 0..3')
    cm = np.zeros((4, 4), dtype=int)
    np.add.at(cm, (y, pred), 1)
    tp = np.diag(cm)
    recall = np.divide(tp, cm.sum(1), out=np.zeros(4), where=cm.sum(1) != 0)
    precision = np.divide(tp, cm.sum(0), out=np.zeros(4), where=cm.sum(0) != 0)
    f1 = np.divide(2 * precision * recall, precision + recall, out=np.zeros(4), where=precision + recall != 0)
    return dict(n=len(y), accuracy=float(tp.sum() / len(y)) if len(y) else 0.0,
                macro_f1=float(f1.mean()), confusion_matrix=cm.tolist(),
                recall=recall.tolist(), precision=precision.tolist(), f1=f1.tolist(),
                support=cm.sum(1).tolist(), zero_division=0)


def timing(values):
    a = np.sort(np.asarray(values, dtype=float))
    return dict(n=len(a), mean=float(a.mean()), maximum=float(a[-1]),
                median=float(np.median(a)), p95=float(a[int(np.ceil(.95 * len(a))) - 1])) if len(a) else dict(n=0)
