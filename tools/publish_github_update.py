"""Publish an explicitly reviewed snapshot from ordinary Windows PowerShell.

The managed agent cannot write through the current GitHub integration or run
Git's network/MSYS helpers. This script runs under the user's normal Git
credentials, preserves the original working copy, never force-pushes, and
rejects a changed remote main before publication.
"""
import argparse
import datetime
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import uuid
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from tools.prepare_github_publication import prepare, PLAN

ROOT=Path(__file__).resolve().parents[1]
WORK=ROOT/'tmp/github_publication'
READY=WORK/'ready.json'
STATUS=WORK/'status.json'
REPO='https://github.com/mct462-bearing-team/Edge-Based-Bearing-Fault-Diagnosis-and-Maintenance-Alerting-Using-TinyML-on-ESP32.git'
FROZEN=('ml/','pc/','firmware/','models/','contracts/','fixtures/','docs/evidence/progress2/')
ACCEPTANCE='docs/decisions/PROGRESS2_REQUESTER_ACCEPTANCE.json'


def digest(path):return hashlib.sha256(path.read_bytes()).hexdigest()
def write(path,obj):path.parent.mkdir(parents=True,exist_ok=True);path.write_text(json.dumps(obj,indent=2)+'\n',encoding='utf-8')
def git(args,cwd,capture=False):
    r=subprocess.run(['git',*args],cwd=cwd,check=True,stdout=subprocess.PIPE if capture else None)
    return r.stdout.decode('utf-8',errors='replace').strip() if capture else None
def inside(base,path):
    if not path.resolve().is_relative_to(base.resolve()):raise ValueError('Path leaves publication directory')


def prepare_snapshot():
    prepare();plan=json.loads(PLAN.read_text(encoding='utf-8'))
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    snapshot=WORK/('snapshot-'+stamp+'-'+uuid.uuid4().hex[:8]);snapshot.mkdir(parents=True)
    for entry in plan['files']:
        source=ROOT/entry['path'];target=snapshot/entry['path'];inside(ROOT,source);inside(snapshot,target)
        if digest(source)!=entry['sha256']:raise ValueError('Reviewed file changed: '+entry['path'])
        target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(source,target)
    ready=dict(repository=REPO,base_sha=plan['base_sha'],branch='contract/progress2-update-'+stamp.lower(),
               snapshot=snapshot.relative_to(ROOT).as_posix(),files=plan['files'],prepared_utc=stamp,
               original_working_copy_git_metadata_untouched=True)
    write(READY,ready)
    write(STATUS,dict(state='PREPARED_NOT_UPLOADED',files=len(plan['files']),branch=ready['branch'],base_sha=ready['base_sha']))
    print('Reviewed publication snapshot ready:',len(plan['files']),'files. No upload has occurred.',flush=True)


def publish():
    ready=json.loads(READY.read_text(encoding='utf-8'));snapshot=ROOT/ready['snapshot'];inside(WORK,snapshot)
    for entry in ready['files']:
        if digest(snapshot/entry['path'])!=entry['sha256'] or digest(ROOT/entry['path'])!=entry['sha256']:
            raise ValueError('File changed after publication review: '+entry['path'])
    if git(['rev-parse','HEAD'],ROOT,True)!=ready['base_sha']:raise ValueError('Local base moved; request a fresh publication review')
    checkout=WORK/('checkout-'+uuid.uuid4().hex[:12]);inside(WORK,checkout)
    print('Creating an isolated publication checkout. Your original working files and Git index are preserved.',flush=True)
    git(['clone','--no-hardlinks',str(ROOT),str(checkout)],ROOT)
    git(['remote','set-url','origin',ready['repository']],checkout)
    print('Checking latest GitHub main with your normal Git credentials...',flush=True)
    git(['fetch','origin','main'],checkout)
    remote=git(['rev-parse','origin/main'],checkout,True)
    if remote!=ready['base_sha']:
        write(STATUS,dict(state='REMOTE_CHANGED_REVIEW_REQUIRED',expected=ready['base_sha'],actual=remote))
        raise ValueError('Remote main changed since review. No files were pushed; ask for reconciliation with the new main.')
    git(['checkout','-b',ready['branch']],checkout)
    for entry in ready['files']:
        dest=checkout/entry['path'];inside(checkout,dest);dest.parent.mkdir(parents=True,exist_ok=True)
        shutil.copyfile(snapshot/entry['path'],dest)
    paths=WORK/'stage_paths.nul';paths.write_bytes(b'\0'.join(e['path'].encode('utf-8') for e in ready['files'])+b'\0')
    git(['add','--pathspec-from-file='+str(paths),'--pathspec-file-nul'],checkout)
    # Hash-bound artifacts must retain their exact bytes, including line endings.
    for entry in ready['files']:
        if entry['path'].startswith(FROZEN) or entry['path']==ACCEPTANCE:
            blob=subprocess.check_output(['git','show',':'+entry['path']],cwd=checkout)
            if hashlib.sha256(blob).hexdigest()!=entry['sha256']:raise ValueError('Git changed a frozen artifact: '+entry['path'])
    print('Running clean-checkout hygiene and regression tests before any push...',flush=True)
    subprocess.run([sys.executable,'tools/check_bootstrap.py'],cwd=checkout,check=True)
    subprocess.run([sys.executable,'-m','pytest','-q','--disable-warnings'],cwd=checkout,check=True)
    git(['commit','-m','feat: complete Progress 2 TinyML pipeline and measured ESP32 validation'],checkout)
    head=git(['rev-parse','HEAD'],checkout,True)
    write(STATUS,dict(state='COMMITTED_NOT_UPLOADED',head=head,branch=ready['branch'],checkout=checkout.relative_to(ROOT).as_posix()))
    print('Uploading the reviewed branch (no force push)...',flush=True)
    git(['push','origin','HEAD:refs/heads/'+ready['branch']],checkout)
    status=dict(state='BRANCH_UPLOADED',head=head,branch=ready['branch'],checkout=checkout.relative_to(ROOT).as_posix(),
                compare_url=ready['repository'].removesuffix('.git')+'/compare/main...'+ready['branch']+'?expand=1')
    write(STATUS,status)
    print('Attempting a normal fast-forward update of main; GitHub branch rules remain in force.',flush=True)
    try:git(['push','origin','HEAD:refs/heads/main'],checkout)
    except subprocess.CalledProcessError:
        print('The branch was uploaded; main was not updated. A PR/review or a changed remote may require follow-up.',flush=True)
        print(status['compare_url'],flush=True);return 2
    published=git(['ls-remote','origin','refs/heads/main'],checkout,True).split()[0]
    if published!=head:raise ValueError('Published main moved during verification; inspect GitHub before retrying')
    status.update(state='PUBLISHED_MAIN',verified_main_sha=published,
                  commit_url=ready['repository'].removesuffix('.git')+'/commit/'+head)
    write(STATUS,status)
    print('PUBLISHED AND VERIFIED: '+status['commit_url'],flush=True)
    print('Original working-copy Git metadata is unchanged. Status: tmp/github_publication/status.json',flush=True)
    return 0


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('action',choices=['prepare','publish']);a=p.parse_args()
    try:
        if a.action=='prepare':prepare_snapshot()
        else:raise SystemExit(publish())
    except Exception as exc:
        print('Publication stopped: '+str(exc),file=sys.stderr);raise SystemExit(1)
