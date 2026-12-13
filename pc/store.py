"""Prediction-only SQLite store. The private evaluator key is never read here."""
import json
import sqlite3
import time
from pathlib import Path

from pc.alerts import Alert
from pc.protocol import runtime_uuid


def validate_result(obj,run_id,model_sha):
    required={'schema_version','execution','run_id','window_id','seq','variant','model_sha','class_index','confidence','feature_us','normalize_us','inference_us'}
    allowed=required|{'host_feature_us','host_normalize_us','host_inference_us'}
    if not required<=obj.keys() or obj.keys()-allowed:raise ValueError('Result schema fields mismatch')
    if obj['schema_version']!=2 or obj['run_id']!=run_id or obj['model_sha']!=model_sha or obj['variant']!='V1':raise ValueError('Result run/model/version mismatch')
    runtime_uuid(obj['run_id']);runtime_uuid(obj['window_id'])
    if type(obj['seq']) is not int or obj['seq']<0 or type(obj['class_index']) is not int or obj['class_index'] not in range(4):raise ValueError('Result seq/class mismatch')
    if type(obj['confidence']) not in (int,float) or not 0<=obj['confidence']<=1:raise ValueError('Invalid confidence')
    if obj['execution'] not in ('host_simulation','esp32'):raise ValueError('Unknown execution source')
    for name in ('feature_us','normalize_us','inference_us'):
        v=obj[name]
        if obj['execution']=='host_simulation':
            if v is not None:raise ValueError('Host simulation cannot report device timing')
        elif type(v) not in (int,float) or not 0<=v<float('inf'):raise ValueError('Invalid device timing')
    for name in ('host_feature_us','host_normalize_us','host_inference_us'):
        if name in obj and (type(obj[name]) not in (int,float) or not 0<=obj[name]<float('inf')):raise ValueError('Invalid host timing')


class Store:
    def __init__(self,path):
        path=Path(path);path.parent.mkdir(parents=True,exist_ok=True)
        self.db=sqlite3.connect(path);self.db.execute('PRAGMA journal_mode=WAL')
        self.db.executescript('''CREATE TABLE IF NOT EXISTS results(run_id TEXT,window_id TEXT,seq INTEGER,class_index INTEGER,confidence REAL,received_ns INTEGER,payload TEXT,PRIMARY KEY(run_id,window_id),UNIQUE(run_id,seq));
        CREATE TABLE IF NOT EXISTS state(key TEXT PRIMARY KEY,value TEXT);
        CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY,kind TEXT,received_ns INTEGER,payload TEXT);''')
        self.alert=Alert();self.start=time.monotonic();self.accepted=0
    def reset_alert(self):self.alert.reset()
    def touch(self):
        row=self.db.execute('SELECT value FROM state WHERE key=?',('status',)).fetchone()
        status=json.loads(row[0]) if row else {'online':True}
        status['last_seen_monotonic']=time.monotonic();self.state('status',status)
    def state(self,key,value):
        self.db.execute('INSERT OR REPLACE INTO state VALUES(?,?)',(key,json.dumps(value)));self.db.commit()
    def event(self,kind,obj):
        self.db.execute('INSERT INTO events(kind,received_ns,payload) VALUES(?,?,?)',(kind,time.monotonic_ns(),json.dumps(obj)));self.db.commit()
    def result(self,obj):
        cur=self.db.execute('INSERT OR IGNORE INTO results VALUES(?,?,?,?,?,?,?)',(obj['run_id'],obj['window_id'],obj['seq'],obj['class_index'],obj['confidence'],time.monotonic_ns(),json.dumps(obj)))
        self.db.commit()
        if cur.rowcount:
            self.touch()
            self.accepted+=1
            self.state('alert',dict(active=self.alert.update(obj['class_index']),rule='3-of-last-5 faulty; clear after 5 consecutive healthy'))
            self.state('throughput',dict(unique_results=self.accepted,elapsed_s=time.monotonic()-self.start,windows_per_second=self.accepted/max(time.monotonic()-self.start,1e-9)))
        return bool(cur.rowcount)
    def close(self):self.db.close()
