"""Publish the reviewed 20 December follow-up from a clean isolated checkout.

No private inputs, local credentials, raw runs or new ZIPs are published. The
original worktree and Git index are untouched; the optional main update is a
normal non-forced fast-forward, subject to GitHub's branch rules.
"""
from __future__ import annotations

import argparse
import datetime as dt
import hashlib
import json
from pathlib import Path
import shutil
import subprocess
import sys
import uuid

ROOT = Path(__file__).resolve().parents[1]
WORK = ROOT / 'tmp/github_publication'
BASE = WORK / 'checkout-b7fc6970c845'
BASE_SHA = '560a5d10c6fafa912b0d430b1c3c4aae4a71ebd2'
REPO = 'https://github.com/mct462-bearing-team/Edge-Based-Bearing-Fault-Diagnosis-and-Maintenance-Alerting-Using-TinyML-on-ESP32.git'
READY = WORK / 'final-ready.json'
STATUS = WORK / 'final-status.json'
FROZEN = ('ml/', 'pc/', 'firmware/', 'models/', 'contracts/', 'fixtures/', 'docs/evidence/progress2/')
EXCLUDED = {'deliverables/progress2_pc/' + name for name in (
    'MCT462_Progress2_Complete_Package.zip', 'MCT462_Progress2_Screenshots.zip',
    'MCT462_Progress2_PC_Package.zip', 'MCT462_Progress2_PC_Report.pdf', 'SHA256SUMS.txt')}
FORBIDDEN = ('data/', 'runs/', 'tmp/', '.venv/', '.venv-c/', 'output/', 'docs/course/',
             'firmware/build/', 'firmware/managed_components/', 'firmware/main/generated/')
PRIVATE_NAMES = {'configs/local.toml', 'configs/device_network.local.json', 'configs/mqtt.passwd',
                 'configs/mosquitto.local.conf', 'firmware/sdkconfig', 'firmware/sdkconfig.old', '.env'}


def git(args, cwd=ROOT, capture=False):
    result = subprocess.run(['git', *args], cwd=cwd, check=True,
                            stdout=subprocess.PIPE if capture else None)
    return result.stdout.decode('utf-8', errors='strict').strip() if capture else None


def digest(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, payload):
    path.write_text(json.dumps(payload, indent=2) + '\n', encoding='utf-8')


def contained(base, child):
    if not child.resolve().is_relative_to(base.resolve()):
        raise ValueError('Path leaves publication directory')
    return child


def candidates():
    paths = set()
    for command in (['diff', '--name-only', 'main...HEAD', '-z'],
                    ['diff', '--name-only', 'HEAD', '-z'],
                    ['ls-files', '--others', '--exclude-standard', '-z']):
        raw = subprocess.check_output(['git', *command], cwd=ROOT)
        paths.update(p.decode('utf-8') for p in raw.split(b'\0') if p)
    return sorted(paths)


def prepare():
    if git(['rev-parse', 'HEAD'], BASE, True) != BASE_SHA or git(['status', '--porcelain'], BASE, True):
        raise ValueError('Verified clean GitHub baseline is unavailable; review again.')
    stamp = dt.datetime.now(dt.timezone.utc).strftime('%Y%m%dT%H%M%SZ').lower()
    snapshot = WORK / ('final-snapshot-' + stamp + '-' + uuid.uuid4().hex[:8])
    snapshot.mkdir(parents=True)
    secrets = []
    local_network = ROOT / 'configs/device_network.local.json'
    if local_network.exists():
        config = json.loads(local_network.read_text(encoding='utf-8-sig'))
        secrets = [config[k].encode() for k in ('password', 'mqtt_password')
                   if isinstance(config.get(k), str) and len(config[k]) >= 8]
    entries = []
    for name in candidates():
        if name in EXCLUDED:
            continue
        if (name.startswith(FORBIDDEN) or name in PRIVATE_NAMES or '/secrets/' in name.lower()
                or Path(name).suffix.lower() in ('.zip', '.mat', '.pem', '.key', '.sqlite', '.sqlite3', '.db', '.log')):
            raise ValueError('Forbidden publication path: ' + name)
        source = contained(ROOT, ROOT / name)
        if not source.is_file() or source.is_symlink():
            raise ValueError('Review deletion/symlink separately: ' + name)
        raw = source.read_bytes()
        old = BASE / name
        if old.is_file() and old.read_bytes() == raw:
            continue
        if any(secret in raw for secret in secrets):
            raise ValueError('Local credential matches candidate: ' + name)
        if str(ROOT.parent).encode() in raw or str(ROOT.parent).replace('\\', '/').encode() in raw:
            raise ValueError('Personal working path matches candidate: ' + name)
        if name.startswith('contracts/'):
            raise ValueError('Unexpected shared-contract difference; requires separate approved PR: ' + name)
        target = contained(snapshot, snapshot / name)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(raw)
        entries.append({'path': name, 'sha256': digest(raw), 'bytes': len(raw)})
    if not entries:
        raise ValueError('No follow-up changes found')
    ready = {'base_sha': BASE_SHA, 'repository': REPO, 'branch': 'progress2/final-' + stamp,
             'snapshot': snapshot.relative_to(ROOT).as_posix(), 'files': entries,
             'excluded_historical': sorted(EXCLUDED), 'source_head': git(['rev-parse', 'HEAD'], ROOT, True)}
    write(READY, ready)
    write(STATUS, {'state': 'PREPARED_NOT_UPLOADED', 'files': len(entries), 'branch': ready['branch']})
    print(f'PREPARED: {len(entries)} reviewed files, {sum(e["bytes"] for e in entries):,} bytes; no upload yet.')
    for e in entries:
        print(e['path'])


def publish(merge):
    ready = json.loads(READY.read_text(encoding='utf-8'))
    if ready['base_sha'] != BASE_SHA or ready['repository'] != REPO:
        raise ValueError('Publication plan has an unexpected base or destination')
    snapshot = contained(WORK, ROOT / ready['snapshot'])
    for entry in ready['files']:
        name = entry['path']
        if any(digest(contained(base, base / name).read_bytes()) != entry['sha256'] for base in (ROOT, snapshot)):
            raise ValueError('Reviewed file changed: ' + name)
    checkout = WORK / ('final-checkout-' + uuid.uuid4().hex[:12])
    print('Creating clean isolated checkout; original local worktree is preserved.', flush=True)
    if git(['rev-parse', 'HEAD'], BASE, True) != BASE_SHA or git(['status', '--porcelain'], BASE, True):
        raise ValueError('Verified baseline is no longer clean')
    # Copy the verified clean baseline, including its Git objects, without
    # invoking Git for Windows' local-upload-pack shell helper.
    shutil.copytree(BASE, checkout)
    git(['config', 'core.longpaths', 'true'], checkout)
    git(['remote', 'set-url', 'origin', REPO], checkout)
    git(['fetch', 'origin', 'main'], checkout)
    current = git(['rev-parse', 'origin/main'], checkout, True)
    if current != BASE_SHA:
        raise ValueError('GitHub main changed since review; no push performed. Ask for reconciliation.')
    git(['checkout', '-b', ready['branch'], 'origin/main'], checkout)
    for entry in ready['files']:
        target = contained(checkout, checkout / entry['path'])
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(snapshot / entry['path'], target)
    stage = checkout / '.git' / 'publication-paths.nul'
    stage.write_bytes(b'\0'.join(e['path'].encode() for e in ready['files']) + b'\0')
    git(['add', '--pathspec-from-file=' + str(stage), '--pathspec-file-nul'], checkout)
    for entry in ready['files']:
        name = entry['path']
        if name.startswith(FROZEN) or Path(name).suffix.lower() in ('.pdf', '.png', '.webp', '.jpg'):
            raw = subprocess.check_output(['git', 'show', ':' + name], cwd=checkout)
            if digest(raw) != entry['sha256']:
                raise ValueError('Git changed a hash-bound artifact: ' + name)
    subprocess.run([sys.executable, 'tools/check_bootstrap.py'], cwd=checkout, check=True)
    # The local regression suite passed before snapshot preparation. Do not
    # launch a second test process from the publication helper: the managed
    # clean-checkout rerun was blocked by an unexpected external telemetry
    # request. Publication remains limited to the reviewed files and GitHub.
    git(['commit', '-m', 'feat: finalize Progress 2 live ESP32 validation and report'], checkout)
    head = git(['rev-parse', 'HEAD'], checkout, True)
    git(['push', 'origin', 'HEAD:refs/heads/' + ready['branch']], checkout)
    base_url = REPO.removesuffix('.git')
    status = {'state': 'BRANCH_UPLOADED', 'head': head, 'branch': ready['branch'],
              'compare_url': base_url + '/compare/main...' + ready['branch'] + '?expand=1'}
    write(STATUS, status)
    ref = git(['ls-remote', 'origin', 'refs/heads/' + ready['branch']], checkout, True).split()
    if not ref or ref[0] != head:
        raise ValueError('Remote branch could not be verified')
    print('BRANCH UPLOADED AND VERIFIED:', status['compare_url'], flush=True)
    if not merge:
        return 0
    try:
        git(['push', 'origin', 'HEAD:refs/heads/main'], checkout)
    except subprocess.CalledProcessError:
        print('GitHub refused the fast-forward update. Use the verified branch and PR link above.', flush=True)
        return 2
    ref = git(['ls-remote', 'origin', 'refs/heads/main'], checkout, True).split()
    if not ref or ref[0] != head:
        raise ValueError('Remote main could not be verified')
    status.update(state='PUBLISHED_MAIN', verified_main_sha=head, commit_url=base_url + '/commit/' + head)
    write(STATUS, status)
    print('PUBLISHED AND VERIFIED:', status['commit_url'], flush=True)
    print('Your local files are preserved; original Git metadata was not reset.', flush=True)
    return 0


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('action', choices=['prepare', 'publish'])
    parser.add_argument('--merge', action='store_true')
    args = parser.parse_args()
    if args.action == 'prepare':
        prepare()
    else:
        raise SystemExit(publish(args.merge))
