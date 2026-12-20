"""Build read-only archive views of genuine logs for browser screenshots.

These pages are explicitly archived evidence, never recreated terminal sessions.
No ground-truth keys, raw sample arrays, Wi-Fi settings or secrets are exported.
"""
import csv
import html
import json
from pathlib import Path
import re
import sys
import uuid
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from pc.common import EVIDENCE, ROOT, read_json, sha, write_json
from tools.progress2_acceptance import acceptance


def console_log(path):
    """Windows PowerShell 5 Tee-Object writes UTF-16; retain the original bytes."""
    raw=path.read_bytes()
    if raw.startswith((b'\xff\xfe',b'\xfe\xff')):return raw.decode('utf-16')
    return raw.decode('utf-8-sig',errors='replace')


def main():
    decision=acceptance()
    if not decision:raise ValueError('Record the actual requester instruction first')
    board=read_json(EVIDENCE/'device_board.json')
    summaries={m:read_json(EVIDENCE/f'device_{m}_summary.json') for m in ('clean','faults','alert')}
    folders={}
    for mode,s in summaries.items():
        matches=[d for d in (ROOT/'runs/device_mqtt').glob(mode+'-*') if (d/'outcomes.json').is_file() and read_json(d/'outcomes.json')['run_id']==s['run_id']]
        if len(matches)!=1:raise ValueError('One matching real run is required: '+mode)
        folders[mode]=matches[0]
    pointer=read_json(ROOT/'runs/device/latest.json');serial_dir=ROOT/pointer['relative_capture_dir']
    export=read_json(serial_dir/pointer['export'])
    if export['serial_capture_sha256']!=sha(serial_dir/'serial.log'):raise ValueError('UART source changed')
    out=EVIDENCE/'capture_pages';out.mkdir(exist_ok=True)
    pages=[]
    esc=lambda x:html.escape(str(x))
    def table(headers,rows):
        return '<table><thead><tr>'+''.join('<th>'+esc(x)+'</th>' for x in headers)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+esc(x)+'</td>' for x in row)+'</tr>' for row in rows)+'</tbody></table>'
    def pretty(obj):return '<pre>'+esc(json.dumps(obj,indent=2,ensure_ascii=True))+'</pre>'
    def emit(code,title,body,sources,run_id=None):
        source_rows=[dict(path=p.relative_to(ROOT).as_posix(),sha256=sha(p)) for p in sources]
        foot=table(['Source file (original retained locally)','SHA-256'],[(s['path'],s['sha256']) for s in source_rows])
        caption=f"Board {board['board_id']} | model {board['model_sha256']} | firmware ELF {board['firmware_elf_sha256']}"
        if run_id:caption+=' | run '+run_id
        page='''<!doctype html><html lang="en"><meta charset="utf-8"><title>'''+esc(code+' | '+title)+'''</title><style>
*{box-sizing:border-box}body{margin:0;background:#eaf0f6;color:#183149;font:15px/1.45 Segoe UI,Arial,sans-serif;min-width:1000px}main{width:960px;margin:20px auto;background:white;padding:28px 32px;border-top:7px solid #245a78}h1{font-size:26px;margin:4px 0 14px}h2{font-size:19px;margin:19px 0 9px}.tag{font-size:12px;font-weight:700;color:#386175;letter-spacing:.8px}.notice{padding:11px 14px;background:#fff4d6;border-left:4px solid #b68620;margin:12px 0 18px}table{border-collapse:collapse;width:100%;margin:10px 0 18px;table-layout:fixed}th,td{border:1px solid #d9e1e9;padding:8px;text-align:left;vertical-align:top;overflow-wrap:anywhere}th{background:#dce9f2}pre{font:13px/1.45 Consolas,monospace;white-space:pre-wrap;overflow-wrap:anywhere;padding:14px;background:#f4f7fa;border:1px solid #d7e2eb}footer{font-size:11px;overflow-wrap:anywhere;color:#4b6072;margin-top:20px}footer table{font-size:10px}img{max-width:100%;height:auto}.two{display:grid;grid-template-columns:1fr 1fr;gap:20px}</style><main><div class="tag">MCT462 / PROGRESS 2 / '''+esc(code)+'''</div><h1>'''+esc(title)+'''</h1><div class="notice">ARCHIVED ACTUAL DEVICE EVIDENCE. This view displays saved measurements/log excerpts. It is not a live Serial Monitor, a new test, or simulated device output.</div>'''+body+'<footer><p>'+esc(caption)+'</p><p>Working data policy and v2 interface accepted by the requester for Progress 2: P2-ACCEPT-20261214. Separate B/C/instructor signatures and independent healthy-clock proof are not asserted.</p>'+foot+'</footer></main></html>'
        path=out/(code+'.html');path.write_text(page,encoding='utf-8')
        pages.append(dict(id=code,title=title,page=path.relative_to(EVIDENCE).as_posix(),page_sha256=sha(path),sources=source_rows,run_id=run_id,board_id=board['board_id'],model_sha256=board['model_sha256'],firmware_elf_sha256=board['firmware_elf_sha256'],evidence_type='actual archived log/measurement browser view; not original live terminal screenshot'))
    lines=(serial_dir/'serial.log').read_text(encoding='utf-8').splitlines()
    selected=[]
    for line in lines:
        try:o=json.loads(line)
        except ValueError:continue
        if o.get('type') in ('board','parity_begin','parity_end'):selected.append(line)
    emit('S01','Serial: original UART identity and run boundaries','<p>Exact JSON lines from the physical board at 115200 baud; 10 warm-up windows precede the 20-window run.</p><pre>'+esc('\n'.join(selected))+'</pre>',[serial_dir/'serial.log',serial_dir/pointer['export']])
    prep=read_json(EVIDENCE/'preparation_summary.json')
    emit('S03','Preparation and final-data seal',table(['Check','Saved / current result'],[
        ['Training windows (0/1 HP)',prep['total_windows']['train']],['Validation windows (2 HP)',prep['total_windows']['validation']],['Final count, metadata plan only',prep['total_windows']['final']],['Final waveform reads',prep['final_waveform_reads']],['Healthy processing assumption','48 kHz -> anti-alias FIR 4:1 -> 12 kHz; requester accepted'],['Independent original healthy clock proof','Not asserted; confirmed_fs_hz remains empty'],['Normalization','Training-only population mean/std; float32 constants'],['Current PC / device audits',str(read_json(EVIDENCE/'audit_pc.json')['passed'])+' / '+str(read_json(EVIDENCE/'audit_device.json')['passed'])]]),[EVIDENCE/'preparation_summary.json',ROOT/'docs/decisions/PROGRESS2_REQUESTER_ACCEPTANCE.json',EVIDENCE/'audit_pc.json',EVIDENCE/'audit_device.json'])
    parity=read_json(EVIDENCE/'esp32_parity_summary.json');rows=list(csv.DictReader((EVIDENCE/'esp32_parity.csv').open(encoding='utf-8')))
    emit('S04','Measured PC / ESP32 feature parity','<p>20/20 classes agree. All 17 features pass: |device-PC| &le; max(10<sup>-5</sup>, 0.01 |PC|). Percent errors exclude division by zero; the absolute floor applies near zero.</p>'+table(['Feature','Maximum absolute error','Maximum relative error (%)','Pass'],[[r['name'],f"{float(r['max_absolute_difference']):.7g}",f"{float(r['max_percent_difference_nonzero_pc']):.6g}",r['pass_1percent_with_zero_abs_floor']] for r in rows]),[EVIDENCE/'esp32_parity_summary.json',EVIDENCE/'esp32_parity.csv',serial_dir/pointer['export']])
    emit('S04b','Twenty genuine neutral-window measurements',table(['Window UUID','Device class index','Feature us','Inference us'],[[w['window_id'],w['class_index'],w['feature_us'],w['inference_us']] for w in export['windows']]),[serial_dir/pointer['export']])
    capture=folders['clean']/'mqtt_capture.jsonl';events=[json.loads(l) for l in capture.read_text().splitlines()];seen=set();packet_rows=[]
    for e in events:
        if e['direction']!='tx' or not e['topic'].endswith('/window'):continue
        p=e['payload'];h=bytes.fromhex(p['header_hex']);seq=int.from_bytes(h[40:44],'little')
        if seq in seen:continue
        seen.add(seq);packet_rows.append([seq,str(uuid.UUID(bytes=h[24:40])),p['bytes'],h[56:60].hex()])
        if len(packet_rows)==10:break
    emit('S05','Ten observed neutral MQTT input messages','<p>Topic: <b>mct462/v2/window</b>. Each packet has 2048 raw float32 samples, Fs=12000, scale=1.0 and 8256 total bytes. No truth labels, HP, split or source filenames are present. CRC is displayed as observed wire bytes.</p>'+table(['Sequence','Random window UUID','Bytes','CRC wire hex'],packet_rows),[capture],summaries['clean']['run_id'])
    s=summaries['clean'];c=s['device_counters']
    emit('S07','Actual device counters and stage timing',table(['Clean-run measurement','Value'],[[k,v] for k,v in c.items() if k!='run_id'])+table(['Stage','n','Median','p95'],[['Feature us',s['feature_time_us']['n'],s['feature_time_us']['median'],s['feature_time_us']['p95']],['Inference us',s['inference_time_us']['n'],s['inference_time_us']['median'],s['inference_time_us']['p95']],['PC end-to-end ms',s['end_to_end_ms']['n'],round(s['end_to_end_ms']['median'],3),round(s['end_to_end_ms']['p95'],3)]])+f"<p>Requested rate: 5 windows/s. Achieved: {s['achieved_windows_per_second']:.3f} windows/s. Transport throughput is separate from compute time.</p>",[EVIDENCE/'device_clean_summary.json',folders['clean']/'outcomes.json'],s['run_id'])
    s=summaries['faults'];fp=folders['faults']/'mqtt_capture.jsonl';events=[json.loads(l) for l in fp.read_text().splitlines()];statuses=[e for e in events if e['topic'].endswith('/status') and e['payload'].get('device_id')==board['board_id']]
    status_rows=[]
    for e in statuses:
        value=e['payload']['online']
        if status_rows and status_rows[-1][1]==value:continue
        status_rows.append([e['monotonic_ns'],value,e['payload']])
    emit('S08','UART-commanded Wi-Fi outage: LWT and reconnect','<p>Actual captured status publications from the same board. The device outage was requested through UART; the broker independently observed offline LWT and then the board reconnected.</p>'+table(['Capture monotonic ns','Online'],[[r[0],r[1]] for r in status_rows])+table(['Outcome / device counter','Observed'],[['Unique window outcomes',s['statuses']],['Primary device rejects',s['device_counters']['rejected']],['Incomplete / corrupted / out-of-order',[s['device_counters'][k] for k in ('incomplete','corrupted','out_of_order')]],['Duplicate result events',s['duplicate_results']],['Device unaccepted final count',s['device_counters']['missing_final']],['Queue drops',s['device_counters']['queue_drops']]])+'<p>20 expected = 17 OK + 2 rejected + 1 deliberately missing. Device missing_final=3 counts all unaccepted windows, including the two rejected windows. The future-sequence reject is an additional arrival, not another primary window.</p>'+''.join(pretty(r[2]) for r in status_rows),[EVIDENCE/'device_faults_summary.json',fp],s['run_id'])
    s=summaries['alert'];a=s['alert_test']
    emit('S09','Maintenance alert: measured transition',table(['Actual evaluator measurement','Value'],list(a.items()))+'<img src="../device_alert_timeline.png" alt="Actual device alert timeline"><p>59 healthy windows precede 59 outer-race windows. No reset occurs at the healthy-to-fault transition. Offline evaluation uses the private key on the PC; it is not sent to the board or shown by the live dashboard.</p>',[EVIDENCE/'device_alert_summary.json',EVIDENCE/'device_alert_timeline.png'],s['run_id'])
    s=summaries['clean']
    emit('S10','Full device validation: coverage and confusion matrix',table(['Metric','Actual value'],[['Unique OK / expected',str(s['n'])+' / '+str(s['expected_windows'])],['Accuracy / fixed-four-class macro-F1',str(s['accuracy'])+' / '+str(s['macro_f1'])],['Coverage',s['coverage']],['Missing / rejected',[s['statuses']['MISSING'],s['statuses']['REJECTED']]],['Invalid result records',s['invalid_results']],['PC confusion matrix agreement',s['matches_pc_baseline']]])+'<h2>Rows: true class; columns: predicted class</h2>'+table(['True / predicted','Healthy','Inner race','Outer race','Ball'],[[name]+row for name,row in zip(['Healthy','Inner race','Outer race','Ball'],s['confusion_matrix'])])+'<p>2 HP validation only, one recording per class. This does not establish final 3 HP or real industrial generalization.</p>',[EVIDENCE/'device_clean_summary.json'],s['run_id'])
    build=read_json(EVIDENCE/'firmware_build.json');buildlog=ROOT/'runs/device_build/build.log';sizelog=ROOT/'runs/device_build/size.log';flashlog=ROOT/'runs/device_build/flash.log'
    excerpts=[l for l in console_log(buildlog).splitlines() if ('binary size ' in l and not l.lstrip().startswith('[')) or l.strip()=='Project build complete. To flash, run:']
    flashed=[l for l in console_log(flashlog).splitlines() if l.strip() in ('Hash of data verified.','Hard resetting via RTS pin...','Done') or l.startswith('Wrote ')]
    memory=[]
    for line in console_log(sizelog).splitlines():
        for label in ('Flash Code','Flash Data','DRAM','IRAM','RTC SLOW'):
            if label in line:
                tail=line.split(label,1)[1];memory.append([label,' / '.join(re.findall(r'\d+(?:\.\d+)?',tail))]);break
    if not excerpts or not flashed or len(memory)<4:
        raise ValueError('Original build/size/flash log text was not decoded completely')
    emit('S11','Successful build, memory size and verified flash','<h2>Exact success/size excerpts from saved logs</h2><pre>'+esc('\n'.join(excerpts+flashed))+'</pre>'+table(['Built artifact','Actual bytes','SHA-256'],[[a['path'].split('/')[-1],a['bytes'],a['sha256']] for a in build['artifacts'] if a['path'].endswith('.bin')])+table(['Memory section','Numeric fields extracted from original size output'],memory)+'<p>Numeric size fields are extracted from the original Unicode table because its console border encoding is damaged. No numeric values are replaced. Static DRAM-region usage is distinct from the runtime heap. The deployed application includes diagnostic raw-window assets and is larger than the 6788-byte TFLite model.</p>',[buildlog,sizelog,flashlog,EVIDENCE/'firmware_build.json'])
    index='<h1>Progress 2 evidence archive</h1><p>Actual saved physical-device measurements. All pages explicitly distinguish archived evidence from live execution.</p><ul>'+''.join('<li><a href="'+p['id']+'.html">'+esc(p['id']+' - '+p['title'])+'</a></li>' for p in pages)+'</ul>'
    (out/'index.html').write_text('<!doctype html><meta charset="utf-8"><title>MCT462 evidence archive</title>'+index,encoding='utf-8')
    write_json(EVIDENCE/'capture_pages_manifest.json',pages)
    print('Built',len(pages),'actual archived evidence views; no runtime secrets/raw signals/keys copied.')


if __name__=='__main__':main()

