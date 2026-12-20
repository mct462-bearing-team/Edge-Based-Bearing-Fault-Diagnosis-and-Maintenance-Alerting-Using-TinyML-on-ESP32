"""Prediction-only, offline dashboard. The public database is never modified."""
import argparse
import json
import math
import sqlite3
import statistics
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit
from pc.common import EVIDENCE, ROOT, read_json

CLASSES=('Healthy','Inner race','Outer race','Ball')
RESULT_KEYS=('seq','window_id','class_index','confidence','feature_us','normalize_us','inference_us',
             'host_feature_us','host_normalize_us','host_inference_us')
STATE_KEYS={
 'run':('run_id','execution','model_sha','expected_count','rate'),
 'alert':('active','rule'),
 'throughput':('unique_results','elapsed_s','windows_per_second'),
 'status':('online','execution','device_id','firmware_sha','model_sha','last_seen_monotonic','idf_version'),
 'health':('accepted_unique','rejected','incomplete','corrupted','duplicate','out_of_order','missing_final',
           'queue_drops','free_heap','low_water_heap','largest_free_block','arena_bytes','next_seq')
}
STATIC={'/static/logos/ainshams_foe.png':'ainshams_foe.png','/static/logos/uel.png':'uel.png'}


def clean_fields(value,keys):
    if not isinstance(value,dict):return {}
    return {k:value[k] for k in keys if k in value and
            (value[k] is None or isinstance(value[k],(str,bool,int)) or
             (isinstance(value[k],float) and math.isfinite(value[k])))}


def metric(values):
    vals=sorted(v for v in values if isinstance(v,(int,float)) and not isinstance(v,bool) and math.isfinite(v))
    if not vals:return {'median':None,'p95':None,'series':[]}
    q=.95*(len(vals)-1);a=int(q);b=min(a+1,len(vals)-1)
    return {'median':statistics.median(vals),'p95':vals[a]+(vals[b]-vals[a])*(q-a),'n':len(vals),'series':values[-120:]}


def snapshot(path):
    empty=dict(state={},results=[],counts=[0]*4,online=False,completed=False,last_status_age_s=None,
               connection='Offline',timeline=[],metrics={},identity={})
    try:
        path=Path(path).resolve()
        if not path.is_file():return dict(empty,error='No collector database yet')
        db=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True,timeout=1)
        try:
            raw={k:json.loads(v) for k,v in db.execute('SELECT key,value FROM state')}
            state={k:clean_fields(raw.get(k),keys) for k,keys in STATE_KEYS.items()}
            state['completed']=raw.get('completed') is True
            results=[]
            for payload, in db.execute('SELECT payload FROM results ORDER BY received_ns ASC'):
                r=clean_fields(json.loads(payload),RESULT_KEYS)
                if type(r.get('class_index')) is int and r['class_index'] in range(4):results.append(r)
        finally:db.close()
        counts=[0]*4
        recent=[];healthy=0;active=False;timeline=[]
        for r in results:
            c=r['class_index'];counts[c]+=1;recent=(recent+[c!=0])[-5:]
            healthy=healthy+1 if c==0 else 0
            active=(active or sum(recent)>=3) and healthy<5
            timeline.append(dict(seq=r.get('seq'),class_index=c,alert_reconstructed=active))
        status=state['status']; completed=state['completed']
        age=time.monotonic()-status.get('last_seen_monotonic',0)
        age=max(0,age) if status and age>=0 else None
        connection='Completed' if completed else 'Offline' if not status.get('online') else 'Stale' if age is None or age>=5 else 'Online'
        host=state['run'].get('execution')=='host_simulation'
        prefix='host_' if host else ''
        metrics={k:metric([r.get(prefix+k+'_us') for r in results]) for k in ('feature','inference')}
        metrics['end_to_end']=metric([]) # send timestamps are not stored in public SQLite
        identity={k:status.get(k) for k in ('device_id','firmware_sha','model_sha','idf_version')}
        if not host and identity.get('firmware_sha'):
            # Only use board metadata if the archived firmware identity matches exactly.
            board_path=EVIDENCE/'device_board.json'
            if board_path.is_file():
                board=read_json(board_path)
                if board.get('firmware_elf_sha256')==identity['firmware_sha']:
                    identity['idf_version']=board.get('idf_version') or board.get('esp_idf_version')
        return dict(state=state,results=results[-120:][::-1],counts=counts,online=connection=='Online',
                    last_status_age_s=age,completed=completed,connection=connection,
                    timeline=timeline,metrics=metrics,identity=identity)
    except (sqlite3.Error,ValueError,TypeError,OSError):
        return dict(empty,error='Collector database unavailable or not initialized')


PAGE="""<!doctype html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Bearing Condition &amp; Maintenance Monitor</title>
<style>
:root{color-scheme:light;--bg:#f2f5f8;--card:#fff;--text:#14283c;--muted:#607489;--line:#dbe4ec;--green:#16805f;--red:#b43b39;--blue:#397aa7}
body.dark{color-scheme:dark;--bg:#0d1928;--card:#172b3b;--text:#e9f2f9;--muted:#abc0d2;--line:#355066;--green:#5bdeb0;--red:#ff817c;--blue:#78bce8}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:15px system-ui, sans-serif}
main{max-width:1440px;margin:auto;padding:24px}header,.card{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:18px}
header{display:grid;grid-template-columns:150px 1fr 150px;align-items:center;gap:18px;text-align:center}
.logo{display:flex;justify-content:center;align-items:center;background:white;border-radius:8px;padding:6px;height:62px}.logo img{max-height:48px;max-width:100%}
h1{font-size:25px;margin:0 0 4px}h2{font-size:16px;margin:0 0 12px}p{margin:6px 0}small,.sub{color:var(--muted);font-size:12px}
.statusline{display:flex;align-items:center;gap:10px;flex-wrap:wrap;justify-content:space-between;padding:14px 2px}.pill{border:1px solid var(--line);padding:5px 10px;border-radius:24px;font-weight:700}
button{border:1px solid var(--line);background:var(--card);color:var(--text);border-radius:7px;padding:7px 12px;cursor:pointer}
.note{background:var(--card);border-left:4px solid var(--blue);padding:10px 14px;margin-bottom:12px;font-size:13px}
.grid{display:grid;gap:12px;margin-bottom:12px}.hero,.charts{grid-template-columns:1fr 1fr}.kpi{grid-template-columns:repeat(4,minmax(0,1fr))}.latency{grid-template-columns:repeat(3,minmax(0,1fr))}
.value{font-size:30px;font-weight:750;line-height:1.3}.hero .value{font-size:36px}.good{color:var(--green)}.bad{color:var(--red)}
.dots{display:flex;gap:7px;margin:9px 0}.dot{width:13px;height:13px;border-radius:50%;background:var(--line)}.dot.fault{background:#c84d4d}.dot.healthy{background:#16805f}
svg{width:100%;height:auto;display:block;overflow:visible}svg text{fill:var(--muted);font:11px system-ui}svg line{stroke:var(--line)}
.bar{height:12px;border-radius:6px;margin-top:4px;background:var(--line);overflow:hidden}.bar i{display:block;height:100%;border-radius:6px}
.dist{margin:10px 0}.dist label{display:flex;justify-content:space-between}
table{border-collapse:collapse;width:100%;table-layout:fixed;font-size:12px}th,td{padding:7px 5px;border-bottom:1px solid var(--line);text-align:left;overflow-wrap:anywhere}th{color:var(--muted)}
.health td:first-child{width:58%}.recent td:nth-child(3){font-weight:700}.identity{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:10px;word-break:break-all}
footer{margin:18px 0;font-size:12px;color:var(--muted);text-align:center}.card{min-width:0}.countlist{display:grid;grid-template-columns:repeat(2,1fr);gap:3px;font-size:13px}
@media(max-width:850px){header{grid-template-columns:90px 1fr 90px;gap:8px}h1{font-size:19px}main{padding:12px}.kpi{grid-template-columns:repeat(2,1fr)}.hero,.charts,.latency{grid-template-columns:1fr}}
@media(max-width:500px){header{grid-template-columns:1fr 1fr}header .title{grid-column:1/3;grid-row:1}.identity{grid-template-columns:1fr}.recent th:nth-child(2),.recent td:nth-child(2){display:none}.hero .value{font-size:28px}}
@media print{body{--bg:#fff;--text:#14283c;--card:#fff;--muted:#607489;--line:#dbe4ec}button{display:none}.card{break-inside:avoid}}
</style></head><body><main>
<header><div class="logo"><img src="/static/logos/ainshams_foe.png" alt="Ain Shams Faculty of Engineering"></div><div class="title"><h1>Bearing Condition &amp; Maintenance Monitor</h1><div class="sub">MCT 462 – Fall 2026 – TinyML on ESP32</div></div><div class="logo"><img src="/static/logos/uel.png" alt="University of East London"></div></header>
<div class="statusline"><div><span class="pill" id="connection">Loading</span> <small id="age"></small></div><small id="run">Run — | Model —</small><button id="theme">Dark mode</button></div><div class="note" id="note">Waiting for collector…</div>
<div class="grid hero"><section class="card"><h2>Machine condition</h2><div class="value" id="condition">—</div><p id="score">No result yet</p><small>Model score, not calibrated certainty</small></section>
<section class="card"><h2>Maintenance alert</h2><div class="value" id="alert">—</div><div class="dots" id="dots"></div><small>Alerts when 3 of last 5 are faulty; clears after 5 consecutive healthy predictions.</small></section></div>
<div class="grid kpi"><section class="card"><h2>Throughput</h2><div class="value" id="rate">—</div><small>windows/s (collector elapsed time)</small></section><section class="card"><h2>Feature extraction</h2><div class="value" id="feature">—</div><small id="featureP">Median / p95 µs</small></section><section class="card"><h2>Inference</h2><div class="value" id="inference">—</div><small id="inferenceP">Median / p95 µs</small></section><section class="card"><h2>Window accounting</h2><div class="countlist" id="account"></div><small>Rejected arrivals and unaccepted final windows are device counters.</small></section></div>
<div class="grid charts"><section class="card"><h2>Prediction timeline</h2><svg id="timeline" viewBox="0 0 560 236" aria-label="Prediction timeline"></svg><small>Sequence axis; alert strip reconstructed from predictions (private boundary resets are not available).</small></section><section class="card"><h2>Class distribution</h2><div id="distribution"></div></section></div>
<div class="grid latency"><section class="card"><h2>Feature latency (µs)</h2><svg id="featureChart" viewBox="0 0 360 118"></svg></section><section class="card"><h2>Inference latency (µs)</h2><svg id="inferenceChart" viewBox="0 0 360 118"></svg></section><section class="card"><h2>End-to-end latency (ms)</h2><p>Not available in public SQLite</p><small>Requires paired PC send/result timestamps; no estimated device measurement.</small></section></div>
<div class="grid charts"><section class="card"><h2>Device health</h2><table class="health"><thead><tr><th>Counter</th><th>Value</th></tr></thead><tbody id="health"></tbody></table></section><section class="card"><h2>Recent unique results</h2><table class="recent"><thead><tr><th>Seq</th><th>UUID</th><th>Class</th><th>Score</th><th>Feature µs</th><th>Inference µs</th></tr></thead><tbody id="rows"></tbody></table></section></div>
<section class="card"><h2>Device and run identity</h2><div class="identity" id="identity"></div></section>
<footer>Michael Hany Shawky · 23P0409 | Youssef Gerges Ayad · 23P0413 | Paula Adel Harby · 23P0405<br>MCT 462 · Prediction-only database – labels are never sent to the device or shown here.</footer></main>
<script>
const names=['Healthy','Inner race','Outer race','Ball'], colors=['#16805f','#d47723','#bd4542','#795abd'];
const e=id=>document.getElementById(id),text=(id,s)=>e(id).textContent=s, el=(tag,t)=>{const n=document.createElement(tag);n.textContent=t;return n}, fmt=(n,d=0)=>typeof n==='number'&&Number.isFinite(n)?n.toFixed(d):'—',short=v=>typeof v==='string'?v.slice(0,8):'—';
function svg(tag,attrs,t){let n=document.createElementNS('http://www.w3.org/2000/svg',tag);Object.entries(attrs).forEach(([k,v])=>n.setAttribute(k,v));if(t!==undefined)n.textContent=t;return n}
function add(s,tag,attrs,t){s.append(svg(tag,attrs,t))}
function chartTimeline(a){const s=e('timeline');s.replaceChildren();const rows=a.slice(-120), x=i=>104+i*438/Math.max(rows.length-1,1),y=c=>28+c*41;
names.forEach((n,c)=>{add(s,'text',{x:2,y:y(c)+4},n);add(s,'line',{x1:104,y1:y(c),x2:542,y2:y(c)})});
if(!rows.length){add(s,'text',{x:230,y:112},'No results');return}
let path='M '+x(0)+' '+y(rows[0].class_index);rows.slice(1).forEach((r,i)=>{path+=' H '+x(i+1)+' V '+y(r.class_index);if(r.alert_reconstructed&&!rows[i].alert_reconstructed)add(s,'line',{x1:x(i+1),x2:x(i+1),y1:12,y2:202,style:'stroke:#bd4542;stroke-dasharray:4 3'})});
add(s,'path',{d:path,fill:'none',stroke:'#397aa7','stroke-width':2.5});add(s,'text',{x:2,y:193},'Alert state');rows.forEach((r,i)=>add(s,'rect',{x:x(i),y:182,width:Math.max(1,438/rows.length),height:14,fill:r.alert_reconstructed?'#bd4542':'#16805f'}));add(s,'text',{x:106,y:219},'Seq '+rows[0].seq);add(s,'text',{x:542,y:219,'text-anchor':'end'},'Seq '+rows.at(-1).seq)}
function spark(id,m){const s=e(id);s.replaceChildren();let a=(m?.series||[]).filter(Number.isFinite);if(!a.length){add(s,'text',{x:100,y:60},'No timing samples');return}let max=Math.max(1,...a,m.p95),x=i=>42+i*304/Math.max(1,a.length-1),y=n=>94-n*78/max;add(s,'line',{x1:42,y1:94,x2:346,y2:94});for(const [k,c] of [['median','#16805f'],['p95','#bd4542']]){add(s,'line',{x1:42,x2:346,y1:y(m[k]),y2:y(m[k]),style:'stroke:'+c+';stroke-dasharray:5 4'});let lx=k==='median'?42:150;add(s,'line',{x1:lx,x2:lx+20,y1:109,y2:109,style:'stroke:'+c+';stroke-dasharray:5 4'});add(s,'text',{x:lx+24,y:112},k)}add(s,'polyline',{points:a.map((n,i)=>x(i)+','+y(n)).join(' '),stroke:'#397aa7',fill:'none','stroke-width':'1.7'});add(s,'text',{x:346,y:112,'text-anchor':'end'},'Recent samples');add(s,'text',{x:346,y:12,'text-anchor':'end'},fmt(max)+' µs')}
function render(d){let s=d.state||{},r=d.results?.[0],run=s.run||{},h=s.health||{},host=run.execution==='host_simulation', c=d.connection||'Offline';text('connection',c);e('connection').className='pill '+(c==='Online'||c==='Completed'?'good':'bad');text('age',d.last_status_age_s==null?'Status age unavailable':fmt(d.last_status_age_s,1)+' s since status');text('run','Run '+short(run.run_id)+' | Model '+short(run.model_sha));e('run').title=(run.run_id||'')+' | '+(run.model_sha||'');text('note',new URLSearchParams(location.search).get('archive')==='1'?'ARCHIVED RECONSTRUCTION — stored predictions, not live acquisition':d.error|| (host?'HOST SIMULATION – no device timing claim':c==='Completed'?'Completed run · retained device predictions':c==='Offline'||c==='Stale'?'Device not online · last received predictions retained':'Live device data · verify board and model identity'));
text('condition',r?names[r.class_index]:'—');e('condition').style.color=r?colors[r.class_index]:'';text('score',r?fmt(r.confidence*100,1)+'%':'No result yet');text('alert',r?(s.alert?.active?'ACTIVE':'CLEAR'):'—');e('alert').className='value '+(s.alert?.active?'bad':'good');e('dots').replaceChildren();let rec=(d.results||[]).slice(0,5).reverse();for(let i=0;i<5;i++){let n=el('span','');n.className='dot '+(rec[i]?(rec[i].class_index===0?'healthy':'fault'):'');e('dots').append(n)}
text('rate',fmt(s.throughput?.windows_per_second,2));for(const k of ['feature','inference']){let m=d.metrics?.[k];text(k,fmt(m?.median));text(k+'P','Median µs · p95 '+fmt(m?.p95)+' µs'+(host?' · HOST':''));spark(k+'Chart',m)}
e('account').replaceChildren();[['OK',h.accepted_unique??d.counts?.reduce((a,b)=>a+b,0)],['Rejected',h.rejected],['Unaccepted',h.missing_final],['Duplicate',h.duplicate]].forEach(([k,v])=>e('account').append(el('span',k),el('strong',v??'—')));
chartTimeline(d.timeline||[]);e('distribution').replaceChildren();let total=(d.counts||[]).reduce((a,b)=>a+b,0);(d.counts||[0,0,0,0]).forEach((n,i)=>{let row=el('div','');row.className='dist';let label=el('label','');label.append(el('span',names[i]),el('strong',n+' · '+fmt(total?100*n/total:0,1)+'%'));let b=el('div',''),f=el('i','');b.className='bar';f.style.width=(total?100*n/total:0)+'%';f.style.background=colors[i];b.append(f);row.append(label,b);e('distribution').append(row)});
e('health').replaceChildren();['accepted_unique','rejected','incomplete','corrupted','duplicate','out_of_order','missing_final','queue_drops','free_heap','low_water_heap','largest_free_block','arena_bytes'].forEach(k=>{let row=el('tr',''),v=h[k],td=el('td',v??'—');if((k==='low_water_heap'&&v<20000)||(k==='queue_drops'&&v>0))td.className='bad';row.append(el('td',k.replaceAll('_',' ')),td);e('health').append(row)});
e('rows').replaceChildren();(d.results||[]).slice(0,15).forEach(v=>{let tr=el('tr','');[v.seq,short(v.window_id),names[v.class_index],fmt(v.confidence*100,1)+'%',fmt(v[host?'host_feature_us':'feature_us']),fmt(v[host?'host_inference_us':'inference_us'])].forEach((val,i)=>{let td=el('td',val??'—');if(i===2)td.style.color=colors[v.class_index];tr.append(td)});e('rows').append(tr)});
e('identity').replaceChildren();[['Board',d.identity?.device_id],['Firmware SHA',d.identity?.firmware_sha],['Model SHA',run.model_sha],['ESP-IDF',d.identity?.idf_version],['Execution',run.execution]].forEach(([k,v])=>{let a=el('div','');a.append(el('small',k),el('p',v??'—'));e('identity').append(a)})}
async function refresh(){try{const response=await fetch('/api/state',{cache:'no-store'});if(!response.ok)throw Error('HTTP '+response.status);render(await response.json())}catch{render({error:'Collector unavailable',connection:'Offline'})}}e('theme').addEventListener('click',()=>{document.body.classList.toggle('dark');text('theme',document.body.classList.contains('dark')?'Light mode':'Dark mode')});if(new URLSearchParams(location.search).get('view')==='full')document.querySelector('main').style.maxWidth='1440px';refresh();setInterval(refresh,1000)
</script></body></html>"""


def server_for(database,port=0):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):
            path=urlsplit(self.path).path
            if path=='/':data=PAGE.encode();mime='text/html; charset=utf-8'
            elif path=='/api/state':
                target=database() if callable(database) else database
                data=json.dumps(snapshot(target),allow_nan=False).encode();mime='application/json'
            elif path in STATIC:
                asset=ROOT/'pc/static/logos'/STATIC[path]
                if not asset.is_file():self.send_error(404);return
                data=asset.read_bytes();mime='image/png'
            else:self.send_error(404);return
            self.send_response(200);self.send_header('Content-Type',mime)
            self.send_header('Content-Length',str(len(data)));self.send_header('Cache-Control','no-store')
            self.send_header('X-Content-Type-Options','nosniff');self.end_headers();self.wfile.write(data)
        def log_message(self,*args):pass
    return ThreadingHTTPServer(('127.0.0.1',port),Handler)


def serve(database,port=8501):
    server=server_for(database,port)
    print(f'Dashboard http://127.0.0.1:{port}/ – prediction-only database',flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--database',type=Path);p.add_argument('--port',type=int,default=8501);a=p.parse_args()
    database=a.database or (lambda:ROOT/read_json(EVIDENCE/'latest_host_run.json')['relative_run_dir']/'public.sqlite')
    serve(database,a.port)

