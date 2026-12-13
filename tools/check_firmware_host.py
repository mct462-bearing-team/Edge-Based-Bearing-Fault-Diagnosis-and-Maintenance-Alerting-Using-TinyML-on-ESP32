"""Compare native C++ firmware features/parser to Python. NOT device parity."""
import argparse
import os
import struct
import subprocess
import sys
import uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from ml.feature_reference import FEATURE_NAMES,features
from pc.common import EVIDENCE,PREP,ROOT,sha,write_csv,write_json
from pc.protocol import crc,pack


def main():
    out=PREP/'native_check';out.mkdir(parents=True,exist_ok=True)
    vc=Path(os.environ.get('ProgramFiles','C:/Program Files'))/'Microsoft Visual Studio/2022/Community/Common7/Tools/VsDevCmd.bat'
    if not vc.is_file():raise RuntimeError('MSVC x64 environment is required for this host check')
    exe=out/'firmware_host.exe'
    batch=out/'host_build.cmd'
    batch.write_text(f'@echo off\ncall "{vc}" -arch=x64 -host_arch=x64 >nul\nif errorlevel 1 exit /b 1\ncl /nologo /EHsc /std:c++17 /O2 /fp:strict /Fe:"{exe}" /Fo:"{out}\\\\" firmware\\host_check.cpp firmware\\main\\features.cpp firmware\\main\\protocol.cpp\nexit /b %errorlevel%\n',encoding='utf-8')
    build=subprocess.run([os.environ.get('COMSPEC','cmd.exe'),'/d','/c',str(batch)],cwd=ROOT,capture_output=True,text=True)
    (out/'build.txt').write_text(build.stdout+build.stderr,encoding='utf-8')
    if build.returncode:raise RuntimeError(build.stdout+build.stderr)
    arrays=np.vstack([np.frombuffer((ROOT/'fixtures/golden/windows.bin').read_bytes(),dtype='<f4').reshape(10,2048),np.load(PREP/'validation_windows.npy',allow_pickle=False)])
    raw_path=out/'input.bin';raw_path.write_bytes(np.asarray(arrays,dtype='<f4').tobytes())
    subprocess.run([str(exe),'features',str(raw_path),str(out/'features.bin')],check=True,cwd=ROOT)
    actual=np.frombuffer((out/'features.bin').read_bytes(),dtype='<f4').reshape(-1,17)
    reference=np.stack([features(w) for w in arrays]);error=np.abs(actual-reference)
    tolerance=np.maximum(1e-5,.01*np.abs(reference))
    table=[dict(index=j+1,name=name,max_absolute_difference=float(error[:,j].max()),
                max_percent_difference_nonzero_pc=float(np.max(np.divide(100*error[:,j],np.abs(reference[:,j]),out=np.zeros(len(reference)),where=np.abs(reference[:,j])>1e-12))),
                pass_1percent=bool(np.all(error[:,j]<=tolerance[:,j]))) for j,name in enumerate(FEATURE_NAMES)]
    rid,wid=str(uuid.uuid4()),str(uuid.uuid4());good=pack(rid,wid,0,np.zeros(2048,dtype=np.float32))
    cases=[(good,0),(good[:-1],1),(good+b'x',2)]
    for offset in [0,4,5,6,44,46,47,48,52,60]:
        bad=bytearray(good);bad[offset]^=1;struct.pack_into('<I',bad,56,crc(bad));cases.append((bytes(bad),2))
    bad=bytearray(good);bad[-1]^=1;cases.append((bytes(bad),2))
    bad=bytearray(good);struct.pack_into('<f',bad,64,float('nan'));struct.pack_into('<I',bad,56,crc(bad));cases.append((bytes(bad),2))
    path=out/'packets.bin';path.write_bytes(b''.join(struct.pack('<I',len(b))+b for b,_ in cases))
    subprocess.run([str(exe),'packets',str(path),str(out/'packet_status.bin')],check=True,cwd=ROOT)
    observed=np.frombuffer((out/'packet_status.bin').read_bytes(),dtype='<u4').tolist()
    assert observed==[expected for _,expected in cases],observed
    result=dict(execution='native_windows_host',not_device_evidence=True,windows=len(arrays),features=17,
                all_features_within_1percent=all(r['pass_1percent'] for r in table),packet_cases=len(cases),all_packet_cases_passed=True,
                source_hashes={p:sha(ROOT/p) for p in ['firmware/main/features.cpp','firmware/main/protocol.cpp','firmware/host_check.cpp']})
    write_csv(EVIDENCE/'native_cpp_feature_comparison.csv',table);write_json(EVIDENCE/'native_cpp_checks.json',result)
    print(result)
    if not result['all_features_within_1percent']:raise SystemExit(1)


if __name__=='__main__':main()
