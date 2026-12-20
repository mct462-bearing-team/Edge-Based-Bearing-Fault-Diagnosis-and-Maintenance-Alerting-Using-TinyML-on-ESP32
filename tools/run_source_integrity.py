"""Validate source bytes for a recorded run without pretending new code is old."""
from pathlib import Path
from pc.common import ROOT, EVIDENCE, sha


def verify_run_sources(hashes):
    historical=[]
    for name,digest in hashes.items():
        current=ROOT/name
        if current.is_file() and sha(current)==digest:continue
        archived=EVIDENCE/'historical_sources'/digest/Path(name).name
        if not archived.is_file() or sha(archived)!=digest:
            raise ValueError('Recorded run source not available by hash: '+name)
        historical.append(name)
    return historical
