"""Run actual raw MQTT/real V1 on a HOST substitute; never a hardware pass."""
import argparse
import datetime
import subprocess
import sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pc.common import EVIDENCE, ROOT, read_json, write_json
from pc.replay import run
from pc.simulator import Service
from pc.test_broker import Broker


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--mode',choices=['clean','faults','alert'],default='clean');p.add_argument('--count',type=int,default=0);p.add_argument('--rate',type=float,default=20)
    a=p.parse_args();stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ')
    directory=ROOT/'runs/progress2'/f'{a.mode}-{stamp}'
    cmd=[sys.executable,'-m','pc.schedule',str(directory),'--order','alert' if a.mode=='alert' else 'blocks','--count',str(a.count)]
    subprocess.run(cmd,cwd=ROOT,check=True)
    with Broker() as broker:
        service=Service(port=broker.port).start()
        try:run(directory,port=broker.port,rate=a.rate,faults=a.mode=='faults',outage_hook=service.disconnect_for_test)
        finally:service.close()
    # Private key is read in this separate evaluation process, after public replay exits.
    subprocess.run([sys.executable,'-m','pc.evaluator',str(directory)],cwd=ROOT,check=True,stdout=subprocess.DEVNULL)
    summary=read_json(directory/'summary.json')
    baseline=read_json(EVIDENCE/'v1_validation.json')
    if a.mode=='clean' and not a.count:
        if summary['n']!=baseline['n'] or summary['confusion_matrix']!=baseline['confusion_matrix']:raise ValueError('Live host replay disagrees with PC baseline')
        summary['matches_pc_baseline']=True
    if a.mode=='faults':
        if summary['statuses']!={'OK':len(read_json(directory/'schedule.json')['windows'])-3,'MISSING':1,'REJECTED':2}:raise ValueError('Fault status accounting mismatch')
        if summary['duplicate_results']<1 or summary['out_of_order_receipts']<1:raise ValueError('Fault counters absent')
    if a.mode=='alert':
        private=read_json(directory/'private/key.json');out=read_json(directory/'outcomes.json')
        byseq={r['seq']:r['active'] for r in out['alert_history']}
        healthy=[k for k in private if k['class_index']==0];fault=[k for k in private if k['class_index']==2]
        first_fault=min(k['seq'] for k in fault)
        triggered=[k['seq'] for k in fault if byseq.get(k['seq'],False)]
        summary['alert_test']=dict(rule='3-of-last-5 faulty; clear after 5 consecutive healthy; provisional, not calibrated search',
            healthy_windows=len(healthy),fault_windows=len(fault),false_alert_windows=sum(byseq.get(k['seq'],False) for k in healthy),
            false_alert_transitions=sum(byseq.get(k['seq'],False) and not byseq.get(k['seq']-1,False) for k in healthy),
            missed_alert=not triggered,delay_windows=triggered[0]-first_fault+1 if triggered else None,
            delay_seconds_actual=None,delay_seconds_nominal=None)
        if triggered:
            rows={r['seq']:r for r in out['windows']}
            # Accumulated pacing plus the triggering window result time; observed on the PC.
            start_seq=first_fault;trigger_seq=triggered[0]
            summary['alert_test']['delay_seconds_nominal']=(trigger_seq-start_seq)/a.rate
            # Replay records first-send and received timestamps in per-window outcomes (added below).
            if 'first_send_ns' in rows[start_seq]:summary['alert_test']['delay_seconds_actual']=(rows[trigger_seq]['result_received_ns']-rows[start_seq]['first_send_ns'])/1e9
    suffix=f'_{a.count}' if a.mode=='clean' and a.count else ''
    write_json(EVIDENCE/f'host_{a.mode}{suffix}_summary.json',summary)
    write_json(EVIDENCE/'latest_host_run.json',dict(relative_run_dir=directory.relative_to(ROOT).as_posix(),mode=a.mode,run_id=summary['run_id']))
    print('HOST',a.mode,summary['statuses'],'accuracy',summary['accuracy'],'macro-F1',summary['macro_f1'],'run',directory.relative_to(ROOT),flush=True)


if __name__=='__main__':main()
