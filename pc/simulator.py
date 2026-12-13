"""Host-only ESP32 substitute: raw packets -> Python features -> real V1 TFLite.

Never imports labels, schedules or answer keys. All timing is labelled HOST.
Device timings are null. It cannot pass G1/G2/G3/G5 hardware gates.
"""
import argparse
import json
import threading
import time
import uuid
import numpy as np

from ml.feature_reference import features
from pc.common import ROOT, read_json, sha
from pc.mqtt import Client
from pc.protocol import HEADER, PREFIX, PacketError, runtime_uuid, unpack


class Model:
    def __init__(self):
        import tensorflow as tf
        self.model_sha=sha(ROOT/'models/V1/model.tflite')
        self.interpreter=tf.lite.Interpreter(model_path=str(ROOT/'models/V1/model.tflite'),num_threads=1)
        self.interpreter.allocate_tensors()
        self.input=self.interpreter.get_input_details()[0]['index'];self.output=self.interpreter.get_output_details()[0]['index']
        norm=read_json(ROOT/'models/common/normalization_v1.json')
        self.mean=np.array(norm['mean'],dtype=np.float32);self.std=np.array(norm['std'],dtype=np.float32)
    def predict(self,samples):
        t0=time.perf_counter_ns();f=features(samples);t1=time.perf_counter_ns()
        z=((f-self.mean)/self.std).astype(np.float32);t2=time.perf_counter_ns()
        self.interpreter.set_tensor(self.input,z[None,:]);self.interpreter.invoke()
        probs=self.interpreter.get_tensor(self.output)[0];t3=time.perf_counter_ns()
        return dict(class_index=int(probs.argmax()),confidence=float(probs.max()),feature_us=None,normalize_us=None,inference_us=None,
                    host_feature_us=(t1-t0)/1000,host_normalize_us=(t2-t1)/1000,host_inference_us=(t3-t2)/1000)


class Engine:
    def __init__(self,model):self.model=model;self.run_id=None;self.last=None;self.ended=False;self.reset()
    def reset(self):
        self.counts=dict(accepted_unique=0,rejected=0,incomplete=0,corrupted=0,duplicate=0,out_of_order=0,missing_final=0)
        self.next_seq=0;self.expected=0;self.skipped=set()
    def health(self):
        return dict(schema_version=2,execution='host_simulation',run_id=self.run_id,next_seq=self.next_seq,**self.counts)
    def control(self,obj):
        action=obj.get('action');rid=str(runtime_uuid(obj['run_id']))
        if action=='START':
            if self.run_id==rid:return [('ack',dict(action='START',run_id=rid,model_sha=self.model.model_sha))]
            if self.run_id and not self.ended:raise ValueError('Active run must END before another START')
            if obj.get('model_sha')!=self.model.model_sha or obj.get('variant')!='V1':raise ValueError('Model/variant mismatch')
            self.reset();self.run_id=rid;self.last=None;self.ended=False;self.expected=int(obj['expected_count'])
            if not 0<=self.expected<=100000:raise ValueError('Invalid expected count')
            return [('ack',dict(action='START',run_id=rid,model_sha=self.model.model_sha)),('health',self.health())]
        if rid!=self.run_id:raise ValueError('Unknown run')
        if action=='SKIP':
            seq=int(obj['seq'])
            if seq in self.skipped:return [('ack',dict(action='SKIP',run_id=rid,seq=seq))]
            if self.ended or seq!=self.next_seq or seq>=self.expected:raise ValueError('SKIP must name current unaccepted seq')
            self.skipped.add(seq);self.next_seq+=1
            return [('ack',dict(action='SKIP',run_id=rid,seq=seq)),('health',self.health())]
        if action=='END':
            self.ended=True;self.counts['missing_final']=max(0,self.expected-self.counts['accepted_unique'])
            return [('ack',dict(action='END',run_id=rid)),('health',self.health())]
        raise ValueError('Unknown action')
    def window(self,packet):
        if self.run_id is None or self.ended:return [('health',self.health())]
        try:p=unpack(packet)
        except PacketError as exc:
            self.counts[exc.category]+=1;self.counts['rejected']+=1
            result=[('health',self.health())]
            # These are explicitly untrusted rejection hints, never predictions.
            if len(packet)>=64:
                fields=HEADER.unpack_from(packet)
                try:
                    rid=str(runtime_uuid(uuid.UUID(bytes=fields[4])));wid=str(runtime_uuid(uuid.UUID(bytes=fields[5])))
                    if rid==self.run_id:result.append(('receipt',dict(run_id=rid,window_id=wid,seq=fields[6],accepted=False,reason=exc.category,ids_trusted=False)))
                except ValueError:pass
            return result
        ids={k:p[k] for k in ('run_id','window_id','seq')}
        if p['run_id']!=self.run_id:
            self.counts['rejected']+=1;self.counts['corrupted']+=1
            return [('health',self.health())]
        if self.last and all(self.last[k]==p[k] for k in ids):
            if self.last['_packet']!=packet:
                self.counts['corrupted']+=1;self.counts['rejected']+=1
                return [('receipt',dict(**ids,accepted=False,reason='id_content_mismatch',ids_trusted=True)),('health',self.health())]
            self.counts['duplicate']+=1
            return [('receipt',dict(**ids,accepted=True,reason='cached_duplicate',ids_trusted=True)),('result',{k:v for k,v in self.last.items() if k!='_packet'}),('health',self.health())]
        if p['seq']!=self.next_seq or p['seq']>=self.expected:
            self.counts['out_of_order']+=1;self.counts['rejected']+=1
            return [('receipt',dict(**ids,accepted=False,reason='out_of_order',ids_trusted=True)),('health',self.health())]
        result=dict(schema_version=2,execution='host_simulation',variant='V1',model_sha=self.model.model_sha,**ids,**self.model.predict(p['samples']))
        self.last=dict(result,_packet=packet);self.next_seq+=1;self.counts['accepted_unique']+=1
        return [('receipt',dict(**ids,accepted=True,reason='accepted',ids_trusted=True)),('result',result),('health',self.health())]


class Service:
    def __init__(self,host='127.0.0.1',port=1883,username='',password=''):
        self.engine=Engine(Model());self.host=host;self.port=port;self.username=username;self.password=password
        self.stop=threading.Event();self.lock=threading.Lock();self.client=None
    def connect(self):
        offline=json.dumps(dict(online=False,execution='host_simulation',device_id='host-simulator')).encode()
        c=Client('sim-'+str(uuid.uuid4()),self.host,self.port,self.username,self.password,will=(PREFIX+'/status',offline,True)).connect()
        c.subscribe(PREFIX+'/control');c.subscribe(PREFIX+'/window')
        c.publish(PREFIX+'/status',json.dumps(dict(online=True,execution='host_simulation',device_id='host-simulator')),retain=True)
        self.client=c
        c.publish(PREFIX+'/health',json.dumps(self.engine.health()))
    def start(self):
        self.connect();self.thread=threading.Thread(target=self.loop,daemon=True);self.thread.start();return self
    def loop(self):
        last=0
        while not self.stop.is_set():
            try:
                message=self.client.get(.2)
                with self.lock:
                    if message:
                        topic,body=message
                        events=self.engine.control(json.loads(body)) if topic.endswith('/control') else self.engine.window(body)
                        for name,obj in events:self.client.publish(PREFIX+'/'+name,json.dumps(obj))
                    if time.monotonic()-last>=1:
                        self.client.publish(PREFIX+'/health',json.dumps(self.engine.health()));last=time.monotonic()
            except (ConnectionError,OSError):
                if self.stop.wait(.2):break
                try:self.connect()
                except OSError:continue
            except (ValueError,KeyError,TypeError) as exc:
                self.client.publish(PREFIX+'/health',json.dumps(dict(self.engine.health(),control_error=str(exc))))
    def disconnect_for_test(self):
        # Simulates a host connection outage. It is not ESP32 Wi-Fi evidence.
        self.client.close(graceful=False)
    def close(self):
        self.stop.set()
        if self.client:
            try:self.client.publish(PREFIX+'/status',json.dumps(dict(online=False,execution='host_simulation',device_id='host-simulator')),retain=True)
            except (OSError,ConnectionError):pass
            self.client.close()
        if hasattr(self,'thread'):self.thread.join(timeout=3)


def main():
    from pc.settings import mqtt_settings
    from pathlib import Path
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--host');p.add_argument('--port',type=int);p.add_argument('--config',type=Path)
    args=p.parse_args();s=Service(**mqtt_settings(args.config,args.host,args.port)).start()
    print('HOST SIMULATOR ready; no device claims',flush=True)
    try:
        while True:time.sleep(1)
    except KeyboardInterrupt:s.close()


if __name__=='__main__':main()
