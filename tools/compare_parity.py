"""Compare B's real 20-window export against the private PC parity key.

Input JSON: {execution:'esp32',board_id:...,cpu_mhz:...,model_sha256:...,
windows:[{window_id,features:[17],class_index,feature_us,inference_us},...]}
"""
import argparse
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from ml.feature_reference import FEATURE_NAMES
from pc.common import EVIDENCE,PRIVATE,ROOT,read_json,sha,timing,write_csv,write_json
from tools.progress2_acceptance import acceptance


def compare(path):
    obj=read_json(path)
    if obj.get('execution')!='esp32' or not obj.get('board_id') or not obj.get('cpu_mhz'):raise ValueError('Real board identity and timer evidence required')
    if obj.get('model_sha256')!=sha(ROOT/'models/V1/model.tflite'):raise ValueError('Model SHA mismatch')
    expected={r['window_id']:r for r in read_json(PRIVATE/'parity_expected.json')}
    rows=obj['windows']
    if len(rows)!=20 or len({r['window_id'] for r in rows})!=20 or set(expected)!={r['window_id'] for r in rows}:raise ValueError('Exactly the 20 kit IDs required')
    reference=np.array([expected[r['window_id']]['features'] for r in rows],dtype=float)
    actual=np.array([r['features'] for r in rows],dtype=float)
    if actual.shape!=(20,17) or not np.isfinite(actual).all():raise ValueError('Nonfinite/malformed device features')
    error=np.abs(actual-reference);allowed=np.maximum(1e-5,.01*np.abs(reference))
    relative=np.divide(100*error,np.abs(reference),out=np.zeros_like(error),where=np.abs(reference)>1e-12)
    table=[dict(index=j+1,name=name,max_absolute_difference=float(error[:,j].max()),
                max_percent_difference_nonzero_pc=float(relative[:,j].max()),zero_pc_values=int(np.sum(np.abs(reference[:,j])<=1e-12)),
                pass_1percent_with_zero_abs_floor=bool(np.all(error[:,j]<=allowed[:,j]))) for j,name in enumerate(FEATURE_NAMES)]
    agreement=sum(r['class_index']==expected[r['window_id']]['predicted_class'] for r in rows)
    for r in rows:
        for key in ('feature_us','inference_us'):
            if type(r[key]) not in (int,float) or not 0<=r[key]<float('inf'):raise ValueError('Invalid device timing')
    result=dict(execution='esp32',board_id=obj['board_id'],cpu_mhz=obj['cpu_mhz'],model_sha256=obj['model_sha256'],windows=20,
                same_class_windows=agreement,all_features_pass=all(r['pass_1percent_with_zero_abs_floor'] for r in table),
                feature_us=timing([r['feature_us'] for r in rows]),inference_us=timing([r['inference_us'] for r in rows]),
                zero_policy='1% relative, absolute floor 1e-5 near zero; team approval pending')
    result['passed']=result['all_features_pass'] and agreement==20
    if acceptance():result['zero_policy']='1% relative with absolute floor 1e-5 near zero; accepted by requester for Progress 2 (P2-ACCEPT-20261214)'
    write_csv(EVIDENCE/'esp32_parity.csv',table);write_json(EVIDENCE/'esp32_parity_summary.json',result)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('device_export',type=Path)
    result=compare(p.parse_args().device_export);print(result);raise SystemExit(0 if result['passed'] else 1)
