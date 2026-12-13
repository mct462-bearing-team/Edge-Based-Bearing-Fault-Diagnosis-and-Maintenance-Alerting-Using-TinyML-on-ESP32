"""Offline read-only dashboard; serves only public prediction data on loopback."""
import argparse
import json
import sqlite3
import time
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path

from pc.common import EVIDENCE,ROOT,read_json


def snapshot(path):
    path=Path(path).resolve()
    if not path.is_file():return dict(error='No collector database yet',results=[],state={})
    db=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)
    try:
        state={k:json.loads(v) for k,v in db.execute('SELECT key,value FROM state')}
        rows=[json.loads(r[0]) for r in db.execute('SELECT payload FROM results ORDER BY received_ns DESC LIMIT 120')]
        counts=[0]*4
        for cls,n in db.execute('SELECT class_index,COUNT(*) FROM results GROUP BY class_index'):counts[cls]=n
        age=time.monotonic()-state.get('status',{}).get('last_seen_monotonic',0)
        online=bool(state.get('status',{}).get('online') and age<5 and not state.get('completed'))
        return dict(state=state,results=rows,counts=counts,online=online,last_status_age_s=max(0,age),completed=state.get('completed',False))
    finally:db.close()


PAGE='''<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>MCT462 | Bearing monitor</title>
<style>body{margin:0;background:#0b1325;color:#e7eef9;font:16px system-ui}main{max-width:1200px;margin:auto;padding:28px}h1{margin:4px 0}small{color:#9cb3d5}.banner{padding:12px;background:#624313;border:1px solid #b68b3a;border-radius:10px;margin:18px 0}.grid{display:grid;grid-template-columns:repeat(4,1fr);gap:14px}.card{background:#14223b;border:1px solid #29415f;border-radius:12px;padding:20px}.value{font-size:30px;font-weight:700;margin-top:8px}.row{display:grid;grid-template-columns:1fr 1fr;gap:14px;margin-top:14px}table{width:100%;border-collapse:collapse;font-size:14px}td,th{text-align:left;border-bottom:1px solid #29415f;padding:9px}pre{white-space:pre-wrap;color:#b9cfee;font-size:13px}.good{color:#5fe0b3}.warn{color:#ffd17b}svg{width:100%;height:160px}.bar{height:15px;background:#31b7a4;border-radius:4px;margin:6px 0}footer{margin-top:20px;color:#9cb3d5}@media(max-width:800px){.grid{grid-template-columns:1fr 1fr}.row{grid-template-columns:1fr}}</style>
<main><small>MCT462 / LOCAL BEARING MONITOR</small><h1>Bearing condition & maintenance</h1><div class="banner" id="banner">Loading collector...</div>
<div class="grid"><div class="card">Device / run<div class="value" id="online">--</div><small id="age"></small></div><div class="card">Latest prediction<div class="value" id="pred">--</div><small id="confidence"></small></div><div class="card">Maintenance alert<div class="value" id="alert">--</div><small>3 of last 5 faulty; 5 healthy to clear</small></div><div class="card">Achieved throughput<div class="value" id="rate">--</div><small>unique results / observed seconds</small></div></div>
<div class="row"><section class="card"><h3>Prediction counts</h3><div id="counts"></div></section><section class="card"><h3>Processing times</h3><div id="times"></div><small>Feature extraction and inference measured separately.</small></section></div>
<div class="row"><section class="card"><h3>Message counters</h3><pre id="counters"></pre></section><section class="card"><h3>Prediction history</h3><svg id="history" viewBox="0 0 600 160"></svg><small>Numeric predictions in received order. Class names are mapped on PC.</small></section></div>
<section class="card" style="margin-top:14px"><h3>Recent unique results</h3><table><thead><tr><th>Seq</th><th>Window UUID</th><th>Prediction</th><th>Confidence</th></tr></thead><tbody id="rows"></tbody></table></section><footer id="run"></footer></main>
<script>const names=['Healthy','Inner race','Outer race','Ball'];const e=id=>document.getElementById(id);async function refresh(){try{const d=await(await fetch('/api/state',{cache:'no-store'})).json();if(d.error){e('banner').textContent=d.error;return}let s=d.state,r=d.results[0],host=s.run?.execution==='host_simulation';e('banner').textContent=host?'HOST SIMULATION — real V1 on PC, no ESP32 parity or device timing claim. Provisional healthy rate policy.':'LIVE DEVICE DATA — verify board/model identity against the run manifest.';e('online').textContent=d.completed?'Completed':d.online?'Online':'Offline / stale';e('age').textContent='Status age: '+d.last_status_age_s.toFixed(1)+' s';e('pred').textContent=r?names[r.class_index]:'--';e('confidence').textContent=r?(100*r.confidence).toFixed(1)+'% model score (not calibrated certainty)':'';e('alert').textContent=s.alert?.active?'ACTIVE':'Clear';e('alert').className='value '+(s.alert?.active?'warn':'good');e('rate').textContent=(s.throughput?.windows_per_second||0).toFixed(2)+' /s';e('counts').innerHTML=d.counts.map((n,i)=>'<div>'+names[i]+' — '+n+'<div class="bar" style="width:'+Math.max(1,100*n/Math.max(...d.counts,1))+'%"></div></div>').join('');e('times').innerHTML=r?'<p>'+ (host?'Host feature: '+r.host_feature_us.toFixed(1)+' µs<br>Host inference: '+r.host_inference_us.toFixed(1)+' µs<br><b>ESP32 timings: not measured</b>':'ESP32 feature: '+r.feature_us+' µs<br>ESP32 inference: '+r.inference_us+' µs')+'</p>':'No result yet';e('counters').textContent=JSON.stringify(s.health||{},null,2);let pts=d.results.slice().reverse().map((r,i)=>[10+i*580/Math.max(d.results.length-1,1),140-r.class_index*40].join(',')).join(' ');e('history').innerHTML='<polyline fill="none" stroke="#5fe0b3" stroke-width="2" points="'+pts+'"/>';e('rows').innerHTML=d.results.slice(0,12).map(r=>'<tr><td>'+r.seq+'</td><td>'+r.window_id+'</td><td>'+names[r.class_index]+'</td><td>'+r.confidence.toFixed(4)+'</td></tr>').join('');e('run').textContent='Run '+(s.run?.run_id||'')+' | Model '+(s.run?.model_sha||'');}catch(err){e('banner').textContent='Collector unavailable: '+err.message}}refresh();setInterval(refresh,1000);</script></html>'''


def server_for(database,port=0):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            if self.path=='/':data=PAGE.encode();mime='text/html; charset=utf-8'
            elif self.path=='/api/state':
                target=database() if callable(database) else database
                data=json.dumps(snapshot(target),allow_nan=False).encode();mime='application/json'
            else:self.send_error(404);return
            self.send_response(200);self.send_header('Content-Type',mime);self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(data)
        def log_message(self,*args):pass
    return ThreadingHTTPServer(('127.0.0.1',port),Handler)


def serve(database,port=8501):
    server=server_for(database,port)
    print(f'Dashboard http://127.0.0.1:{port}/ — prediction-only database',flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--database',type=Path);p.add_argument('--port',type=int,default=8501);a=p.parse_args()
    database=a.database or (lambda:ROOT/read_json(EVIDENCE/'latest_host_run.json')['relative_run_dir']/'public.sqlite')
    serve(database,a.port)
