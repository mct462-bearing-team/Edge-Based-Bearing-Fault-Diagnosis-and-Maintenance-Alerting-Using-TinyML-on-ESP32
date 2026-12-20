"""Refresh the sanitized Progress 2 package from its established public allowlist."""
from pathlib import Path, PurePosixPath
import hashlib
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
def digest(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def allowed(name):
    p=PurePosixPath(name)
    return not p.is_absolute() and '..' not in p.parts and p.parts[0] not in ('data','runs','tmp','output') and p.suffix.lower() not in ('.mat','.npy','.sqlite','.csv_private','.pem','.key') and name not in ('configs/local.toml','configs/device_network.local.json') and not name.startswith('firmware/build/')
def main():
    old=OUT/'MCT462_Progress2_Complete_Package.zip'
    with zipfile.ZipFile(old) as z:names={n for n in z.namelist() if n!='SHA256SUMS.txt' and not n.endswith('/')}
    names.update(ADDITIONS)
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
    with zipfile.ZipFile(tmp,'w',zipfile.ZIP_DEFLATED) as z:
        for p in sorted((E/'screenshots').glob('*')):
            if p.is_file():z.write(p,'screenshots/'+p.name)
        z.write(E/'capture_pages_manifest.json','capture_pages_manifest.json')
        z.write(ROOT/'docs/REPORT_SCREENSHOTS.md','README_SCREENSHOTS.md')
        z.writestr('REVISION_NOTE.txt','Original screenshot bytes preserved. S08 historical title superseded by corrected UART-commanded outage caption and generated HTML. New dashboard captures pending browser execution.')
    tmp.replace(ss)
    (OUT/'DELIVERY_SHA256SUMS.txt').write_text(''.join(f'{digest(p)}  {p.name}\n' for p in (OUT/'MCT462_Progress2_Technical_Report.pdf',old,ss)),encoding='utf-8')
    print('Packaged',len(names),'explicit sanitized files')
if __name__=='__main__':main()
