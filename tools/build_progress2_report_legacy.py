"""Build sanitized PC report/package and a separate private B integration kit."""
import hashlib
import csv
import json
import subprocess
import sys
import zipfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.styles import getSampleStyleSheet,ParagraphStyle
from reportlab.lib.units import inch
from reportlab.platypus import SimpleDocTemplate,Paragraph,Spacer,Table,TableStyle,Image,PageBreak,KeepTogether
from pc.common import CLASSES,EVIDENCE,PREP,ROOT,read_json,sha,write_csv,write_json
from tools.export_feature_spec import export
from tools.export_protocol_fixtures import export as export_packets
from tools.progress2_acceptance import acceptance


def main():
    accepted=acceptance()
    spec=export();export_packets();out=ROOT/'deliverables/progress2_pc';out.mkdir(parents=True,exist_ok=True)
    prep=read_json(EVIDENCE/'preparation_summary.json');model=read_json(ROOT/'models/V1/model_manifest.json')
    v=read_json(EVIDENCE/'v1_validation.json');clean=read_json(EVIDENCE/'host_clean_summary.json')
    fault=read_json(EVIDENCE/'host_faults_summary.json');alert=read_json(EVIDENCE/'host_alert_summary.json')
    audit=read_json(EVIDENCE/'audit_pc.json')
    if not audit['passed']:raise ValueError('PC audit must pass before building current report')
    write_csv(EVIDENCE/'run_summary.csv',[dict(mode=mode,run_id=s['run_id'],execution=s['execution'],expected=s['expected_windows'],ok=s['statuses']['OK'],rejected=s['statuses']['REJECTED'],missing=s['statuses']['MISSING'],coverage=s['coverage'],accuracy_on_ok=s['accuracy'],macro_f1_fixed_four_classes=s['macro_f1'],feature_mean_us=s['feature_time_us']['mean'],inference_mean_us=s['inference_time_us']['mean'],timing_source=s['timing_source'],windows_per_second=s['achieved_windows_per_second'],model_sha256=s['model_sha256']) for mode,s in [('clean',clean),('faults',fault),('alert',alert)]])
    styles=getSampleStyleSheet()
    styles.add(ParagraphStyle(name='ReportTitle',fontSize=25,leading=30,textColor=colors.HexColor('#123353'),spaceAfter=16))
    styles.add(ParagraphStyle(name='SmallCell',fontSize=8,leading=11))
    styles['BodyText'].fontSize=10;styles['BodyText'].leading=14;styles['BodyText'].spaceAfter=8
    story=[]
    def p(text,style='BodyText'):story.append(Paragraph(text,styles[style]))
    def heading(text):p(text,'Heading1')
    def table(rows,widths=None):
        data=[[Paragraph(str(c),styles['SmallCell']) for c in row] for row in rows]
        t=Table(data,colWidths=widths,repeatRows=1,hAlign='LEFT')
        t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#dfeaf4')),('VALIGN',(0,0),(-1,-1),'TOP'),
            ('LINEBELOW',(0,0),(-1,0),.7,colors.HexColor('#496b8a')),('GRID',(0,1),(-1,-1),.25,colors.HexColor('#cbd8e6')),
            ('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6),('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6)]))
        story.append(t);story.append(Spacer(1,10))
    def fig(name,width=470):
        from PIL import Image as PILImage
        f=EVIDENCE/name
        with PILImage.open(f) as im:w,h=im.size
        story.append(Image(str(f),width=width,height=width*h/w));story.append(Spacer(1,7))
    p('Progress 2<br/>Implementation &amp; Validation','ReportTitle')
    p('TinyML bearing fault diagnosis and maintenance alerting on ESP32','Heading2')
    p('MCT462 | Ain Shams University | Fall 2026')
    p('<b>REQUESTER-ACCEPTED PROGRESS 2 POLICY AND WORKING INTERFACE</b>')
    p('This package implements the Progress 2 laptop pipeline and ESP32 runtime, building on the newly supplied Progress 1 report. PC experiments and actual device measurements are identified separately. Healthy 48 kHz followed by anti-alias conversion to 12 kHz is accepted by the requester as the Progress 2 processing assumption (P2-ACCEPT-20261214). Independent acquisition-clock proof and other members/staff signatures are not asserted. No final 3 HP waveform was opened in this workflow.')
    table([['Member / role','Planned responsibility'],['Michael Hany Shawky / A','Data, feature reference, normalization, V1 training/export'],['Paula Adel Harby / B','Real ESP32 features/inference, measurements and firmware'],['Youssef Gerges Ayad / C','PC replay, evaluator, collector, dashboard and integration']],[165,305])
    p('Current work was implemented and checked in this workspace. The role table is ownership, not a claim of personal completion by each member.')
    p('Evidence chain: source SHA/channel checks -> train-only normalization -> exact V1 SHA -> raw MQTT host replay -> separate private evaluator. Prior Progress 1 PDFs and the original source manifest are unchanged.')
    p('Model SHA-256: '+model['model_sha256'],'Code')
    story.append(PageBreak())
    heading('1. Status against Progress 2')
    table([['Requirement','PC work completed','Still required'],
        ['D1 Data pipeline','Original MAT hash/channel/count checks, FIR conversion, split/windows/UUIDs, separate keys, counts and plots','Requester accepted processing policy; final preprocessing remains deferred to G6'],
        ['D2 Features/normalization','17 formulas/settings/units, Python and C++ implementations, train-only constants; host and device comparison','Requester accepted; see decision record and measured device evidence'],
        ['D3 V1 FP32','Training/validation curves, class weights, 2 HP metrics, exact TFLite and C array','Review exact model/device identity below'],
        ['D4 Parity/timing','20 shuffled raw validation windows, private PC expectations; actual device measurements listed below','Requester accepted the documented tolerance and measured evidence'],
        ['D5 Payload/replay','v2 codec, scale/CRC/UUID, host and device MQTT replay, fault injector and captures','Requester accepted the paired v2 PC/device working interface'],
        ['D6 Firmware','ESP-IDF C++ runtime, TFLite Micro, bounded parser, counters, UART tools, Wi-Fi/MQTT/LWT','Review measured build/load/recovery evidence below'],
        ['D7 Evaluator','Unique ID join, missing/rejected/duplicate accounting, CSV and baseline agreement','Review full real-device evaluation below'],
        ['D8 Dashboard/alert','Prediction-only dashboard and measured host/device alert experiments','Review actual capture and alert evidence below']],[70,230,170])
    p('No full project gate is signed here. The device experiment audit is separate from the full-scope audit, which also includes later V2-V5 and G6 freeze requirements.')
    heading('2. Progress 1 reconciliation')
    p('The new report records ESP32-D0WD-V3 rev v3.1, 160 MHz, 4 MiB flash and 303,320 B free heap under ESP-IDF v6.1. These are supplied report measurements. New UART/build/model identity checks and real device experiments are reported below. Physical board label/module photograph remains pending; the original UART log is preserved and archived browser evidence views are identified separately.')
    p('The old source manifest says 12 kHz for healthy recordings. It is retained as provenance; the derived master manifest records assumed 48 kHz separately and leaves healthy confirmed_fs_hz empty. Prior D3 diagnostics, including unresolved R12 under the newer harmonic criterion, remain attached as history. The report working 12k fault policy does not retroactively pass that failed criterion.')
    story.append(PageBreak())
    heading('3. D1: preparation and leakage controls')
    p('Use only the explicitly selected DE channel. Source SHA, finite/real vector shape and sample counts are checked on each of the 12 nonfinal files. The selected 2 HP healthy channel is X099_DE_time, avoiding an extra X098 channel in its MAT container.')
    p('Recording-level split precedes windows. Healthy 0/1/2 HP is FIR-filtered with scipy.signal.resample_poly(up=1, down=4, window=(kaiser,5.0)); fault data uses identity conversion. Every run starts from original MAT files, so prepared arrays are not accidentally decimated again. N=2048, hop=2048, incomplete tails dropped, no cross-recording windows.')
    table([['Class','Training rec / windows','Validation rec / windows','Final plan only'],
        ['Healthy','2 / 88','1 / 59','1 / 59'],['Inner race','2 / 118','1 / 59','1 / 60'],['Outer race','2 / 118','1 / 59','1 / 59'],['Ball','2 / 118','1 / 59','1 / 59'],['Total','8 / 442','4 / 236','4 / 237']],[90,130,130,120])
    p('Final counts are arithmetic on previously recorded dimensions only; no 3 HP source file is hashed, loaded, windowed or classified by this workflow. Counts and physical axes remain conditional on the explicit sampling policy.')
    fig('resampling_before_after.png')
    p('Figure 1. Actual healthy 0 HP original/prepared spectra over 0-6 kHz under the declared 48 kHz source assumption. A separate synthetic alias test verifies rejection of a 10 kHz tone before decimation.')
    story.append(PageBreak())
    heading('4. Signal inspection from original training data')
    fig('four_class_prepared.png',460)
    p('Figure 2. All four 0 HP rows regenerated from selected original MAT channels. Healthy is shown after conditional 4:1 FIR conversion; faulty rows are newly calculated rather than pasted from the old report. Shared time and amplitude limits allow comparison. Inspection magnitude / N is distinct from the Hann unnormalized power used by the model features.')
    story.append(PageBreak())
    heading('5. D2: feature and normalization implementation')
    p('The existing v1 mathematics and ten golden payloads are preserved. Input: 2048 float32LE samples at nominal 12 kHz. Python accumulates in float64, returns 17 float32 values. Symmetric Hann, unnormalized 2048-point FFT; bins 1-1024, DC excluded and Nyquist included. Power is Re squared + Im squared; entropy uses natural log / log(1024).')
    table([['# / feature','Meaning / unit']]+[[str(f['index'])+' '+f['name'],f['unit']] for f in spec['features']],[180,290])
    p('The machine-readable feature specification contains every equation, epsilon guard, band boundary, FFT setting and proposed tolerance. Training-only mean/std are computed from 442 training windows with population std floored at 1e-6, then cast to float32. The identical float32 subtraction/division is used on PC and exported to norm_constants.h; no validation refit or clipping.')
    story.append(PageBreak())
    heading('6. D3: FP32 baseline and measured PC results')
    p('Fixed seed 462. Architecture: 17 -> Dense(32,ReLU) -> Dense(16,ReLU) -> Dense(4,softmax), '+str(model['parameters'])+' parameters. Adam learning rate 0.001, batch 32, 160 epochs. Training-only class weights n/(4*class_count). Select maximum 2 HP macro-F1, breaking ties by validation cross-entropy; selected epoch '+str(v['selected_epoch'])+'.')
    table([['Metric','Measured PC value'],['Validation windows',v['n']],['Accuracy',f"{100*v['accuracy']:.2f}%"],['Macro-F1',f"{v['macro_f1']:.6f}"],['Keras/TFLite class agreement',str(v['keras_tflite_class_agreement'])+' / '+str(v['n'])],['Largest probability difference',f"{v['keras_tflite_max_abs_difference']:.9g}"],['Raw TFLite bytes',model['raw_model_bytes']],['Deterministic gzip bytes',model['gzip_model_bytes']],['Actual ESP32 size / RAM / timing','Measured separately in device section']],[250,220])
    table([['Class','Recall','Precision','F1','Support']]+[[CLASSES[i],f"{v['recall'][i]:.4f}",f"{v['precision'][i]:.4f}",f"{v['f1'][i]:.4f}",v['support'][i]] for i in range(4)],[150,80,80,80,80])
    p('A perfect result on this controlled 16-recording subset is not evidence of broad industrial generalization. There is one 2 HP validation recording per class, a fixed fault size/position, and correlated windows. Final 3 HP metrics and real-world sensor trials remain absent. Actual ESP32 validation is reported separately below.')
    story.append(PageBreak())
    heading('7. Learning curves and confusion matrix')
    fig('training_curves.png')
    fig('confusion_matrix.png',340)
    p('Figure 3. Training/validation curves and selected-checkpoint TFLite confusion matrix. Rows are true classes, columns predictions. All model/epoch decisions use 0/1 HP training and 2 HP validation only.')
    story.append(PageBreak())
    heading('8. D5-D7: actual MQTT transport, simulated edge')
    p('PC replay sends real 8256-byte MQTT messages over local TCP. The host substitute receives raw samples, recomputes the Python 17 features, uses frozen normalization and invokes the exact V1 TFLite. It never reads the private key. A separate evaluator process joins predictions to the private truth map after replay. Collector/public SQLite and dashboard contain predictions only.')
    table([['Run','Expected','OK / rejected / missing','Result'],['Clean validation',clean['expected_windows'],f"{clean['statuses']['OK']} / {clean['statuses']['REJECTED']} / {clean['statuses']['MISSING']}",'Same confusion matrix as PC V1'],['Fault injection',fault['expected_windows'],f"{fault['statuses']['OK']} / {fault['statuses']['REJECTED']} / {fault['statuses']['MISSING']}",'CRC, incomplete, gap, future seq, duplicate, host outage'],['Alert sequence',alert['expected_windows'],f"{alert['statuses']['OK']} / 0 / 0",'Healthy then one faulty 2 HP recording']],[115,55,115,185])
    table([['Fault accounting','Observed'],['Duplicate result events',fault['duplicate_results']],['Out-of-order receipts',fault['out_of_order_receipts']],['Rejected primary categories',json.dumps({k:fault['device_counters'].get(k) for k in ['incomplete','corrupted','out_of_order']})],['Missing final count',fault['device_counters'].get('missing_final')],['Host offline and online observed','Yes; LWT/reconnect on loopback, not Wi-Fi evidence']],[230,240])
    p('Accuracy denominator is matched unique OK windows; coverage and correct/all-sent are separate. Fault and alert runs cover a subset of classes, so their fixed-four-class macro-F1 is not a replacement for full validation macro-F1. Failed preliminary attempts remain in ignored runs, not silently rewritten.')
    p('The v2 interface explicitly adds scale=1.0 at bytes 60-63, CRC over all bytes except its own field, neutral UUIDv4s, SKIP for terminal gaps and a pre-END drain. These differ from the older v1 proposal and are accepted by the requester for the tested Progress 2 working interface. Formal multi-person signatures are not claimed.')
    story.append(PageBreak())
    heading('9. D8: dashboard and maintenance experiment')
    p('Offline HTTP dashboard reads only public SQLite in read-only mode. Required panels show status/staleness, latest class and confidence, history, per-class counts, alert, separate stage times, message counters and achieved throughput. A completed run is labelled completed; it is never presented as live. Host simulation has a prominent banner and device-time fields are null.')
    test=alert['alert_test']
    table([['Alert experiment','Measured host result'],['Healthy / fault windows',f"{test['healthy_windows']} / {test['fault_windows']}"],['False alert transitions / active healthy windows',f"{test['false_alert_transitions']} / {test['false_alert_windows']}"],['Missed alert',test['missed_alert']],['Detection delay (windows)',test['delay_windows']],['Observed first-fault-send to alarm (seconds)',f"{test['delay_seconds_actual']:.6f}" if test['delay_seconds_actual'] is not None else 'Not available'],['Nominal first-to-trigger window interval (seconds)',test['delay_seconds_nominal']]], [290,180])
    p('Rule: trigger after 3 nonhealthy among the last 5 valid predictions; clear after 5 consecutive healthy. The healthy-to-fault experiment has no artificial reset at the transition. Invalid/missing/duplicate results do not become healthy votes. This host validation demonstrates the requester-accepted rule. Actual device delay is measured separately below; the rule is not claimed globally optimal.')
    heading('10. B integration kit and acceptance record')
    p('The private B integration ZIP includes the exact model/header, normalization header, feature spec, draft protocol and 20 shuffled raw validation windows. No labels or PC expected predictions are in that ZIP. The private expected-values key remains with the evaluator. The 20 windows occupy 163840 raw bytes before source-text expansion.')
    p('The saved device export contains measured features/class/times for the exact 20 UUIDs. tools/compare_parity.py reports maximum absolute and percentage errors per feature and class agreement. Course 1% parity is checked with an explicitly reported 1e-5 absolute floor near zero, accepted by the requester for Progress 2. Ten synthetic golden fixtures retain their separate proposed 0.1% tolerance.')
    p('The firmware C++ implementation and authenticated local lab broker are included. Actual board outcomes are reported separately below. The requester accepted the tested Progress 2 working decisions on 14 December 2026. Formal B/C/staff signatures are not recorded. V2-V5 optimization and final G6/G7 are outside this Progress 2 milestone.')
    story.append(PageBreak())
    heading('Progress 2 acceptance and review record')
    if accepted:
        table([['Working decision','Recorded disposition'],['Authority','Explicit requesting user / Member A instruction, 14 December 2026'],['Healthy preprocessing','Accepted assumption: 48 kHz -> anti-alias FIR 4:1 -> 12 kHz'],['Original acquisition-clock confirmation','Not asserted; confirmed_fs_hz stays empty'],['Protocol and replay','Requester accepted v2 paired PC/device implementation and START/SKIP/END'],['Feature parity','Requester accepted absolute error <= max(1e-5, 1% of absolute PC feature)'],['Independent B/C/instructor signatures','Not recorded; requester waived separate unanimity workflow for local Progress 2 acceptance'],['Final 3 HP / G6','Sealed; no freeze or final-test access granted'],['Remaining physical artifact','Actual board/module photograph']],[190,280])
        p('Decision P2-ACCEPT-20261214 records the user instruction to complete and accept outstanding Progress 2 items 2-5. The JSON record binds the model, normalization, PC packet codec and firmware feature/parser/inference source hashes. All technical experiments pass with those artifacts. A decision accepts a working policy; it does not manufacture an acquisition-clock measurement, another person\'s signature, or a new experiment.')
        p('The original source manifest, model/normalization and historical measurement artifacts are preserved. Older pending/draft flags describe the state at capture time; this dated sidecar is the current Progress 2 decision. Earlier unresolved source-rate diagnostics remain in the provenance record.')
        p('The official CWRU normal-baseline page lists loads/speeds/downloads without an explicit healthy Fs field. Its general data page describes both 12k and 48k DE acquisition. These pages alone do not uniquely establish the sampling clock of each local healthy file. Sources: engineering.case.edu/bearingdatacenter/normal-baseline-data and /download-data-file (reviewed 14 December 2026).')
        p('Acceptance record SHA-256: '+sha(ROOT/'docs/decisions/PROGRESS2_REQUESTER_ACCEPTANCE.json'),'Code')
    else:p('Requester acceptance has not yet been recorded.')
    story.append(PageBreak())
    heading('Firmware implementation and measurement status')
    native=read_json(EVIDENCE/'native_cpp_checks.json')
    p('The ESP-IDF v6.1 project uses native C++ features, frozen float32 normalization and actual TFLite Micro FP32 inference. Its queue separates MQTT callbacks from inference. UART commands request exact raw-window parity and configure private network credentials in NVS. No truth labels or expected classes are compiled into the device.')
    p('Native Windows feature/parser checks are saved separately from hardware evidence. They compare 10 synthetic and 236 validation windows and exercise 15 packet cases; they do not measure ESP32 runtime or certify Wi-Fi recovery.')
    p('Native feature comparison passed: '+str(native['all_features_within_1percent'])+'; packet cases passed: '+str(native['all_packet_cases_passed'])+'.')
    for name,label in [('firmware_build.json','ESP-IDF build artifacts'),('esp32_parity_summary.json','Actual ESP32 20-window parity'),('device_clean_summary.json','Actual ESP32 clean MQTT replay'),('device_faults_summary.json','Actual ESP32 fault/reconnect run'),('device_alert_summary.json','Actual ESP32 alert experiment')]:
        path=EVIDENCE/name
        if not path.exists():
            p('<b>'+label+':</b> NOT YET VERIFIED')
            continue
        s=read_json(path)
        if name=='firmware_build.json':
            details='; '.join(Path(a['path']).name+': '+str(a['bytes'])+' bytes' for a in s['artifacts'] if a['path'].endswith('.bin'))
            p('<b>'+label+':</b> '+details+'. Build size is separate from flash/load evidence.')
        elif name=='esp32_parity_summary.json':
            p('<b>'+label+':</b> passed='+str(s['passed'])+'; class agreement='+str(s['same_class_windows'])+'/20; board='+s['board_id']+'; CPU='+str(s['cpu_mhz'])+' MHz. Stage median/p95 in microseconds: features '+str(s['feature_us'])+'; inference '+str(s['inference_us'])+'.')
        else:
            p('<b>'+label+':</b> '+str(s['statuses'])+'; accuracy on unique OK='+str(s['accuracy'])+'; coverage='+str(s['coverage'])+'. See the corresponding sanitized JSON for sample counts, measured timing and status events.')
    p('Source: firmware/, tools/flash_and_measure.ps1, tools/run_all_device_checks.py and docs/REPORT_SCREENSHOTS.md. A present result file records an experiment, not a team signature or independent sampling-clock confirmation.')
    device_audit=read_json(EVIDENCE/'audit_device.json') if (EVIDENCE/'audit_device.json').exists() else None
    if device_audit and device_audit['passed']:
        board=read_json(EVIDENCE/'device_board.json');dc=read_json(EVIDENCE/'device_clean_summary.json');df=read_json(EVIDENCE/'device_faults_summary.json');da=read_json(EVIDENCE/'device_alert_summary.json')
        p('<b>Measured experiment audit: PASS.</b> This checks the same board, firmware ELF/model hashes, 20-window UART parity, 236-window validation, actual fault/LWT recovery and the 118-window alert experiment. It does not sign G0-G7.')
        table([['Actual board/runtime value','Measurement'],['CPU / physical flash',str(board['cpu_mhz'])+' MHz / '+str(board['flash_bytes'])+' bytes'],['Tensor arena',str(board['arena_bytes'])+' bytes'],['Free heap at UART board capture',str(board['free_heap'])+' bytes'],['Clean-run heap low-water',str(dc['device_counters']['low_water_heap'])+' bytes'],['Alert-run heap low-water',str(da['device_counters']['low_water_heap'])+' bytes'],['Same board identity',board['board_id']]],[240,230])
        story.append(PageBreak())
        heading('Actual ESP32 feature parity')
        rows=list(csv.DictReader((EVIDENCE/'esp32_parity.csv').open(encoding='utf-8')))
        table([['Feature','Max absolute error','Max relative error (%)','Pass']]+[[r['name'],f"{float(r['max_absolute_difference']):.7g}",f"{float(r['max_percent_difference_nonzero_pc']):.6g}",r['pass_1percent_with_zero_abs_floor']] for r in rows],[170,105,115,80])
        p('Measured on the same 20 exact shuffled raw validation windows after ten warm-up windows. Each feature must meet 1% relative tolerance with an explicit absolute floor of 1e-5 near zero. All 20 predicted classes agree with the PC reference. The requester accepted this tolerance for Progress 2 in P2-ACCEPT-20261214.')
        p('Firmware ELF SHA-256: '+board['firmware_elf_sha256'],'Code')
        story.append(PageBreak())
        heading('Actual device timing and alert behavior')
        table([['Clean run metric','n','Median','p95'],['Feature extraction (microseconds)',dc['feature_time_us']['n'],dc['feature_time_us']['median'],dc['feature_time_us']['p95']],['Inference (microseconds)',dc['inference_time_us']['n'],dc['inference_time_us']['median'],dc['inference_time_us']['p95']],['PC send to result (milliseconds)',dc['end_to_end_ms']['n'],f"{dc['end_to_end_ms']['median']:.3f}",f"{dc['end_to_end_ms']['p95']:.3f}"]],[230,40,100,100])
        fig('device_timing.png')
        fig('device_alert_timeline.png')
        t=da['alert_test']
        p(f"Actual alert delay: {t['delay_windows']} windows / {t['delay_seconds_actual']:.3f} seconds; false transitions and active healthy windows: {t['false_alert_transitions']} / {t['false_alert_windows']}. The requested clean replay rate was 5 windows/s; achieved rate was {dc['achieved_windows_per_second']:.3f} windows/s. Compute timing, end-to-end latency and transport throughput are different measurements. Continuous 12 kHz acquisition capacity is not established by this replay.")
        story.append(PageBreak())
        heading('Observed neutral MQTT input headers')
        matches=[d for d in (ROOT/'runs/device_mqtt').glob('clean-*') if (d/'outcomes.json').is_file() and read_json(d/'outcomes.json')['run_id']==dc['run_id']]
        if len(matches)!=1:raise ValueError('Expected one actual device clean capture')
        packets=[json.loads(line) for line in (matches[0]/'mqtt_capture.jsonl').read_text().splitlines()]
        import uuid
        observed=[]
        for event in packets:
            if event['direction']!='tx' or not event['topic'].endswith('/window'):continue
            payload=event['payload'];h=bytes.fromhex(payload['header_hex'])
            seq=int.from_bytes(h[40:44],'little')
            if any(r[0]==seq for r in observed):continue
            observed.append([seq,str(uuid.UUID(bytes=h[24:40])),payload['bytes'],h[56:60].hex()])
            if len(observed)==10:break
        if len(observed)!=10:raise ValueError('Ten real neutral input messages required')
        table([['Sequence','Neutral window UUID','Bytes','CRC field (wire hex)']]+observed,[55,240,55,120])
        p('Source: actual clean-run MQTT capture, topic mct462/v2/window; run '+dc['run_id']+'. Input messages contain a 64-byte header plus 8192 raw float32 sample bytes. All ten shown have 2048 samples, nominal Fs=12000 Hz and scale=1.0. Headers contain no class, recording or split labels. The table shows observed CRC bytes; CRC verification was performed by the firmware on complete packets.')
        table([['Fault experiment evidence','Observed'],['Primary window outcomes',str(df['statuses'])],['Incomplete / corrupted / out-of-order',str([df['device_counters'][k] for k in ('incomplete','corrupted','out_of_order')])],['Duplicate results',df['duplicate_results']],['Retained online / LWT offline / reconnect',[e['online'] for e in df['status_events']]],['Queue drops',df['device_counters']['queue_drops']]], [250,220])
        story.append(PageBreak())
        heading('Live ESP32 dashboard capture')
        fig('screenshots/S06_live_clean_overview.jpg',280)
        p('Actual browser capture during clean replay, run '+dc['run_id']+'. The board was online and processing real raw windows. Predictions only are displayed; ground truth is evaluated separately after replay. This is a partial overview; the complete original capture and SHA-linked capture manifest are included with the evidence. A physical board/module photograph remains pending.')
        if (EVIDENCE/'screenshots/S09_completed_alert_overview.jpg').exists():
            story.append(PageBreak())
            heading('Completed device alert experiment')
            fig('screenshots/S09_completed_alert_overview.jpg',280)
            p('Actual browser capture after the 118-window experiment, run '+da['run_id']+'. Completed denotes retained experiment results, not continuing sensor acquisition. The PC evaluator separately confirms 59 healthy and 59 fault windows, zero false alert transitions, and a third-fault-window trigger. The alert remains active at the end of the fault sequence by design.')
    archive_manifest=EVIDENCE/'screenshots/archive_capture_manifest.json'
    if archive_manifest.exists():
        captured=read_json(archive_manifest)
        page_sources={r['id']:r for r in read_json(EVIDENCE/'capture_pages_manifest.json')}
        if {r['id'] for r in captured}!=set(page_sources):raise ValueError('Complete archive screenshot set required')
        story.append(PageBreak());heading('Archived evidence capture index')
        p('These ten screenshots are actual browser captures of views built from saved physical-device UART/build/flash/MQTT logs and measured evaluator output. They carry explicit archive labels and source/image hashes. The earlier live dashboard screenshots are identified separately. No live terminal session or new experiment is reconstructed.')
        table([['Capture','Evidence'],*[[r['id'],page_sources[r['id']]['title']] for r in captured]],[70,400])
        p('The complete original logs remain locally under runs/. Raw waveforms, private truth keys and credentials are excluded from the shared package. The requesting user accepted the Progress 2 processing assumption and working interface; the physical board photograph remains outstanding.')
        from PIL import Image as PILImage
        for shot in captured:
            f=EVIDENCE/'screenshots'/shot['file']
            if sha(f)!=shot['sha256'] or page_sources[shot['id']]['page_sha256']!=shot['page_sha256']:raise ValueError('Archive screenshot/source hash mismatch')
            story.append(PageBreak());heading('Evidence capture '+shot['id']+': '+page_sources[shot['id']]['title'])
            with PILImage.open(f) as im:w,h=im.size
            fig('screenshots/'+shot['file'],min(470,580*w/h))
            p('Actual browser screenshot of the read-only archived evidence view. It displays saved original UART/build/flash/MQTT excerpts or measured evaluator output; it is not an original live terminal session or a new test. Captured UTC: '+shot['captured_utc']+'. Source and image SHA values are in the included manifests. Board '+shot['board_id']+'.')
    story.append(PageBreak())
    heading('11. Reproduction and evidence index')
    p('Run from the repository root with the existing Python 3.11 virtual environment. The verified direct dependencies are pinned in requirements-progress2.txt. No extra MQTT/UI packages are needed. Complete rebuild:')
    p('.venv/Scripts/python.exe tools/reproduce.py --rebuild','Code')
    p('Verification: python tools/integrity_audit.py --scope pc; python tools/audit_device_evidence.py; python tools/check_bootstrap.py. The full-scope audit also includes later V2-V5 and freeze evidence, so its status is separate from Progress 2 device experiments. Inspect the English guide and Arabic hand-off before integration.')
    table([['Artifact','Location'],['Pipeline source','ml/prepare.py; ml/normalization.py; ml/train_v1.py'],['Feature/packet draft','contracts/features_v1.json; contracts/protocol_v2_draft.md'],['Model and constants','models/V1/; models/common/'],['Sanitized evidence','docs/evidence/progress2/'],['Private arrays/keys','data/processed/progress2/; data/private_runs/progress2/'],['Private logs/CSV','runs/progress2/'],['PC tools','pc/; tools/run_progress2_pc.py; tools/compare_parity.py'],['Guides','docs/PROGRESS2_PC_GUIDE.md; docs/PROGRESS2_HANDOFF_AR.md']],[150,320])
    p('Sources: supplied Progress 2 assignment D1-D8; supplied MCT462_Progress1_Technical_Report.pdf (15 pages), particularly sections 2,4,6,8; existing A/B/C hand-offs and dependency matrix; original local MAT files and selected private manifest; current code, tests and SHA-linked run artifacts. This report adds no independent clock proof and does not reproduce the historical all-recording D3 diagnostic.')
    p('Environment: Python '+model['python']+', TensorFlow '+model['tensorflow']+', NumPy '+model['numpy']+'. Model config and source hashes are in model_manifest.json. All actual source filenames, truth keys, raw recordings and per-window private results remain excluded from the sanitized package.')
    def footer(canvas,doc):
        canvas.setFont('Helvetica',8);canvas.setFillColor(colors.HexColor('#466582'))
        canvas.drawString(40,25,'MCT462 | Progress 2 | Requester-accepted policy | Original Fs not clock-measured')
        canvas.drawRightString(555,25,str(doc.page))
    pdf=out/'MCT462_Progress2_Technical_Report.pdf'
    SimpleDocTemplate(str(pdf),pagesize=(595.28,841.89),leftMargin=50,rightMargin=50,topMargin=40,bottomMargin=45).build(story,onFirstPage=footer,onLaterPages=footer)
    summary=f'''# Progress 2 PC completion\n\nStatus: REQUESTER ACCEPTED FOR PROGRESS 2; see P2-ACCEPT-20261214.\n\n- Training windows: 442; validation: 236; final: 237 metadata-only.\n- V1 parameters: {model['parameters']}; raw/gzip bytes: {model['raw_model_bytes']}/{model['gzip_model_bytes']}.\n- 2 HP validation accuracy: {v['accuracy']:.6f}; macro-F1: {v['macro_f1']:.6f}.\n- Full raw MQTT host replay: {clean['statuses']}; matches PC baseline.\n- Fault run: {fault['statuses']}; host LWT/reconnect and cached duplicate verified.\n- Alert delay: {test['delay_windows']} windows / {test['delay_seconds_actual']} host seconds.\n- Final waveform reads: 0. Device features/timing/deployed size: NOT MEASURED.\n\nRead docs/PROGRESS2_PC_GUIDE.md and docs/PROGRESS2_HANDOFF_AR.md.\n'''
    summary=summary.replace('# Progress 2 PC completion','# Progress 2 implementation and measured validation')
    if (EVIDENCE/'audit_device.json').exists():
        device_audit=read_json(EVIDENCE/'audit_device.json')
        summary=summary.replace('Device features/timing/deployed size: NOT MEASURED.','Device measurements: see firmware_build.json, esp32_parity_summary.json and device_*_summary.json.')
        summary+='\nActual Progress 2 device experiment audit passed: '+str(device_audit['passed'])+'.\n'
        summary+='Physical board photo remains pending. The requester accepted the processing assumption and working contract; separate B/C/instructor signatures are not recorded.\n'
    (out/'READ_ME_FIRST.md').write_text(summary,encoding='utf-8')
    private_out=ROOT/'output/progress2';private_out.mkdir(parents=True,exist_ok=True)
    bfiles=[ROOT/'models/V1/model.tflite',ROOT/'models/V1/v1_fp32.h',ROOT/'models/V1/model_manifest.json',ROOT/'models/common/norm_constants.h',ROOT/'models/common/normalization_v1.json',ROOT/'contracts/features_v1.json',ROOT/'contracts/protocol_v2_draft.md',PREP/'parity/raw_validation_windows.h']
    bfiles.extend(p for p in (ROOT/'fixtures/protocol_v2').iterdir() if p.is_file())
    bfiles.extend([ROOT/'fixtures/golden/windows.bin',ROOT/'fixtures/golden/expected.json'])
    with zipfile.ZipFile(private_out/'B_Integration_Kit.zip','w',zipfile.ZIP_DEFLATED) as z:
        for f in bfiles:z.write(f,('parity/'+f.name) if 'parity' in f.parts else f.relative_to(ROOT).as_posix())
        z.writestr('READ_ME_FIRST.txt','PRIVATE VALIDATION RAW-WINDOW KIT - do not commit to Git.\n20 raw shuffled windows; neutral UUIDs; no labels/expected outputs.\nImplement features/normalization in C/C++, load exact model SHA, export measured features/class/times and board_id/cpu_mhz.\nUse tools/compare_parity.py with the private PC evaluator key. Requester accepted the v2 working interface for Progress 2; see P2-ACCEPT-20261214.\nModel manifest validation metrics are aggregate PC evidence, not ESP32 measurements.\n')
    # Include only explicitly selected code/model/sanitized evidence. No raw sources or private kit.
    members=[]
    for folder in ['ml','pc','tools','tests','contracts','models','docs/evidence/progress2','fixtures/golden','fixtures/protocol_v2','docs/handoffs']:
        members.extend(p for p in (ROOT/folder).rglob('*') if p.is_file() and '__pycache__' not in p.parts and p.suffix not in ('.pyc','.mat'))
    members.extend(p for p in (ROOT/'firmware').iterdir() if p.is_file() and p.name not in ('sdkconfig','sdkconfig.old'))
    members.extend(p for p in (ROOT/'firmware/main').iterdir() if p.is_file())
    members.extend(ROOT/f for f in ['pytest.ini','configs/device_network.example.json','docs/REPORT_SCREENSHOTS.md'])
    members.extend(ROOT/f for f in ['docs/decisions/PROGRESS2_ACCEPTANCE.md','docs/decisions/PROGRESS2_REQUESTER_ACCEPTANCE.json','docs/decisions/G0_OPEN_DECISIONS.md'])
    members.extend(ROOT/f for f in ['README.md','requirements-progress2.txt','requirements-d3.txt','confirm_fs.py','AGENTS.md','.gitignore','.gitattributes','docs/PROGRESS2_PC_GUIDE.md','docs/PROGRESS2_HANDOFF_AR.md'])
    members.extend([pdf,out/'READ_ME_FIRST.md'])
    checks=''.join(sha(p)+'  '+p.relative_to(ROOT).as_posix()+'\n' for p in sorted(set(members)))
    (out/'SHA256SUMS.txt').write_text(checks,encoding='utf-8')
    package=out/'MCT462_Progress2_Complete_Package.zip'
    with zipfile.ZipFile(package,'w',zipfile.ZIP_DEFLATED) as z:
        for f in sorted(set(members)):z.write(f,f.relative_to(ROOT).as_posix())
        z.write(out/'SHA256SUMS.txt','SHA256SUMS.txt')
    if archive_manifest.exists():
        with zipfile.ZipFile(out/'MCT462_Progress2_Screenshots.zip','w',zipfile.ZIP_DEFLATED) as z:
            for f in sorted((EVIDENCE/'screenshots').glob('*')):
                if f.is_file():z.write(f,'screenshots/'+f.name)
            z.write(EVIDENCE/'capture_pages_manifest.json','capture_pages_manifest.json')
            z.write(ROOT/'docs/REPORT_SCREENSHOTS.md','README_SCREENSHOTS.md')
    print('REPORT',pdf.relative_to(ROOT),'PACKAGE',package.stat().st_size,'B kit local only',flush=True)


if __name__=='__main__':main()
