"""Load the requester's explicit Progress 2 acceptance without inventing signatures."""
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pc.common import ROOT, read_json, sha

PATH = ROOT / 'docs/decisions/PROGRESS2_REQUESTER_ACCEPTANCE.json'


def acceptance():
    if not PATH.exists():
        return None
    record = read_json(PATH)
    if record['status'] != 'REQUESTER_ACCEPTED_FOR_PROGRESS2':
        raise ValueError('Progress 2 acceptance is not effective')
    if record['scope'] != 'Progress 2 items 2-5; no G6/final-test authorization':
        raise ValueError('Unexpected acceptance scope')
    for name, digest in record['reviewed_artifact_hashes'].items():
        if sha(ROOT / name) != digest:
            raise ValueError('Accepted artifact changed: ' + name)
    return record


def current_status():
    record = acceptance()
    if record is None:
        return dict(source_rate_acceptance='PENDING', contract_approval='PENDING',
                    requester_acceptance=None, formal_team_signatures_collected=False)
    return dict(source_rate_acceptance='REQUESTER_ACCEPTED_PREPROCESSING_ASSUMPTION_48K_TO_12K',
                contract_approval='REQUESTER_ACCEPTED_V2_FOR_PROGRESS2',
                requester_acceptance=PATH.relative_to(ROOT).as_posix(),
                formal_team_signatures_collected=False,
                independent_healthy_clock_confirmation=False)
