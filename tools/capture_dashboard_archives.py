"""Script-capture archived, prediction-only database views, never a new hardware run."""
import argparse
import json
from pathlib import Path
import sqlite3
import subprocess
import sys
import threading
import time
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from pc.dashboard import server_for
from pc.common import EVIDENCE,read_json
from PIL import Image

def clone(run, target, cutoff=None, offline=False):
    """Historical data retained; status explicitly archived, never current connectivity."""
    source=sqlite3.connect((run/'public.sqlite').resolve().as_uri()+'?mode=ro',uri=True)
    if target.exists():target.unlink()
    dst=sqlite3.connect(target);source.backup(dst);source.close()
    if cutoff is not None:
        row=dst.execute('SELECT received_ns FROM results WHERE seq=?',(cutoff,)).fetchone()
        if row is None:raise ValueError('Cutoff missing')
        ts=row[0];dst.execute('DELETE FROM results WHERE received_ns>?',(ts,));dst.execute('DELETE FROM events WHERE received_ns>?',(ts,))
        for kind in ('status','health'):
            event=dst.execute('SELECT payload FROM events WHERE kind=? ORDER BY received_ns DESC LIMIT 1',(kind,)).fetchone()
            value=json.loads(event[0]) if event else {}
            if kind=='status':value['last_seen_monotonic']=time.monotonic();value['online']=not offline
            dst.execute('INSERT OR REPLACE INTO state VALUES (?,?)',(kind,json.dumps(value)))
        outcome=read_json(run/'outcomes.json')
        hist=[x for x in outcome['alert_history'] if x['seq']<=cutoff]
        dst.execute('INSERT OR REPLACE INTO state VALUES (?,?)',('alert',json.dumps({'active':hist[-1]['active'],'rule':'3-of-last-5 faulty; clear after 5 consecutive healthy'})))
        n=dst.execute('SELECT COUNT(*) FROM results').fetchone()[0]
        first=dst.execute('SELECT MIN(received_ns) FROM results').fetchone()[0];elapsed=(ts-first)/1e9
        dst.execute('INSERT OR REPLACE INTO state VALUES (?,?)',('throughput',json.dumps({'unique_results':n,'elapsed_s':elapsed,'windows_per_second':n/elapsed if elapsed else 0})))
        dst.execute('INSERT OR REPLACE INTO state VALUES (?,?)',('completed','false'))
    dst.commit();dst.close()

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--edge',default=r'C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe');a=parser.parse_args()
    temp=ROOT/'tmp/dashboard_archives';temp.mkdir(parents=True,exist_ok=True)
    edge=Path(a.edge)
    if not edge.exists():raise SystemExit('Edge not found')
    clean=next((ROOT/'runs/device_mqtt').glob('clean-*'));alert=next((ROOT/'runs/device_mqtt').glob('alert-*'));faults=next((ROOT/'runs/device_mqtt').glob('faults-*'))
    scenarios=[('clean',clean,20,False),('alert_active',alert,66,False),('alert',alert,None,False)]
    for name,run,seq,offline in scenarios:
        db=temp/(name+'.sqlite');clone(run,db,seq,offline)
        server=server_for(db);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        out=EVIDENCE/f'dashboard_archived_{name}.png'
        try:
            args=[str(edge),'--headless=new','--disable-gpu','--no-first-run','--disable-extensions',
                  '--disable-background-networking',f'--user-data-dir={temp / ("profile_"+name)}',
                  '--window-size=1440,1840','--hide-scrollbars','--virtual-time-budget=3500',
                  f'--screenshot={out}',f'http://127.0.0.1:{server.server_port}/?view=full&archive=1']
            proc=subprocess.run(args,capture_output=True,text=True,timeout=35,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
            if not out.is_file():raise RuntimeError(proc.stderr[-1000:])
            # No measurement alteration; screenshot shows archived values only.
            with Image.open(out) as im:print(name,im.size)
        finally:server.shutdown();server.server_close();thread.join()
if __name__=='__main__':main()
