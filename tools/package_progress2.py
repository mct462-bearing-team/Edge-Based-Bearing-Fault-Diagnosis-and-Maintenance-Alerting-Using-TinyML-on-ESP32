"""Refresh the sanitized Progress 2 package from its established public allowlist."""
from pathlib import Path, PurePosixPath
import hashlib
import json
import zipfile
ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'deliverables/progress2_pc'
E=ROOT/'docs/evidence/progress2'
ADDITIONS=[
 'CHANGELOG.md','TODO_HARDWARE.md','docs/PROGRESS2_BASELINE_RECONCILIATION.md',
 'docs/evidence/progress2/report_baseline_36p.pdf','docs/evidence/progress2/recording_manifest_revised.csv',
 'docs/evidence/progress2/extra_experiments.json','docs/evidence/progress2/resampling_revised.png',
 'docs/evidence/progress2/confusion_revised.png','pc/static/logos/ainshams_foe.png','pc/static/logos/uel.png',
 'tests/test_dashboard_redesign.py','tools/build_progress2_report_legacy.py','tools/progress2_extra_experiments.py',
 'tools/capture_dashboard_archives.py','tools/package_progress2.py']
REPORT_ADDITIONS=[
 'docs/PROGRESS2_REPORT_REVISION_20261220.md',
 'tools/build_progress2_report_layout.py','tools/progress2_noise_10seeds.py','tools/verify_progress2_delivery.py',
 'docs/evidence/progress2/noise_10seeds.json',
 'docs/evidence/progress2/historical_device_clean_20261213.json',
 'docs/evidence/progress2/device_alert-recovery_summary.json',
 'docs/evidence/progress2/device_physical-outage_summary.json',
 'docs/evidence/progress2/device_followup_summary.csv',
 'docs/evidence/progress2/screenshot_report_manifest.json',
]
LIVE_NAMES=['S12_clean_online.webp','S16_clean_completed.webp','S17_clean_distribution.webp',
 'S20_outage_offline.webp','S21_outage_reconnected.webp','S22_outage_completed.webp',
 'S23_recovery_healthy.webp','S24_recovery_active.webp','S25_recovery_clear.webp',
 'S26_recovery_completed.webp','S02_physical_setup_cropped.webp']
LIVE_PATHS=['docs/evidence/progress2/screenshots/20261220/'+n for n in LIVE_NAMES]
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def allowed(name):
    p=PurePosixPath(name)
    return not p.is_absolute() and '..' not in p.parts and p.parts[0] not in ('data','runs','tmp','output') and p.suffix.lower() not in ('.mat','.npy','.sqlite','.csv_private','.pem','.key') and name not in ('configs/local.toml','configs/device_network.local.json') and not name.startswith('firmware/build/')
def main():
    # Preserve only the existing selected live captures and the privacy-cropped
    # reproduction of the bench photograph. Never distribute the uncropped photo.
    original_manifest=E/'screenshots/20261220_manifest.json'
    public_manifest=E/'screenshot_report_manifest.json'
    source=json.loads((original_manifest if original_manifest.exists() else public_manifest).read_text(encoding='utf-8'))
    source_by_name={Path(x['file']).name:x for x in source}
    records=[]
    for name in LIVE_NAMES:
        p=E/'screenshots/20261220'/name
        original=source_by_name.get('S02_physical_setup.webp' if 'cropped' in name else name,source_by_name.get(name))
        if not original:raise ValueError(f'Missing capture provenance: {name}')
        record={k:original[k] for k in ('run_id','description','provenance')}
        record.update(file='screenshots/20261220/'+name,sha256=digest(p))
        if 'cropped' in name:record.update(original_sha256=original.get('original_sha256',original['sha256']),crop_pixels=[205,25,1585,985])
        elif record['sha256']!=original['sha256']:raise ValueError(f'Capture changed: {name}')
        records.append(record)
    (E/'screenshot_report_manifest.json').write_text(json.dumps(records,indent=2)+'\n',encoding='utf-8')
    old=OUT/'MCT462_Progress2_Complete_Package.zip'
    with zipfile.ZipFile(old) as z:names={n for n in z.namelist() if n!='SHA256SUMS.txt' and not n.endswith('/')}
    names.update(ADDITIONS+REPORT_ADDITIONS+LIVE_PATHS)
    names.discard('docs/evidence/progress2/screenshots/20261220/S02_physical_setup.webp')
    names.discard('docs/evidence/progress2/screenshots/20261220_manifest.json')
    for name in sorted(names):
        if not allowed(name):raise ValueError(f'Forbidden member: {name}')
        if not (ROOT/name).is_file():raise FileNotFoundError(name)
    checks=''.join(f'{digest(ROOT/n)}  {n}\n' for n in sorted(names))
    sha=OUT/'SHA256SUMS.txt';sha.write_text(checks,encoding='utf-8')
    tmp=OUT/'package_rebuild.tmp'
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
        for n in sorted(names):z.write(ROOT/n,n)
        z.write(sha,'SHA256SUMS.txt')
    tmp.replace(old)
    ss=OUT/'MCT462_Progress2_Screenshots.zip';tmp=OUT/'screenshot_rebuild.tmp'
    screen_files={f'screenshots/{n}':E/'screenshots'/n for n in ('S01_archive_view.jpg','S11_archive_view.jpg')}
    screen_files.update({f'screenshots/20261220/{n}':E/'screenshots/20261220'/n for n in LIVE_NAMES})
    screen_files['screenshot_report_manifest.json']=E/'screenshot_report_manifest.json'
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
        for n,p in sorted(screen_files.items()):z.write(p,n)
        z.writestr('SHA256SUMS.txt',''.join(f'{digest(p)}  {n}\n' for n,p in sorted(screen_files.items())))
    tmp.replace(ss)
    # Refresh the existing PC package without pretending its earlier PC-only
    # report is the current device report. Include the current PDF, audit and
    # standalone nonfinal noise experiment; keep the established PC allowlist.
    pc=OUT/'MCT462_Progress2_PC_Package.zip'
    with zipfile.ZipFile(pc) as z:pc_names={n for n in z.namelist() if n!='SHA256SUMS.txt' and not n.endswith('/')}
    pc_names.update(['deliverables/progress2_pc/MCT462_Progress2_Technical_Report.pdf',
                     'docs/PROGRESS2_REPORT_REVISION_20261220.md',
                     'tools/progress2_noise_10seeds.py','docs/evidence/progress2/noise_10seeds.json'])
    tmp=OUT/'pc_rebuild.tmp'
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
        for n in sorted(pc_names):
            if not allowed(n):raise ValueError(f'Forbidden member: {n}')
            z.write(ROOT/n,n)
        z.writestr('SHA256SUMS.txt',''.join(f'{digest(ROOT/n)}  {n}\n' for n in sorted(pc_names)))
    tmp.replace(pc)
    (OUT/'DELIVERY_SHA256SUMS.txt').write_text(''.join(f'{digest(p)}  {p.name}\n' for p in (OUT/'MCT462_Progress2_Technical_Report.pdf',old,pc,ss)),encoding='utf-8')
    print('Packaged',len(names),'explicit sanitized files')
if __name__=='__main__':main()
