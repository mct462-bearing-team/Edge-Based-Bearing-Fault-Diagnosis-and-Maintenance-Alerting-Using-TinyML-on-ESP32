"""Run genuine clean/fault/alert checks with one persistent live dashboard."""
import argparse
import subprocess
import sys
import threading
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pc.common import EVIDENCE,ROOT,read_json
from pc.dashboard import server_for


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--setup',action='store_true');p.add_argument('--port',default='COM7');p.add_argument('--dashboard-port',type=int,default=8502);p.add_argument('--rate',type=float,default=5)
    a=p.parse_args()
    if a.setup:subprocess.run([sys.executable,'tools/setup_device_network.py'],cwd=ROOT,check=True)
    path=lambda:ROOT/read_json(EVIDENCE/'latest_host_run.json')['relative_run_dir']/'public.sqlite'
    server=server_for(path,a.dashboard_port)
    thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
    print(f'LIVE dashboard: http://127.0.0.1:{a.dashboard_port}/ (follows each new run)',flush=True)
    try:
        for mode in ['clean','faults','alert']:
            command=[sys.executable,'tools/run_device_validation.py','--mode',mode,'--port',a.port,'--rate',str(a.rate)]
            if mode=='clean':command+=['--configure-device']
            subprocess.run(command,cwd=ROOT,check=True)
        print('Physical device runs complete. Dashboard remains available for review; Ctrl+C stops it.',flush=True)
        while True:thread.join(timeout=1)
    except KeyboardInterrupt:pass
    finally:server.shutdown();server.server_close();thread.join(timeout=2)


if __name__=='__main__':main()
