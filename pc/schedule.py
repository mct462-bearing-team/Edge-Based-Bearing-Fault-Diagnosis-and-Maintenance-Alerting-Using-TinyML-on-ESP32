"""Private preparation boundary: materialize neutral replay data and answer key.

This command finishes before replay starts. Replay/simulator/dashboard do not
read this key. No source IDs or labels appear in the public schedule.
"""
import argparse
import uuid
from pathlib import Path
import numpy as np
from pc.common import EVIDENCE, PREP, PRIVATE, read_json, write_json


def alert_recovery_indices(source,phase_size=20):
    # Distinct 2 HP windows: healthy -> outer race -> different healthy windows.
    normal=sorted([i for i,k in enumerate(source) if k['class_index']==0],key=lambda i:source[i]['offset'])
    fault=sorted([i for i,k in enumerate(source) if k['class_index']==2],key=lambda i:source[i]['offset'])
    if phase_size<5 or len(normal)<2*phase_size or len(fault)<phase_size:
        raise ValueError('Insufficient validation windows for three alert recovery phases')
    return normal[:phase_size]+fault[:phase_size]+normal[phase_size:2*phase_size]


def build(run_dir,order='blocks',seed=462,count=0):
    run_dir=Path(run_dir);run_dir.mkdir(parents=True,exist_ok=False)
    source=read_json(PRIVATE/'validation_key.json')
    if any(k['split']!='validation' for k in source):raise ValueError('Non-validation key')
    windows=np.load(PREP/'validation_windows.npy',allow_pickle=False)
    rng=np.random.default_rng(seed);boundaries=[]
    if order=='blocks':
        groups={}
        for i,k in enumerate(source):groups.setdefault(k['recording_id'],[]).append(i)
        indices=[]
        for block in rng.permutation(list(groups)):
            boundaries.append(len(indices))
            indices.extend(sorted(groups[block],key=lambda i:source[i]['offset']))
    elif order=='windows':indices=rng.permutation(len(source)).tolist()
    elif order=='alert':
        # Controlled healthy -> single outer-race recording, both from 2 HP.
        indices=sorted([i for i,k in enumerate(source) if k['class_index']==0],key=lambda i:source[i]['offset'])
        indices+=sorted([i for i,k in enumerate(source) if k['class_index']==2],key=lambda i:source[i]['offset'])
        # Intentionally no reset at the healthy-to-fault transition in this experiment.
    elif order=='alert-recovery':
        if count:raise ValueError('Alert recovery uses three fixed 20-window phases; do not truncate')
        indices=alert_recovery_indices(source)
        # Keep boundaries empty: no reset at either transition.
    else:raise ValueError('Unknown replay order')
    if count:indices=indices[:count]
    rid=str(uuid.uuid4());public=[];private=[]
    for seq,index in enumerate(indices):
        wid=str(uuid.uuid4())
        public.append(dict(run_id=rid,window_id=wid,seq=seq))
        private.append(dict(source[index],run_id=rid,window_id=wid,seq=seq))
    np.save(run_dir/'replay_windows.npy',windows[indices],allow_pickle=False)
    write_json(run_dir/'schedule.json',dict(run_id=rid,seed=seed,order=order,windows=public,rate_policy=read_json(EVIDENCE/'preparation_summary.json')['policy']))
    write_json(run_dir/'private/key.json',private)
    write_json(run_dir/'private/boundaries.json',[i for i in boundaries if i<len(indices)])
    write_json(run_dir/'private/schedule_positions.json',indices)
    print('SCHEDULE',len(indices),'fresh UUIDv4s; truth retained privately')
    return rid


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('run_dir',type=Path);p.add_argument('--order',choices=['blocks','windows','alert','alert-recovery'],default='blocks');p.add_argument('--seed',type=int,default=462);p.add_argument('--count',type=int,default=0)
    a=p.parse_args();build(a.run_dir,a.order,a.seed,a.count)
