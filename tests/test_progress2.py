"""Meaningful leakage, anti-alias, protocol and evaluator failure checks."""
import json
import struct
import time
import threading
import urllib.request
import uuid
import zlib
from pathlib import Path

import numpy as np
import pytest
from scipy.io import savemat

from ml.prepare import load_nonfinal,prepare_recording
from ml.normalization import fit_normalization,normalize
from pc.alerts import Alert
from pc.common import classification,sha,write_json
from pc.evaluator import evaluate
from pc.mqtt import Client,extract,frame
from pc.protocol import HEADER,PacketError,crc,pack,unpack
from pc.simulator import Engine
from pc.store import Store,validate_result
from pc.test_broker import Broker
from pc.dashboard import snapshot,server_for


def ids():return str(uuid.uuid4()),str(uuid.uuid4())


def test_final_guard_precedes_any_source_access(tmp_path,monkeypatch):
    def forbidden(*a,**k):raise AssertionError('A final source was accessed')
    monkeypatch.setattr('ml.prepare.sha',forbidden);monkeypatch.setattr('ml.prepare.loadmat',forbidden)
    with pytest.raises(ValueError,match='sealed'):load_nonfinal({'split':'final','hp':'3'},tmp_path)


def test_explicit_channel_hash_and_samples(tmp_path):
    path=tmp_path/'container.mat'
    savemat(path,{'X098_DE_time':np.zeros(8192),'X099_DE_time':np.ones(8192)})
    row=dict(split='validation',hp='2',file_name=path.name,source_sha256=sha(path),channel_key='X099_DE_time',sample_count='8192')
    assert np.array_equal(load_nonfinal(row,tmp_path),np.ones(8192))
    row['source_sha256']='0'*64
    with pytest.raises(ValueError,match='SHA'):load_nonfinal(row,tmp_path)


def test_anti_alias_filter_and_single_conversion():
    t=np.arange(48000)/48000
    x=np.sin(2*np.pi*1000*t)+np.sin(2*np.pi*10000*t)
    y=prepare_recording(x,48000)
    assert len(y)==12000 and y.dtype==np.dtype('<f4')
    a=np.abs(np.fft.rfft(y[1200:-1200]))
    assert a[2000*len(y[1200:-1200])//12000]<.01*a[1000*len(y[1200:-1200])//12000]
    assert np.array_equal(prepare_recording(y,12000),y)
    with pytest.raises(ValueError):prepare_recording(np.full(4096,np.nan),12000)


def test_normalization_only_training_and_zero_std():
    a=np.tile(np.arange(17),(4,1)).astype(np.float32)
    mean,std=fit_normalization(a)
    assert np.all(std>=1e-6) and np.array_equal(normalize(a,mean,std),np.zeros_like(a))
    before=mean.copy();validation=np.full((3,17),999,dtype=np.float32)
    normalize(validation,mean,std);assert np.array_equal(mean,before)
    with pytest.raises(ValueError):normalize(a,mean,np.zeros(17))


def test_packet_neutral_header_scale_crc_corruption():
    rid,wid=ids();raw=np.arange(2048,dtype=np.float32)
    packet=pack(rid,wid,0,raw);assert len(packet)==8256
    fields=HEADER.unpack_from(packet);assert fields[-1]==1.0 and fields[4]==uuid.UUID(rid).bytes
    assert np.array_equal(unpack(packet)['samples'],raw)
    bad=bytearray(packet);bad[-1]^=1
    with pytest.raises(PacketError,match='CRC'):unpack(bad)
    struct.pack_into('<f',bad,60,2.0);struct.pack_into('<I',bad,56,crc(bad))
    with pytest.raises(PacketError,match='scale'):unpack(bad)
    with pytest.raises(PacketError) as exc:unpack(packet[:-1])
    assert exc.value.category=='incomplete'
    with pytest.raises(ValueError):pack(str(uuid.uuid1()),wid,0,raw)


class Dummy:
    model_sha='a'*64
    def __init__(self):self.calls=0
    def predict(self,samples):
        self.calls+=1
        return dict(class_index=0,confidence=.8,feature_us=None,normalize_us=None,inference_us=None,
                    host_feature_us=10,host_normalize_us=2,host_inference_us=3)


def test_duplicate_no_reinfer_out_of_order_skip_and_counts():
    m=Dummy();e=Engine(m);rid,wid=ids()
    e.control(dict(action='START',run_id=rid,variant='V1',model_sha=m.model_sha,expected_count=3))
    raw=np.zeros(2048);p=pack(rid,wid,0,raw)
    result=[r for t,r in e.window(p) if t=='result'][0]
    e.window(p);assert m.calls==1 and e.counts['duplicate']==1
    e.window(pack(rid,str(uuid.uuid4()),2,raw));assert e.counts['out_of_order']==1
    # Same identity with different raw samples cannot masquerade as a duplicate.
    e.window(pack(rid,wid,0,np.ones(2048)));assert e.counts['corrupted']==1
    e.control(dict(action='SKIP',run_id=rid,seq=1));e.control(dict(action='SKIP',run_id=rid,seq=1))
    e.window(pack(rid,str(uuid.uuid4()),2,raw));e.control(dict(action='END',run_id=rid))
    assert e.counts['accepted_unique']==2 and e.counts['missing_final']==1 and m.calls==2
    validate_result(result,rid,m.model_sha)
    result['feature_us']=123
    with pytest.raises(ValueError,match='Host'):validate_result(result,rid,m.model_sha)


def test_alert_hysteresis_missing_is_not_healthy():
    a=Alert()
    assert [a.update(c) for c in [0,0,1,1,1]]==[False,False,False,False,True]
    assert a.active  # no call for missing result; state preserved
    assert [a.update(0) for _ in range(5)]==[True,True,True,True,False]


def test_store_idempotent_and_key_free(tmp_path):
    s=Store(tmp_path/'public.sqlite');rid,wid=ids()
    obj=dict(run_id=rid,window_id=wid,seq=0,class_index=2,confidence=.8)
    assert s.result(obj) and not s.result(obj)
    assert s.db.execute('SELECT COUNT(*) FROM results').fetchone()[0]==1
    columns=[r[1] for r in s.db.execute('PRAGMA table_info(results)')]
    assert not {'true_class','recording_id','file_name','split'} & set(columns)
    s.close()


def test_dashboard_completed_and_stale_do_not_show_live(tmp_path):
    path=tmp_path/'public.sqlite';s=Store(path)
    s.state('status',{'online':True,'execution':'host_simulation','last_seen_monotonic':time.monotonic()-10})
    assert not snapshot(path)['online']
    s.touch();assert snapshot(path)['online']
    s.state('completed',True)
    assert snapshot(path)['completed'] and not snapshot(path)['online']
    s.close()


def test_dashboard_http_serves_only_prediction_state(tmp_path):
    path=tmp_path/'public.sqlite';s=Store(path)
    s.state('run',{'execution':'host_simulation','run_id':str(uuid.uuid4())})
    s.state('completed',True);s.close()
    server=server_for(path)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    url=f'http://127.0.0.1:{server.server_address[1]}'
    try:
        opener=urllib.request.build_opener(urllib.request.ProxyHandler({}))
        with opener.open(url+'/',timeout=3) as response:assert b'HOST SIMULATION' in response.read()
        with opener.open(url+'/api/state',timeout=3) as response:obj=json.load(response)
        assert obj['completed'] and not obj['online'] and obj['state']['run']['execution']=='host_simulation'
        assert 'true_class' not in json.dumps(obj)
    finally:server.shutdown();server.server_close();thread.join(2)


def test_result_rejects_foreign_fields_ids_and_nonfinite_device_time():
    rid,wid=ids();e=Engine(Dummy())
    e.control(dict(action='START',run_id=rid,variant='V1',model_sha='a'*64,expected_count=1))
    obj=[r for t,r in e.window(pack(rid,wid,0,np.zeros(2048))) if t=='result'][0]
    with pytest.raises(ValueError):validate_result(dict(obj,true_class=0),rid,'a'*64)
    with pytest.raises(ValueError):validate_result(dict(obj,run_id=str(uuid.uuid4())),rid,'a'*64)
    with pytest.raises(ValueError):validate_result(dict(obj,execution='esp32',feature_us=float('inf'),normalize_us=1,inference_us=1),rid,'a'*64)


def test_mqtt_fragmentation_retained_and_will():
    original=frame(0x30,b'x'*8256);buf=bytearray()
    for part in [original[:1],original[1:3],original[3:100],original[100:]]:
        buf.extend(part)
        parsed=extract(buf)
    assert parsed==(0x30,b'x'*8256)
    with Broker() as b:
        rx=Client('rx',port=b.port).connect();rx.subscribe('status')
        tx=Client('tx',port=b.port,will=('status',b'offline',True)).connect()
        tx.publish('status',b'online',retain=True);assert rx.get(2)==('status',b'online')
        tx.close(graceful=False);assert rx.get(2)==('status',b'offline')
        later=Client('later',port=b.port).connect();later.subscribe('status');assert later.get(2)==('status',b'offline')
        later.close();rx.close()


def test_evaluator_does_not_hide_missing(tmp_path):
    rid,wid=ids();wid2=str(uuid.uuid4())
    write_json(tmp_path/'private/key.json',[dict(run_id=rid,window_id=wid,class_index=0,split='validation'),dict(run_id=rid,window_id=wid2,class_index=2,split='validation')])
    result=Dummy().predict(None)
    write_json(tmp_path/'outcomes.json',dict(run_id=rid,model_sha256='a'*64,execution='host_simulation',windows=[dict(run_id=rid,window_id=wid,seq=0,status='OK',result=result,elapsed_ms=1),dict(run_id=rid,window_id=wid2,seq=1,status='MISSING')],duplicate_results=1,out_of_order_receipts=0,invalid_results=0,device_counters={},elapsed_s=1,status_events=[],rate_policy='provisional'))
    m=evaluate(tmp_path)
    assert m['accuracy']==1 and m['coverage']==.5 and m['correct_over_all_sent']==.5
    assert m['statuses']=={'OK':1,'MISSING':1,'REJECTED':0}
    key=json.loads((tmp_path/'private/key.json').read_text());key[0]['split']='final';write_json(tmp_path/'private/key.json',key)
    with pytest.raises(ValueError,match='2 HP'):evaluate(tmp_path)
