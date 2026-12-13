"""Capture genuine board UART JSON using the ESP-IDF Python (pyserial).

No expected values or predictions are substituted. Empty/partial runs fail.
"""
import argparse
import datetime
import hashlib
import json
import time
from pathlib import Path
import serial

ROOT=Path(__file__).resolve().parents[1]


def capture(port,command='PARITY',timeout=180,output=None):
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    folder=Path(output) if output else ROOT/'runs/device'/stamp
    folder.mkdir(parents=True,exist_ok=True)
    channel=serial.Serial();channel.port=port;channel.baudrate=115200;channel.timeout=1
    channel.dtr=False;channel.rts=False;channel.open()
    records=[];board=None;windows=[];began=False;completed=False;resent=False
    start=time.monotonic()
    try:
        time.sleep(1.5);channel.write((command+'\n').encode());channel.flush()
        with (folder/'serial.log').open('w',encoding='utf-8') as log:
            while time.monotonic()-start<timeout:
                line=channel.readline().decode('utf-8',errors='replace').strip()
                if not line:
                    if not began and not resent and time.monotonic()-start>12:
                        channel.write((command+'\n').encode());resent=True
                    continue
                log.write(line+'\n');log.flush()
                try:obj=json.loads(line)
                except ValueError:continue
                records.append(obj)
                if obj.get('type')=='board':board=obj
                elif obj.get('type')=='fatal':raise RuntimeError('Board reported: '+obj.get('reason','fatal error'))
                elif obj.get('type')==('golden_begin' if command=='GOLDEN' else 'parity_begin'):
                    began=True;windows=[]
                elif began and obj.get('type')==('golden_window' if command=='GOLDEN' else 'parity_window'):windows.append(obj)
                elif began and obj.get('type')==('golden_end' if command=='GOLDEN' else 'parity_end'):
                    completed=True;break
    finally:channel.close()
    (folder/'records.json').write_text(json.dumps(records,indent=2)+'\n',encoding='utf-8')
    expected=10 if command=='GOLDEN' else 20
    if not completed or not board or board.get('execution')!='esp32' or len(windows)!=expected or not all(w.get('ok') for w in windows):
        raise RuntimeError(f'Incomplete real board capture: complete={completed}, windows={len(windows)}; retained {folder}')
    model=json.loads((ROOT/'models/V1/model_manifest.json').read_text())
    if board.get('model_sha256')!=model['model_sha256']:raise RuntimeError('Board loaded a different model; capture retained')
    result=dict(execution='esp32',board_id=board['board_id'],cpu_mhz=board['cpu_mhz'],model_sha256=board['model_sha256'],
                board=board,windows=windows,serial_capture_sha256=hashlib.sha256((folder/'serial.log').read_bytes()).hexdigest(),
                started_utc=stamp,port=port,capture_method='UART 115200 from physical board; no expected-value substitution')
    path=folder/('golden_export.json' if command=='GOLDEN' else 'device_export.json')
    path.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    pointer=ROOT/'runs/device/latest.json'
    pointer.write_text(json.dumps({'relative_capture_dir':folder.relative_to(ROOT).as_posix(),'export':path.name},indent=2)+'\n',encoding='utf-8')
    if command=='PARITY':
        target=ROOT/'docs/evidence/progress2/device_board.json'
        target.write_text(json.dumps(board,indent=2)+'\n',encoding='utf-8')
    print('GENUINE DEVICE CAPTURE',path,flush=True)
    return path


def configure(port,path):
    config=json.loads(Path(path).read_text(encoding='utf-8-sig'))
    for key in ('ssid','password','host','port'):
        if key not in config:raise ValueError('Missing network setting: '+key)
    # Secrets go only to the board UART, not stdout, argument strings or logs.
    channel=serial.Serial();channel.port=port;channel.baudrate=115200;channel.timeout=1;channel.dtr=False;channel.rts=False;channel.open()
    try:
        time.sleep(1);channel.write(('CONFIG '+json.dumps(config,ensure_ascii=False)+'\n').encode('utf-8'));channel.flush()
        end=time.monotonic()+10
        while time.monotonic()<end:
            try:obj=json.loads(channel.readline().decode('utf-8',errors='replace'))
            except ValueError:continue
            if obj.get('type')=='configuration_saved':print('Network configuration saved on device; restarting.');return
        raise TimeoutError('Device did not acknowledge configuration')
    finally:channel.close()


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--port',default='COM7');parser.add_argument('--command',choices=['PARITY','GOLDEN'],default='PARITY');parser.add_argument('--timeout',type=float,default=180);parser.add_argument('--configure',type=Path);parser.add_argument('--outage',type=int)
    a=parser.parse_args()
    if a.outage:
        if not 1<=a.outage<=60:raise ValueError('Outage must be 1..60 seconds')
        channel=serial.Serial();channel.port=a.port;channel.baudrate=115200;channel.timeout=1;channel.dtr=False;channel.rts=False;channel.open()
        try:time.sleep(.3);channel.write(f'OUTAGE {a.outage}\n'.encode());channel.flush();print('Requested deliberate physical Wi-Fi outage; verify broker LWT/recovery separately.')
        finally:channel.close()
    elif a.configure:configure(a.port,a.configure)
    else:capture(a.port,a.command,a.timeout)
