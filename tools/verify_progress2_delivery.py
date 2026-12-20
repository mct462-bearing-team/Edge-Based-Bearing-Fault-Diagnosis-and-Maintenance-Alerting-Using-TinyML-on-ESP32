"""Verify current Progress 2 PDF/ZIP checksums and scan for private data.

This check reads local config values only for comparison; no secret or IP value
is printed. The required student names/IDs and published ESP32 identity are
authorized report content. Visual screenshot review is complementary.
"""
from pathlib import Path
import hashlib, json, re, zipfile
import fitz

ROOT=Path(__file__).resolve().parents[1]
OUT=ROOT/'deliverables/progress2_pc'
PDF=OUT/'MCT462_Progress2_Technical_Report.pdf'
MODEL='db673226aecdb2c50548f3afcf4f7f3721a091e9ce71c8138f46a1fba98d2c35'
ELF='e81f2051e6547f4c4df1c083acd40722e30749c8df399dbd49eec6fcb19f112c'
TEXT={'.txt','.md','.json','.jsonl','.py','.html','.csv','.cpp','.h','.yaml','.toml','.ps1','.yml','.lock','.cmake'}
def sha(x):return hashlib.sha256(x).hexdigest()
def pdf_text(b):
    with fitz.open(stream=b,filetype='pdf') as d:return '\n'.join(p.get_text() for p in d)
def checks(text):
    return dict((name,hash_) for hash_,name in (line.split('  ',1) for line in text.splitlines() if line.strip()))
def main():
    problems=[]; notices=[]; secrets={}
    config=ROOT/'configs/device_network.local.json'
    if config.exists():
        for k,v in json.loads(config.read_text(encoding='utf-8-sig')).items():
            if k in {'ssid','password','host','username','mqtt_password'} and isinstance(v,str) and len(v)>=4:
                secrets[k]=v
    # These are syntactic network ranges, not public documentation endpoints.
    ip=re.compile(r'(?<![\d.])(?:192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3})(?![\d.])')
    private_path=re.compile(r'(?i)(?:[A-Z]:[\\/]Users[\\/][A-Za-z0-9._-]+[\\/]|/home/[A-Za-z0-9._-]+/)')
    crc_context_names={
        'contracts/protocol_v2_draft.md','docs/decisions/G0_OPEN_DECISIONS.md',
        'docs/handoffs/handoff_A_data_ml.pdf','docs/handoffs/handoff_B_firmware.pdf',
        'docs/handoffs/handoff_C_iot_testing.pdf','firmware/host_check.cpp',
        'fixtures/protocol_v2/expected.json','ml/inventory_mat.py',
        'tests/test_week1_a.py','tools/export_protocol_fixtures.py',
    }
    def scan(name,text):
        for k,v in secrets.items():
            if k=='username' and v.lower()=='mct462':
                # Project identifier is publicly required, not authentication data.
                continue
            for match in re.finditer(re.escape(v),text):
                context=text[max(0,match.start()-100):match.end()+100].lower()
                # Exact-string collisions in standard CRC examples/hex alphabets
                # were manually reviewed. No credential assignment is exempt.
                assignment=re.search(r'(?i)(?:mqtt_password|wifi_password|password|passwd)\s*["\']?\s*[:=]\s*["\']?'+re.escape(v),context)
                known=(k=='password' and v.isdigit() and len(v)==9 and name.split(':')[-1] in crc_context_names
                       and ('crc' in context or 'cbf43926' in context or 'abcdef' in context or 'test vector' in context)
                       and not assignment)
                if not known:problems.append(f'Local config value ({k}) found in {name}')
        if ip.search(text):notices.append(f'Private-range IPv4 literal needs review: {name}')
        if private_path.search(text):notices.append(f'User-home path literal needs review: {name}')
        if re.search(r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----',text):problems.append(f'Private key marker in {name}')
    assert sha((ROOT/'models/V1/model.tflite').read_bytes())==MODEL
    elf=ROOT/'firmware/build/mct462_edge_v1.elf'
    if elf.exists():assert sha(elf.read_bytes())==ELF
    content=PDF.read_bytes();text=pdf_text(content)
    with fitz.open(stream=content,filetype='pdf') as doc:
        assert len(doc)==38
        for i,p in enumerate(doc,1):
            assert f'Page {i}' in p.get_text()
    assert MODEL in text and ELF in text
    assert text.lower().count('institutional/instructor signatures')==1
    assert '[verify' not in text.lower() and 'todo' not in text.lower()
    scan(PDF.name,text)
    for name,hash_ in checks((OUT/'DELIVERY_SHA256SUMS.txt').read_text(encoding='utf-8')).items():
        assert sha((OUT/name).read_bytes())==hash_,name
    for zpath in sorted(OUT.glob('*.zip')):
        with zipfile.ZipFile(zpath) as z:
            assert z.testzip() is None
            manifest=checks(z.read('SHA256SUMS.txt').decode('utf-8-sig'))
            actual=set(z.namelist())-{'SHA256SUMS.txt'}
            assert actual==set(manifest),zpath.name
            for name in sorted(actual):
                payload=z.read(name)
                assert sha(payload)==manifest[name],name
                low=name.lower();suffix=Path(name).suffix.lower()
                if low.startswith(('data/','runs/','tmp/','output/','firmware/build/')) or suffix in {'.mat','.npy','.sqlite','.sqlite3','.db','.pem','.key'} or 'device_network.local' in low or low.endswith('local.toml') or low.endswith('s02_physical_setup.webp'):
                    problems.append(f'Forbidden member: {zpath.name}:{name}')
                if suffix=='.pdf':scan(zpath.name+':'+name,pdf_text(payload))
                elif suffix in TEXT:scan(zpath.name+':'+name,payload.decode('utf-8-sig',errors='replace'))
        print(f'{zpath.name}: CRC and {len(manifest)} member hashes verified')
    print('PDF: 38 pages, footer/identity/scope checks passed')
    for notice in sorted(set(notices)):print('REVIEW:',notice)
    for problem in sorted(set(problems)):print('FAIL:',problem)
    if problems:raise SystemExit(1)
    print('No matching local credentials, private-key marker, forbidden member, or integrity failure. Review any literal warnings separately.')
if __name__=='__main__':main()
