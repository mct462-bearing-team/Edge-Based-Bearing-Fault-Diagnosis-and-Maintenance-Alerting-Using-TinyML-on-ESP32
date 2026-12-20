"""Real ESP32 raw-MQTT validation; no host model/substitute is imported."""
import argparse
import datetime
import json
import subprocess
import sys
import time
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pc.common import EVIDENCE,ROOT,read_json,write_json
from pc.alert_recovery import summarize as summarize_alert_recovery
from pc.local_broker import LocalBroker
from pc.mqtt import Client
from pc.protocol import PREFIX
from pc.replay import run
from pc.settings import mqtt_settings


def idf_python():
    import os
    if os.environ.get('IDF_PYTHON_ENV_PATH'):
        p=Path(os.environ['IDF_PYTHON_ENV_PATH'])/'Scripts/python.exe'
        if p.is_file():return p
    installations=json.loads(Path('C:/Espressif/tools/eim_idf.json').read_text(encoding='utf-8-sig'))
    return Path(next(i['python'] for i in installations['idfInstalled'] if i['id']==installations['idfSelectedId']))


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--mode',choices=['clean','faults','alert','physical-outage','alert-recovery'],default='clean');p.add_argument('--configure-device',action='store_true');p.add_argument('--external-broker',action='store_true');p.add_argument('--port',default='COM7');p.add_argument('--rate',type=float,default=5);p.add_argument('--count',type=int,default=0)
    a=p.parse_args();settings=mqtt_settings()
    if not settings['username'] or not settings['password']:raise ValueError('Run tools/setup_device_network.py first to set private credentials')
    physical=a.mode=='physical-outage'
    if physical:
        if a.external_broker:raise ValueError('Physical outage requires the local broker to remain on the PC')
        # The PC client must stay connected even when the AP adapter disappears.
        # The board still receives its actual AP-LAN address from its ignored config.
        settings['host']='127.0.0.1'
    board=read_json(EVIDENCE/'device_board.json');parity=read_json(EVIDENCE/'esp32_parity_summary.json')
    if not parity['passed']:raise ValueError('Real 20-window device parity has not passed')
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%S%fZ');directory=ROOT/'runs/device_mqtt'/f'{a.mode}-{stamp}'
    count=a.count or (40 if physical else 20 if a.mode=='faults' else 0)
    if physical and count<=6:raise ValueError('Physical outage requires more than six windows')
    order=a.mode if a.mode in ('alert','alert-recovery') else 'blocks'
    subprocess.run([sys.executable,'-m','pc.schedule',str(directory),'--order',order,'--count',str(count)],cwd=ROOT,check=True)
    write_json(EVIDENCE/'latest_host_run.json',dict(relative_run_dir=directory.relative_to(ROOT).as_posix(),mode='device_'+a.mode,run_id=read_json(directory/'schedule.json')['run_id']))
    broker=None
    try:
        if not a.external_broker:broker=LocalBroker('0.0.0.0',settings['port'],settings['username'],settings['password']).start()
        if a.configure_device:
            subprocess.run([str(idf_python()),'tools/device_session.py','--port',a.port,'--configure','configs/device_network.local.json'],cwd=ROOT,check=True)
        observer=Client('ready-check-'+stamp,**settings).connect();observer.subscribe(PREFIX+'/status')
        try:
            deadline=time.monotonic()+90;ready=False
            while time.monotonic()<deadline:
                item=observer.get(1)
                if not item:continue
                obj=json.loads(item[1])
                if obj.get('execution')=='esp32' and obj.get('online') and obj.get('device_id')==board['board_id'] and obj.get('model_sha')==board['model_sha256']:
                    ready=True;break
            if not ready:raise TimeoutError('Same physical ESP32/model did not appear online; check Wi-Fi/IP/firewall')
        finally:observer.close()
        def outage():subprocess.run([str(idf_python()),'tools/device_session.py','--port',a.port,'--outage','8'],cwd=ROOT,check=True)
        run(directory,**settings,rate=a.rate,faults=a.mode=='faults',outage_hook=outage,execution='esp32',
            external_outage=physical,expected_device_id=board['board_id'] if physical else None,
            outage_timeout=120 if physical else 20)
        subprocess.run([sys.executable,'-m','pc.evaluator',str(directory)],cwd=ROOT,check=True,stdout=subprocess.DEVNULL)
        summary=read_json(directory/'summary.json');baseline=read_json(EVIDENCE/'v1_validation.json')
        summary['board_id']=board['board_id'];summary['firmware_elf_sha256']=board['firmware_elf_sha256']
        if a.mode=='clean' and not count:summary['matches_pc_baseline']=summary['confusion_matrix']==baseline['confusion_matrix']
        if physical:
            summary['external_outage_test']=read_json(directory/'outcomes.json')['external_outage_test']
        if a.mode=='alert-recovery':
            summary['alert_recovery_test']=summarize_alert_recovery(read_json(directory/'private/key.json'),
                read_json(directory/'outcomes.json'),read_json(directory/'private/boundaries.json'))
        if a.mode=='alert':
            key=read_json(directory/'private/key.json');out=read_json(directory/'outcomes.json')
            active={r['seq']:r['active'] for r in out['alert_history']};rows={r['seq']:r for r in out['windows']}
            healthy=[k['seq'] for k in key if k['class_index']==0];fault=[k['seq'] for k in key if k['class_index']==2]
            triggered=[seq for seq in fault if active.get(seq,False)]
            summary['alert_test']=dict(healthy_windows=len(healthy),fault_windows=len(fault),false_alert_windows=sum(active.get(seq,False) for seq in healthy),false_alert_transitions=sum(active.get(seq,False) and not active.get(seq-1,False) for seq in healthy),missed_alert=not triggered,delay_windows=triggered[0]-fault[0]+1 if triggered else None,delay_seconds_actual=(rows[triggered[0]]['result_received_ns']-rows[fault[0]]['first_send_ns'])/1e9 if triggered else None)
        suffix=f'_{count}' if a.mode=='clean' and count else ''
        write_json(EVIDENCE/f'device_{a.mode}{suffix}_summary.json',summary)
        write_json(EVIDENCE/'latest_host_run.json',dict(relative_run_dir=directory.relative_to(ROOT).as_posix(),mode='device_'+a.mode,run_id=summary['run_id']))
        write_json(EVIDENCE/'latest_device_run.json',dict(relative_run_dir=directory.relative_to(ROOT).as_posix(),mode=a.mode,run_id=summary['run_id']))
        print('REAL ESP32',a.mode,summary['statuses'],'accuracy',summary['accuracy'],'macro-F1',summary['macro_f1'])
        if physical:print('EXTERNAL OUTAGE EVIDENCE',json.dumps(summary['external_outage_test']),flush=True)
        if a.mode=='alert-recovery':
            print('ALERT RECOVERY EVIDENCE',json.dumps(summary['alert_recovery_test']),flush=True)
            if not summary['alert_recovery_test']['passed']:raise RuntimeError('Alert recovery acceptance criteria not met; evidence retained')
    finally:
        if broker:broker.close()


if __name__=='__main__':main()
