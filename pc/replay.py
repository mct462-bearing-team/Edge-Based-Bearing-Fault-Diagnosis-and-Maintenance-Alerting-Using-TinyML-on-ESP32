"""Raw MQTT replay. Reads neutral schedule/raw samples, never the label key."""
import argparse
import json
import time
from datetime import datetime,timezone
from pathlib import Path
import numpy as np
from pc.common import ROOT, read_json, sha, write_json
from pc.mqtt import Client
from pc.protocol import PREFIX, pack
from pc.store import Store, validate_result


def observed_presence(statuses,start,device_id,online,model_sha=None):
    """Find a new presence event from the requested device, not cached history."""
    return next((i for i in range(start,len(statuses)) if
                 statuses[i].get('device_id')==device_id and
                 statuses[i].get('execution')=='esp32' and
                 statuses[i].get('online') is online and
                 (not online or statuses[i].get('model_sha')==model_sha)),None)


def run(run_dir,host='127.0.0.1',port=1883,rate=20,timeout=2,retries=3,grace=5,faults=False,outage_hook=None,username='',password='',execution='host_simulation',outage_timeout=20,external_outage=False,expected_device_id=None):
    if rate<=0 or timeout<=0 or grace<0 or retries<0:raise ValueError('Invalid replay timing')
    run_dir=Path(run_dir);schedule=read_json(run_dir/'schedule.json');rid=schedule['run_id']
    windows=np.load(run_dir/'replay_windows.npy',allow_pickle=False);plan=schedule['windows']
    if windows.shape!=(len(plan),2048):raise ValueError('Replay window shape mismatch')
    if [p['seq'] for p in plan]!=list(range(len(plan))):raise ValueError('Non-contiguous schedule')
    if external_outage and (execution!='esp32' or not expected_device_id or faults or len(plan)<=6):
        raise ValueError('External outage requires the physical ESP32, more than six windows, and no packet fault injection')
    model_sha=sha(ROOT/'models/V1/model.tflite')
    expected={(p['run_id'],p['window_id']):p['seq'] for p in plan}
    boundaries=set(read_json(run_dir/'private/boundaries.json'))
    store=Store(run_dir/'public.sqlite');outcomes=[];results={};receipts=[];acks=[];health={};statuses=[];alert_history=[]
    duplicate_results=invalid_results=order_receipts=0
    external_evidence=None
    capture=(run_dir/'mqtt_capture.jsonl').open('w',encoding='utf-8')
    c=Client('replay-'+rid,host,port,username,password).connect()
    c.subscribe(PREFIX+'/#')
    def log(direction,topic,payload):
        if topic.endswith('/window'):
            from hashlib import sha256
            obj=dict(bytes=len(payload),sha256=sha256(payload).hexdigest(),header_hex=payload[:64].hex())
        else:
            try:obj=json.loads(payload)
            except (ValueError,TypeError):obj={'invalid_text':True}
        capture.write(json.dumps(dict(monotonic_ns=time.monotonic_ns(),direction=direction,topic=topic,payload=obj))+'\n');capture.flush()
    def publish(name,obj,raw=False):
        payload=obj if raw else json.dumps(obj).encode()
        log('tx',PREFIX+'/'+name,payload);c.publish(PREFIX+'/'+name,payload)
    def pump(seconds):
        nonlocal duplicate_results,invalid_results,health,order_receipts
        message=c.get(max(.001,seconds))
        if not message:return
        topic,payload=message;log('rx',topic,payload)
        if topic.endswith('/window'):return
        try:obj=json.loads(payload)
        except ValueError:
            invalid_results+=1;return
        if topic.endswith('/result'):
            try:
                validate_result(obj,rid,model_sha)
                key=(obj['run_id'],obj['window_id'])
                if key not in expected or obj['seq']!=expected[key] or obj['execution']!=execution:raise ValueError('Unexpected result identity/source')
                if key in results:duplicate_results+=1;return
                results[key]=(obj,time.monotonic());store.result(obj)
                alert_history.append(dict(seq=obj['seq'],active=store.alert.active))
            except (ValueError,TypeError,KeyError):invalid_results+=1
        elif topic.endswith('/receipt'):
            if obj.get('run_id')==rid:
                receipts.append(obj)
                if obj.get('reason')=='out_of_order':order_receipts+=1
        elif topic.endswith('/ack'):acks.append(obj)
        elif topic.endswith('/health') and obj.get('run_id')==rid:health=obj;store.state('health',obj);store.touch()
        elif topic.endswith('/status'):
            statuses.append(obj);store.state('status',dict(obj,last_seen_monotonic=time.monotonic()))
        store.event(topic.rsplit('/',1)[-1],obj)
    def wait(predicate,seconds):
        end=time.monotonic()+seconds
        while time.monotonic()<end:
            if predicate():return True
            pump(min(.1,end-time.monotonic()))
        return bool(predicate())
    def control(obj):
        target=dict(obj,run_id=rid)
        for _ in range(retries+1):
            publish('control',target)
            if wait(lambda:any(a.get('action')==obj['action'] and a.get('run_id')==rid and ('seq' not in obj or a.get('seq')==obj['seq']) for a in acks),timeout):return
        raise TimeoutError('Control acknowledgment missing: '+obj['action'])
    start=time.monotonic()
    started_utc=datetime.now(timezone.utc).isoformat()
    store.state('run',dict(run_id=rid,execution=execution,model_sha=model_sha,expected_count=len(plan),rate=rate))
    try:
        control(dict(action='START',variant='V1',expected_count=len(plan),model_sha=model_sha))
        for index,item in enumerate(plan):
            if index in boundaries:store.reset_alert()
            if external_outage and index==6:
                if len(results)!=6 or observed_presence(statuses,0,expected_device_id,True,model_sha) is None:
                    raise RuntimeError('Six genuine results and matching online identity are required before external outage')
                marker=len(statuses);prompt=time.monotonic()
                print('OUTAGE TEST: TURN OFF the dedicated Wi-Fi hotspot NOW. Keep ESP32 USB powered. Wait for OFFLINE OBSERVED.',flush=True)
                if not wait(lambda:observed_presence(statuses,marker,expected_device_id,False) is not None,outage_timeout):
                    raise TimeoutError('No new matching ESP32 MQTT offline/LWT event observed after external outage prompt')
                offline_index=observed_presence(statuses,marker,expected_device_id,False);offline_time=time.monotonic()
                print('OFFLINE OBSERVED (MQTT LWT). Capture the dashboard now, then turn the hotspot back ON.',flush=True)
                if not wait(lambda:observed_presence(statuses,offline_index+1,expected_device_id,True,model_sha) is not None,outage_timeout):
                    raise TimeoutError('Matching ESP32/model reconnect not observed after offline event')
                online_index=observed_presence(statuses,offline_index+1,expected_device_id,True,model_sha);online_time=time.monotonic()
                external_evidence=dict(method='operator_requested_external_ap_toggle',device_id=expected_device_id,resume_seq=index,
                    prompt_to_offline_s=offline_time-prompt,offline_to_online_observed_s=online_time-offline_time,
                    offline_event=statuses[offline_index],online_event=statuses[online_index],before_outage_ok=len(results))
                print('ONLINE AGAIN (same ESP32/model). Resuming at sequence',index,flush=True)
            if faults and index==6 and outage_hook:
                outage_hook()
                if not wait(lambda:any(s.get('online') is False for s in statuses),outage_timeout):raise TimeoutError('Offline/LWT not observed')
                if not wait(lambda:len(statuses)>=2 and statuses[-1].get('online') is True,outage_timeout):raise TimeoutError('Reconnect not observed')
            seq=item['seq'];key=(rid,item['window_id']);packet=pack(rid,item['window_id'],seq,windows[index]);first=time.monotonic();before=len(receipts)
            state='MISSING';attempts=0
            if faults and index==2:
                control(dict(action='SKIP',seq=seq,reason='exhausted_missing'))
            else:
                if faults and index==3:
                    publish('window',pack(rid,item['window_id'],seq+100,windows[index]),True)
                    wait(lambda:len(receipts)>before,timeout);before=len(receipts)
                for attempt in range(retries+1):
                    attempts+=1;outgoing=packet
                    if faults and index==0:
                        corrupt=bytearray(packet);corrupt[-1]^=1;outgoing=bytes(corrupt)
                    elif faults and index==1:outgoing=packet[:-8]
                    publish('window',outgoing,True)
                    done=wait(lambda:key in results or any(r.get('window_id')==item['window_id'] and r.get('seq')==seq and not r.get('accepted') for r in receipts[before:]),timeout)
                    if key in results:state='OK';break
                    if done:state='REJECTED';break
                if state!='OK':control(dict(action='SKIP',seq=seq,reason='rejected' if state=='REJECTED' else 'exhausted_missing'))
                elif faults and index==4:
                    old_duplicates=duplicate_results;publish('window',packet,True)
                    if not wait(lambda:duplicate_results>old_duplicates,timeout):raise TimeoutError('Cached duplicate not observed')
            row=dict(run_id=rid,window_id=item['window_id'],seq=seq,status=state,attempts=attempts,first_send_ns=int(first*1e9),elapsed_ms=(time.monotonic()-first)*1000)
            if key in results:row.update(result=results[key][0],result_received_ns=int(results[key][1]*1e9),elapsed_ms=(results[key][1]-first)*1000,status='OK')
            outcomes.append(row)
            # Enforce configured minimum interval; process late/duplicate events while pacing.
            deadline=first+1/rate
            while time.monotonic()<deadline:pump(min(.05,deadline-time.monotonic()))
        # Grace before END lets late matching results close timed-out windows; END seals engine state.
        end=time.monotonic()+grace
        while time.monotonic()<end:pump(min(.1,end-time.monotonic()))
        control(dict(action='END'))
        wait(lambda:health.get('missing_final')==len(plan)-sum(r['status']=='OK' for r in outcomes),timeout)
        for row in outcomes:
            key=(rid,row['window_id'])
            if key in results and row['status']!='OK':row.update(status='OK',result=results[key][0])
        output=dict(run_id=rid,execution=execution,model_sha256=model_sha,windows=outcomes,elapsed_s=time.monotonic()-start,
                    duplicate_results=duplicate_results,invalid_results=invalid_results,out_of_order_receipts=order_receipts,
                    device_counters=health,status_events=statuses,rate_policy=schedule['rate_policy'],rate_requested=rate,
                    timeout_s=timeout,retries_after_initial=retries,end_grace_s=grace,alert_history=alert_history,
                    fault_injection=faults,schedule_order=schedule['order'],seed=schedule['seed'],started_utc=started_utc,
                    source_hashes={p:sha(ROOT/p) for p in ['pc/protocol.py','pc/replay.py','pc/mqtt.py','pc/store.py','pc/alerts.py','pc/schedule.py','pc/evaluator.py','ml/feature_reference.py','models/common/normalization_v1.json']+(['pc/simulator.py','pc/test_broker.py'] if execution=='host_simulation' else ['pc/local_broker.py'])})
        if external_evidence is not None:
            external_evidence['after_reconnect_ok']=sum(r['status']=='OK' for r in outcomes[external_evidence['resume_seq']:])
            external_evidence['all_windows_ok']=all(r['status']=='OK' for r in outcomes)
            output['external_outage_test']=external_evidence
        write_json(run_dir/'outcomes.json',output)
        store.state('completed',True)
        return output
    finally:
        capture.close();c.close();store.close()


if __name__=='__main__':
    from pc.settings import mqtt_settings
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('run_dir',type=Path);p.add_argument('--host');p.add_argument('--port',type=int);p.add_argument('--config',type=Path);p.add_argument('--rate',type=float,default=20);p.add_argument('--execution',choices=['host_simulation','esp32'],default='esp32');p.add_argument('--faults',action='store_true')
    a=p.parse_args();run(a.run_dir,**mqtt_settings(a.config,a.host,a.port),rate=a.rate,faults=a.faults,execution=a.execution)
