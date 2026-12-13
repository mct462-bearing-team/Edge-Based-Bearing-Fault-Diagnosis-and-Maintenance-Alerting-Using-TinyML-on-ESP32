"""Prepare a reviewed allowlist for publishing current work, never private runs."""
import argparse
import base64
import hashlib
import json
from pathlib import Path
import subprocess
import sys

ROOT=Path(__file__).resolve().parents[1]
PLAN=ROOT/'tmp/github_publication/manifest.json'
OBSOLETE={'deliverables/progress2_pc/MCT462_Progress2_PC_Report.pdf',
          'deliverables/progress2_pc/MCT462_Progress2_PC_Package.zip'}
FORBIDDEN=('data/','runs/','tmp/','.venv/','firmware/build/',
           'firmware/managed_components/','firmware/main/generated/')
PRIVATE_NAMES={'configs/local.toml','configs/device_network.local.json',
               'firmware/sdkconfig','firmware/sdkconfig.old','.env'}
TEXT_SUFFIXES={'.py','.md','.json','.txt','.csv','.toml','.yml','.yaml',
               '.h','.cpp','.c','.ps1','.html','.ini','.lock'}


def prepare():
    commands=[['git','diff','--name-only','HEAD','-z'],['git','ls-files','--others','--exclude-standard','-z']]
    paths=set()
    for command in commands:
        paths.update(p.decode('utf-8') for p in subprocess.check_output(command,cwd=ROOT).split(b'\0') if p)
    candidates=[]
    secrets=[]
    network=ROOT/'configs/device_network.local.json'
    if network.exists():
        settings=json.loads(network.read_text(encoding='utf-8-sig'))
        secrets=[settings[k].encode('utf-8') for k in ('password','mqtt_password') if settings.get(k) and len(settings[k])>=8]
    import zipfile
    for name in sorted(paths):
        if name in OBSOLETE:continue
        if name.startswith(FORBIDDEN) or name in PRIVATE_NAMES or Path(name).suffix in ('.mat','.pem','.key','.sqlite','.sqlite3','.db'):
            raise ValueError('Forbidden publication path: '+name)
        file=ROOT/name
        if not file.is_file():raise ValueError('Review deletion separately: '+name)
        raw=file.read_bytes()
        if any(secret in raw for secret in secrets):raise ValueError('Local secret matches selected file: '+name)
        if file.suffix=='.zip':
            with zipfile.ZipFile(file) as z:
                if z.testzip():raise ValueError('Bad ZIP: '+name)
                for member in z.namelist():
                    if member.startswith(FORBIDDEN) or member in PRIVATE_NAMES or member.endswith(('.mat','.pem','.key','.sqlite','.sqlite3','.db')):
                        raise ValueError('Forbidden ZIP member: '+name+' / '+member)
                    if any(secret in z.read(member) for secret in secrets):raise ValueError('Local secret matches ZIP member: '+member)
        text=Path(name).suffix in TEXT_SUFFIXES or Path(name).name in ('.gitignore','.gitattributes')
        if text:raw.decode('utf-8')
        blob=hashlib.sha1(b'blob '+str(len(raw)).encode()+b'\0'+raw).hexdigest()
        candidates.append(dict(path=name,size=len(raw),sha256=hashlib.sha256(raw).hexdigest(),git_blob_sha=blob,encoding='utf-8' if text else 'base64'))
    PLAN.parent.mkdir(parents=True,exist_ok=True)
    result=dict(base_sha=subprocess.check_output(['git','rev-parse','HEAD'],cwd=ROOT,text=True).strip(),files=candidates,
                excluded_obsolete=sorted(OBSOLETE),private_secret_values_printed=False)
    PLAN.write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(files=len(candidates),bytes=sum(p['size'] for p in candidates),binary_files=sum(p['encoding']=='base64' for p in candidates),plan='tmp/github_publication/manifest.json',private_secret_scan='PASS',zip_member_scan='PASS')))


def main():
    p=argparse.ArgumentParser();p.add_argument('action',choices=['prepare','manifest','file','texts']);p.add_argument('--path');p.add_argument('--offset',type=int,default=0);p.add_argument('--length',type=int,default=0);a=p.parse_args()
    if a.action=='prepare':prepare();return
    plan=json.loads(PLAN.read_text(encoding='utf-8'))
    if a.action=='manifest':print(json.dumps(plan,ensure_ascii=True));return
    if a.action=='texts':
        rows=[]
        for entry in plan['files']:
            if entry['encoding']!='utf-8':continue
            raw=(ROOT/entry['path']).read_bytes()
            if hashlib.sha256(raw).hexdigest()!=entry['sha256']:raise ValueError('File changed: '+entry['path'])
            rows.append(dict(path=entry['path'],mode='100644',type='blob',content=raw.decode('utf-8')))
        print(json.dumps(rows,ensure_ascii=True));return
    entry=next(f for f in plan['files'] if f['path']==a.path)
    raw=(ROOT/entry['path']).read_bytes()
    if hashlib.sha256(raw).hexdigest()!=entry['sha256']:raise ValueError('File changed after review')
    encoded=base64.b64encode(raw).decode('ascii')
    print(encoded[a.offset:a.offset+a.length] if a.length else encoded)


if __name__=='__main__':main()
