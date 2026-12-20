"""Rebuild the submitted 36-page baseline with explicit, evidence-preserving revisions.

No model, private data, firmware or run is changed. --baseline-only copies the exact
submission source. Optional aggregate experiments and archived captures are embedded
only if produced by their dedicated scripts.
"""
import argparse
import csv
import hashlib
import json
import shutil
from io import BytesIO
from pathlib import Path
import fitz
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
E = ROOT / 'docs/evidence/progress2'
BASE = E / 'report_baseline_36p.pdf'
OUT = ROOT / 'deliverables/progress2_pc/MCT462_Progress2_Technical_Report.pdf'
BASE_SHA = '658b86ec72c0e682a31ef2218c07c0dc4ac0faeb27e6aaaa8ba9e83066aa065e'
BLUE = (0.07, 0.20, 0.32)
INK = (0.12, 0.16, 0.20)
WHITE = (1, 1, 1)


def clear(p, x0, y0, x1, y1):
    p.add_redact_annot(fitz.Rect(x0, y0, x1, y1), fill=WHITE, cross_out=False)
    p.apply_redactions(images=2, graphics=2, text=0)


def box(p, y, text, end, size=10.1, x=55, right=540, bold=False, align=0):
    r=fitz.Rect(x,y,right,end)
    if p.insert_textbox(r,text,fontsize=size,fontname='hebo' if bold else 'helv',
                        color=BLUE if bold else INK,align=align,lineheight=1.21) < 0:
        raise ValueError(f'Text does not fit page {p.number+1}: {text[:70]}')


def replace_area(p,y,end,text,size=10.1,bold=False):
    clear(p,53,y,542,end)
    box(p,y+1,text,end-1,size,bold=bold)


def replace_phrase(p,old,new):
    matches=p.search_for(old)
    if not matches:
        raise ValueError(f'Missing expected phrase: {old}')
    for r in matches:
        # Only replace a whole text line when the new text fits its existing row.
        clear(p,r.x0-0.3,r.y0-0.3,r.x1+3,r.y1+0.5)
        p.insert_text((r.x0,r.y1-2),new,fontsize=min(9, r.height*0.8),fontname='helv',color=INK)


def row_table(p, y, headers, rows, widths, size=9, row_h=22):
    x=55
    for i,row in enumerate([headers]+rows):
        x=55
        p.draw_rect(fitz.Rect(x,y,x+sum(widths),y+row_h),color=(.78,.83,.87),fill=(.88,.93,.96) if i==0 else WHITE,width=.45)
        for value,w in zip(row,widths):
            if p.insert_textbox(fitz.Rect(x+5,y+4,x+w-5,y+row_h-2),str(value),
                                fontsize=size,fontname='hebo' if i==0 else 'helv',color=INK)<0:
                raise ValueError(f'Table cell does not fit: {value}')
            x+=w
        y+=row_h


def logo(p, path, rect):
    if path.exists():
        p.insert_image(fitz.Rect(rect),filename=str(path),keep_proportion=True)


def footer(p, n):
    p.draw_line((55,790),(540,790),color=(.65,.73,.80),width=.5)
    p.insert_text((55,808),'MCT 462 | Progress 2 Technical Report',fontsize=8,color=BLUE)
    p.insert_text((507,808),f'Page {n}',fontsize=8,color=BLUE)


def new_page(d,title):
    p=d.new_page(width=595.304,height=841.89)
    box(p,77,title,111,20,bold=True)
    footer(p,len(d))
    return p


def evidence_image(p,name,rect):
    """Use the original team-supplied capture; WebP is decoded only for PDF embedding."""
    path=E/'screenshots/20261220'/name
    if not path.is_file():raise FileNotFoundError(path)
    stream=BytesIO()
    with Image.open(path) as im:im.convert('RGB').save(stream,format='PNG')
    p.insert_image(fitz.Rect(rect),stream=stream.getvalue(),keep_proportion=True)


def evidence_appendix(d):
    clean=json.loads((E/'device_clean_summary.json').read_text(encoding='utf-8'))
    outage=json.loads((E/'device_physical-outage_summary.json').read_text(encoding='utf-8'))
    recovery=json.loads((E/'device_alert-recovery_summary.json').read_text(encoding='utf-8'))
    a=outage['external_outage_test'];r=recovery['alert_recovery_test']
    if not (clean['matches_pc_baseline'] and a['all_windows_ok'] and r['passed']):raise ValueError('Required measured tests did not pass')
    start=len(d)+1
    p=new_page(d,'Appendix H. Live validation follow-up')
    box(p,115,'20 December 2026 | Real ESP32, same V1 model and firmware as the earlier experiments. This follow-up independently repeats clean validation and extends the original UART-commanded outage and one-way alert tests. All source windows are from 2 HP validation; no final waveforms were opened.',174,10)
    box(p,182,'Table H1. Follow-up device experiments (unique successful windows)',201,10,bold=True)
    row_table(p,205,['Experiment','OK / missing / rejected','Accuracy','Result'],[
        ['Clean (four classes)','236 / 0 / 0','100%','59 per class'],['External AP toggle','40 / 0 / 0','100%','6 + 34; same run'],['Alert recovery','60 / 0 / 0','100%','CLEAR - ACTIVE - CLEAR']],[153,135,70,127],8.6,25)
    box(p,316,'Table H2. Repeat clean timing, n = 236; medians / p95',334,10,bold=True)
    row_table(p,337,['Metric','Median','p95'],[
        ['Feature extraction (ms)',f"{clean['feature_time_us']['median']/1000:.3f}",f"{clean['feature_time_us']['p95']/1000:.3f}"],
        ['Inference (ms)',f"{clean['inference_time_us']['median']/1000:.3f}",f"{clean['inference_time_us']['p95']/1000:.3f}"],
        ['PC send to result (ms)',f"{clean['end_to_end_ms']['median']:.0f}",f"{clean['end_to_end_ms']['p95']:.0f}"]],[245,120,120],9,23)
    box(p,438,f"Requested: 5 windows/s; achieved: {clean['achieved_windows_per_second']:.3f} windows/s over {clean['elapsed_s']:.1f} s (includes run overhead). Dashboard collector rate: 1.12 windows/s. No continuous acquisition claim. Full four-class macro-F1 = 1.0; clean confusion matrix matches the PC baseline.",492,10)
    evidence_image(p,'S12_clean_online.webp',(55,505,540,711))
    box(p,719,'Figure H1. Live dashboard during the clean repeat (16 accepted windows, Online).',747,9.5,bold=True)
    box(p,751,'Run '+clean['run_id']+' | board '+clean['board_id'],778,8)

    p=new_page(d,'H.1 Clean validation: completed')
    box(p,115,'All 236 expected windows were accepted once. This is a prediction-only dashboard; the private evaluator independently checks the true labels. The 100% score displayed for one prediction is not calibrated probability of correctness.',164,10)
    evidence_image(p,'S16_clean_completed.webp',(55,177,540,394))
    box(p,400,'Figure H2. Completed clean validation, 236 accepted, zero rejected or duplicate.',426,9.6,bold=True)
    evidence_image(p,'S17_clean_distribution.webp',(55,437,540,641))
    box(p,647,'Figure H3. All four classes appear exactly 59 times (25% each).',673,9.6,bold=True)
    box(p,683,'The dashboard shows feature and inference times from device messages. End-to-end latency is available only to the private PC evaluator, which pairs send and receive timestamps. The full four-class result is specific to these correlated validation windows and one recording per class.',758,10)

    p=new_page(d,'H.2 Actual Wi-Fi outage and recovery')
    box(p,115,'Unlike the historical UART-commanded fault run (Section 10), the operator disabled and re-enabled a dedicated 2.4 GHz Windows Mobile Hotspot while the ESP32 stayed USB-powered. The PC MQTT client used loopback, so the broker and dashboard stayed available independently of the hotspot.',181,10)
    evidence_image(p,'S20_outage_offline.webp',(55,190,540,396))
    box(p,401,'Figure H4. Actual Offline state; six unique predictions retained.',424,9.5,bold=True)
    evidence_image(p,'S21_outage_reconnected.webp',(55,435,540,640))
    box(p,646,'Figure H5. Actual Online state after reconnection; same run, count advancing.',670,9.5,bold=True)
    box(p,682,f"New broker offline/LWT event and subsequent online event matched the same device/model; replay resumed at seq {a['resume_seq']}. Prompt to offline observation: {a['prompt_to_offline_s']:.2f} s; offline to online observation: {a['offline_to_online_observed_s']:.2f} s, including the operator's restoration time. The replay paused during the outage; no buffered in-flight or continuous acquisition claim.",763,10)

    p=new_page(d,'H.3 Outage completion and alert test')
    evidence_image(p,'S22_outage_completed.webp',(55,119,540,323))
    box(p,329,'Figure H6. Completed external-outage run: 40/40 accepted, no gaps or duplicates.',353,9.5,bold=True)
    box(p,364,'Run '+outage['run_id']+'; six successful windows before and 34 after the outage. The schedule exercised a single bearing class, so fixed four-class macro-F1 = 0.25; this is NOT a balanced classifier benchmark.',414,10)
    box(p,427,'Maintenance alert recovery: three controlled phases',452,13,bold=True)
    box(p,459,'A new 60-window schedule uses distinct validation windows: 20 healthy, 20 outer-race fault, 20 healthy. No private recording boundary resets are inserted. The alert is computed on the PC collector from the real ESP32 predictions, not on fabricated labels.',513,10)
    evidence_image(p,'S23_recovery_healthy.webp',(55,524,540,745))
    box(p,749,'Figure H7. First phase: Healthy, CLEAR, same recovery run.',775,9.5,bold=True)

    p=new_page(d,'H.4 Maintenance alert recovery')
    evidence_image(p,'S24_recovery_active.webp',(55,115,540,345))
    box(p,352,'Figure H8. Fault phase: Outer race, ACTIVE after three faulty predictions.',376,9.5,bold=True)
    evidence_image(p,'S25_recovery_clear.webp',(55,386,540,635))
    box(p,642,'Figure H9. Return to Healthy; alert cleared after the fifth healthy result.',665,9.5,bold=True)
    box(p,678,f"Actual collector history (not just the reconstructed dashboard strip): activated at seq {r['trigger_seq']} ({r['trigger_seconds_actual']:.3f} s from first fault send) and cleared at seq {r['clear_seq']} ({r['clear_seconds_actual']:.3f} s from first recovery healthy send). Initial false alerts = 0; reset boundaries = 0; accepted = 60/60. Fixed four-class macro-F1 = 0.50 because two classes are absent; all predictions are correct.",763,10)

    p=new_page(d,'H.5 Recovery completion and hardware')
    evidence_image(p,'S26_recovery_completed.webp',(55,118,540,359))
    box(p,365,'Figure H10. Completed recovery run: 40 Healthy, 20 Outer race, final CLEAR.',391,9.5,bold=True)
    box(p,398,'Run '+recovery['run_id']+' | Model '+recovery['model_sha256'][:8]+' | 60/60 OK.',432,9)
    evidence_image(p,'S02_physical_setup.webp',(75,440,520,737))
    box(p,744,'Figure H11. Team-supplied physical bench photograph: ESP32 powered by USB, completed dashboard visible. This is replay-based validation, not a live accelerometer measurement.',777,9.1,bold=True)
    return start


def build_historical(output,baseline_only=False):
    if hashlib.sha256(BASE.read_bytes()).hexdigest()!=BASE_SHA:
        raise ValueError('Immutable submitted report baseline has changed')
    output.parent.mkdir(parents=True,exist_ok=True)
    if baseline_only:
        shutil.copyfile(BASE,output)
        return
    d=fitz.open(BASE)
    # B5: preserve actual baseline date; revised date is not a claimed submission date.
    p=d[0]; clear(p,53,64,542,770)
    logos=ROOT/'pc/static/logos'
    logo(p,logos/'ainshams_foe.png',(68,74,240,154))
    logo(p,logos/'uel.png',(355,74,527,154))
    box(p,184,'Ain Shams University | Faculty of Engineering\nUniversity of East London',240,14,bold=True,align=1)
    box(p,250,'Department of Mechatronics Engineering\nMCT 462 - Selected Topics in Industrial Mechatronics\nFall 2026',325,12,align=1)
    box(p,337,'Progress 2 Technical Report',385,24,bold=True,align=1)
    box(p,391,'TinyML Bearing Fault Diagnosis and Maintenance Alerting on ESP32',444,14,bold=True,align=1)
    box(p,455,'Submitted by\nMichael Hany Shawky  |  23P0409\nYoussef Gerges Ayad  |  23P0413\nPaula Adel Harby  |  23P0405',565,13,align=1)
    box(p,590,'Original report: 14 December 2026\nRevision and follow-up bench measurements: 20 December 2026',655,10,align=1)
    box(p,680,'V1 FP32 model | Physical ESP32 edge node | Team decision P2-ACCEPT-20261214',725,10,align=1)

    p=d[1];clear(p,53,74,542,760)
    box(p,78,'Team contribution record',110,20,bold=True)
    box(p,115,'Table 1 records delivered artifacts by the established role allocation. Individual authorship and B/C/instructor signatures are not independently established by the available history.',156,10)
    box(p,160,'Table 1. Team roles and delivered artifacts',176,10,bold=True)
    row_table(p,181,['Member / ID','Role','Delivered artifacts'],[
        ['Michael Hany Shawky / 23P0409','A - Data / ML','ml/prepare.py; ml/feature_reference.py; ml/normalization.py; ml/train_v1.py; models/V1'],
        ['Youssef Gerges Ayad / 23P0413','C - IoT / testing','pc/replay.py; pc/evaluator.py; pc/collector.py; pc/dashboard.py'],
        ['Paula Adel Harby / 23P0405','B - Firmware','firmware/main/features.cpp; model_runner.cpp; protocol.cpp; device evidence']
    ],[167,85,233],8,45)
    box(p,378,'Executive summary',410,20,bold=True)
    box(p,416,'A PC replays raw CWRU drive-end vibration windows over MQTT. One physical ESP32 computes 17 features and classifies each window; labels stay with the private PC evaluator. The 20 December follow-up verifies live classification, external Wi-Fi outage recovery and alert clearance. Achieved 1.097 windows/s is not continuous acquisition; 3 HP remains sealed.',484,10)
    row_table(p,492,['Measured key result','Value'],[
        ['[ESP32] 2 HP validation (OK / rejected / missing)','236 / 0 / 0; accuracy 1.0, macro-F1 1.0'],
        ['[ESP32] Feature / class parity','17/17 features pass; 20/20 classes agree'],
        ['Repeat clean feature time (median / p95)','55.344 / 60.669 ms'],
        ['Repeat clean inference time (median / p95)','1.177 / 2.853 ms'],
        ['V1 raw / gzip model','6,788 / 5,350 bytes'],
        ['External Wi-Fi outage (20 Dec)','40/40 OK; resumed at seq 6; new LWT + online'],
        ['Alert recovery (20 Dec)','60/60 OK; activate after 3, clear after 5']
    ],[245,240],8.5,31)
    # Existing numbering is retained; new entries appended in lists.
    p=d[4];replace_area(p,116,133,'Table 1. Team roles and delivered artifacts',8);box(p,117,'2',132,8,x=500,align=2)
    p=d[5];box(p,446,'Additional terms',467,12,bold=True)
    row_table(p,472,['Term','Meaning'],[['TinyML','Machine learning on resource-constrained embedded systems'],['CWRU','Case Western Reserve University'],['TLS','Transport Layer Security'],['z-score','Feature standardized by training mean and standard deviation'],['SQLite','Local relational database engine'],['NN','Neural network'],['K-of-N','Trigger when K of the last N predictions are faulty']],[120,365],9,26)
    # B10: draw explicit laptop/broker/Wi-Fi/ESP32 and private trust boundary.
    p=d[7]
    clear(p,53,92,542,418)
    p.draw_rect(fitz.Rect(55,102,385,392),color=(.74,.82,.89),width=1)
    box(p,106,'LAPTOP / LOCAL NETWORK',125,9,bold=True,x=65,right=375)
    def node(x,y,w,h,label,fill):
        p.draw_rect(fitz.Rect(x,y,x+w,y+h),color=(.35,.48,.60),fill=fill,width=.7)
        box(p,y+6,label,y+h-3,9,x=x+5,right=x+w-5,align=1)
    def arrow(x1,y1,x2,y2):
        p.draw_line((x1,y1),(x2,y2),color=BLUE,width=1.1)
        import math
        a=math.atan2(y2-y1,x2-x1)
        for t in (-.45,.45):p.draw_line((x2,y2),(x2-7*math.cos(a+t),y2-7*math.sin(a+t)),color=BLUE,width=1.1)
    pc_fill=(.88,.94,.98);green=(.87,.96,.91);amber=(1,.95,.83)
    node(66,136,132,55,'PC replay\nRaw windows + UUID',pc_fill)
    node(225,136,146,55,'Python local broker\npc/local_broker.py',pc_fill)
    node(410,126,130,78,'ESP32 edge node\nPacket check + queue\n17 features + NN',green)
    arrow(198,163,225,163);arrow(371,149,410,149);arrow(410,183,371,183)
    box(p,124,'Wi-Fi',140,8,x=373,right=410,align=1)
    box(p,210,'window / result',226,8,x=410,right=540,align=1)
    node(66,240,132,55,'Collector\nRead-only public DB',pc_fill)
    node(225,240,146,55,'Dashboard\n3-of-5 maintenance alert',pc_fill)
    arrow(298,191,298,227);p.draw_line((298,227),(132,227),color=BLUE,width=1.1);arrow(132,227,132,240)
    box(p,208,'result / health / status',224,8,x=148,right=295,align=1)
    arrow(198,267,225,267)
    node(66,319,132,55,'Private truth map\nPC evaluator only',amber)
    node(225,319,146,55,'Evaluator\nJoins prediction & truth',amber)
    arrow(198,346,225,346);p.draw_line((132,295),(132,306),color=BLUE,width=1.1);p.draw_line((132,306),(298,306),color=BLUE,width=1.1);arrow(298,306,298,319)
    box(p,397,'Blue: laptop processing | Green: ESP32 | Amber: private evaluation only',417,9)
    # B6/B8
    p=d[8];replace_area(p,112,245,'Progress 1 established board identity (ESP32-D0WD-V3 rev. 3.1, 160 MHz, 4 MiB flash, 303,320 B free heap, ESP-IDF v6.1) and sampling-rate diagnostics. Healthy records retain an unconfirmed 48 kHz working assumption; R05 and R12 remain unresolved. Progress 2 adds the FIR conversion, recording-level split, V1 export and physical edge replay. The original manifest and golden feature fixtures remain unchanged.',10)
    replace_area(p,343,400,'Team decision P2-ACCEPT-20261214: healthy 0/1/2 HP is assumed 48 kHz and converted to nominal 12 kHz using Kaiser FIR polyphase 4:1 decimation. Fault data use 12 kHz. The fault diameter is 0.007 inch; outer-race defects are at 6 o\'clock. See Appendix F and [4]-[6].',9.5)
    # B4
    p=d[10];box(p,691,'Numeric precision: ESP32 time-domain moments, sums and power accumulation use double. The FFT butterflies, Hann and twiddle arrays use float32 (constant-input analytic spectrum uses double). The final 17 values are cast to float32; z-score normalization and TFLite Micro inference are FP32.',764,9.5)
    p=d[13];box(p,724,'Mixed double/float32 features are distinct from FP32 normalization and inference [7], [10]; MQTT and ESP-IDF follow [8], [9]. Double-precision arithmetic is a plausible contributor to feature latency; profiling and V2-V5 optimization are needed.',770,9.1)
    p=d[12];replace_area(p,195,228,'Validation was 100% at epoch 5. The selected checkpoint used 2 HP validation macro-F1 and validation loss, so these are not untouched test results. Only one recording per class is represented.',9)
    # B3
    p=d[15];box(p,610,'Compute-only capacity: 1/(0.055544 + 0.001180) = 17.63 windows/s versus 5.86 windows/s for gap-free 12 kHz; the feature+inference duty cycle at that rate is about 33%. Transport/replay stop-and-wait is the bottleneck in the measured configuration. The logged end-to-end results show a shorter ~200-500 ms cluster and a larger ~1.1-1.3 s cluster; the logs do not isolate the root cause. This is not a real-time claim. A pipelined-replay test is pending.',753,10)
    box(p,680,'Historical 13 December run retained above. The independent 20 December repeat is tabulated in Appendix H, with updated device timings and measured throughput.',743,9.4,bold=True)
    # B2/B12
    p=d[16];replace_area(p,352,396,'Diagnostic app includes runtime, Wi-Fi/MQTT, buffers and raw-window assets. These explain reduced heap versus Progress 1 (303,320 B); production build size is TODO. DRAM 90.81% and alert heap low-water 19,832 B are memory risks.',9.5)
    box(p,696,'The clean run repeated seq 147 after the 2 s result timeout (first result at 2.422 s). Fault run seq 4 was intentionally duplicated; seq 11 retried at 2.000 s and returned at 2.641 s. The host fault run recorded one duplicate. Duplicate events were not scored twice. The outage was UART-commanded, not a disconnected access point.',771,9.5)
    # B13: keep limitations and decisions, replace exact internal language.
    p=d[20]; replace_area(p,111,284,'- Healthy sampling rate is assumed; independent clock proof is absent.\n- Validation has one 2 HP recording per class; 0.007-inch faults, outer race at 6 o\'clock; correlated windows; no industrial generalization.\n- Repeat achieved 1.097 windows/s at 5 requested; no continuous 12 kHz acquisition.\n- Static DRAM 90.81%; outage low-water heap 19,476 B.\n- MQTT authenticated, not TLS encrypted; dashboard has no authentication (loopback only).\n- One board, replayed data; no live sensor. External outage paused replay before resuming.\n- Bench photo captured; close-up module markings and B/C/instructor signatures not independently verified.',9.5)
    replace_area(p,389,405,'Authority                     Team decision P2-ACCEPT-20261214 (14 December 2026)',9)
    replace_area(p,447,462,'Protocol and replay         Working v2 with START / SKIP / END',8)
    replace_area(p,526,590,'P2-ACCEPT-20261214 records a working policy, not a signed G0, G6 or institutional gate. B/C/instructor approval remains outstanding. CWRU official pages [4], [5] do not uniquely establish the clock of each healthy recording.',10)
    replace_area(p,638,769,'V1 and the 17-feature chain run on the physical ESP32 and match the PC reference on the tested windows. The 20 December follow-up completed 236/236 clean windows, 40/40 through an external AP interruption and 60/60 alert-recovery windows with no resets (Appendix H).\n\n- Collect B, C and instructor reviews; retain the actual bench photo.\n- Profile and improve replay rate toward continuous operation.\n- Obtain independent healthy-clock evidence.\n- Build and measure V2-V5; freeze at G6 with all three members before a 3 HP final test.',9.6)
    # B9 References. Preserve original sources and augment verified publications.
    p=d[21];clear(p,53,352,542,760)
    replace_area(p,310,345,'The audits require original local inputs and device runs. Reproduce the follow-up with run_device_validation.py --mode physical-outage or --mode alert-recovery (Appendix H). No new ZIP is required for this report revision.',9)
    box(p,355,'16. References',386,20,bold=True)
    box(p,393,'Table 18. Sources (IEEE-style reference list)',411,10,bold=True)
    box(p,419,'[1] MCT 462 Progress 2 assignment, D1-D8, course material.\n[2] MCT462 Progress 1 Technical Report, supplied, secs. 2, 4, 6, 8.\n[3] Project repository: source, contracts, models and sanitized evidence.\n[4] Case Western Reserve University, Bearing Data Center, Normal Baseline Data, https://engineering.case.edu/bearingdatacenter/normal-baseline-data.\n[5] Case Western Reserve University, Bearing Data Center, Download a Data File, https://engineering.case.edu/bearingdatacenter/download-data-file.\n[6] W. A. Smith and R. B. Randall, "Rolling element bearing diagnostics using the Case Western Reserve University data: A benchmark study," Mechanical Systems and Signal Processing, vols. 64-65, pp. 100-131, Dec. 2015, doi: 10.1016/j.ymssp.2015.04.021.\n[7] R. David et al., "TensorFlow Lite Micro: Embedded Machine Learning for TinyML Systems," Proc. MLSys, 2021.\n[8] OASIS, MQTT Version 3.1.1, OASIS Standard, Oct. 2014.\n[9] Espressif Systems, ESP-IDF Programming Guide, https://docs.espressif.com/projects/esp-idf/ [verify exact version URL].\n[10] TensorFlow, TensorFlow Lite for Microcontrollers, https://www.tensorflow.org/lite/microcontrollers [verify current URL].\n[11] Case Western Reserve University, 12k Drive End Bearing Fault Data, https://engineering.case.edu/bearingdatacenter/12k-drive-end-bearing-fault-data.',760,9.1)
    # B1, caption and historical image integrity: screenshot replaced only if newly archived.
    p=d[31];box(p,718,'Historical screenshot retained verbatim; its title is superseded by this corrected caption. The outage was UART-commanded, not an unplugged access point.',763,9);replace_area(p,74,91,'Figure D7. S08 archived view: UART-commanded Wi-Fi outage: LWT and reconnect',9.5,bold=True)
    replace_area(d[25],112,157,'These screenshots reconstruct saved UART, build, flash and MQTT logs and evaluator output. They are archived views, not new measurements. The genuine S02 bench photograph and new live captures from 20 December appear in Appendix H.',9.5)
    p=d[3];replace_area(p,415,432,'Figure D7. S08 archived view: UART-commanded Wi-Fi outage: LWT and reconnect',8);box(p,416,'32',432,8,x=500,align=2)
    p=d[18];replace_area(p,670,733,'Historical device capture during the clean run (run 348d4f68-45c2-433e-8eb8-a15b1e5a8f5c). Healthy = 0 and alert ACTIVE reflect the replay order by class, not a shuffled sample or live sensor acquisition. Predictions only.',9.5)
    # Optional new, explicitly archived dashboard captures and chart regenerations.
    if (E/'resampling_revised.png').is_file():clear(d[9],53,340,542,366)
    for n,filename,rect in [(10,'resampling_revised.png',(55,95,540,640)),(13,'confusion_revised.png',(148,472,448,723)),
                             (19,'dashboard_archived_clean.png',(58,96,537,665)),
                             (20,'dashboard_archived_alert.png',(58,96,537,665))]:
        f=E/filename
        if f.is_file():
            p=d[n-1]; clear(p,*rect);p.insert_image(fitz.Rect(rect),filename=str(f),keep_proportion=True)
    if (E/'resampling_revised.png').is_file():
        box(d[9],653,'Before/after spectra use the declared 48 kHz healthy source assumption; synthetic 10 kHz alias rejection is shown separately within the figure.',700,10)
    if (E/'confusion_revised.png').is_file():
        replace_area(d[12],726,744,'Rows are true classes and columns are predictions.',9)
    # New appendix F with aggregate metadata only, no source or per-window labels.
    p=new_page(d,'Appendix F. Recording manifest')
    box(p,118,'CWRU public file IDs and approximate RPM from official tables [4], [11]. Source Hz * = working healthy assumption, not clock-confirmed. 3 HP rows are metadata-only; no final waveform reads.',163,10)
    f=E/'recording_manifest_revised.csv'
    if f.exists():
        rows=list(csv.reader(f.open(encoding='utf-8')))
        box(p,154,'Table F1. Recording manifest',172,9,bold=True);row_table(p,173,rows[0],rows[1:],[47,57,28,49,58,79,55,58,54],7.1,28)
    else:
        box(p,173,'Manifest metadata export pending; source manifest_summary.csv is unchanged.',215,10)
    box(d[2],733,'Appendix F. Recording manifest',752,9);box(d[2],733,'37',752,9,x=500,align=2)
    # Extra evidence is aggregate PC-only. Do not invent a result if absent.
    extra=E/'extra_experiments.json'
    if extra.exists():
        v=json.loads(extra.read_text(encoding='utf-8'));p=new_page(d,'Appendix G. Additional [PC] evidence')
        box(p,115,'Exploratory, not frozen; 0/1/2 HP only. Logistic matches V1 at 2 HP, so superiority is not established. Noise exposes limited robustness; K-of-N choices are not frozen. No industrial generalization or ESP32 timing claim.',164,9.5)
        y=178
        for k,(title,rows) in enumerate(v['tables'].items(),1):
            box(p,y,f'Table G{k}. '+title.replace('Frozen V1','Fixed V1'),y+20,11,bold=True);y+=21
            row_table(p,y,rows[0],[[str(v).replace('Frozen V1','Fixed V1') for v in row] for row in rows[1:]],[485/len(rows[0])]*len(rows[0]),8.4,24)
            y+=24*len(rows)+14
        box(d[2],752,'Appendix G. Additional [PC] evidence',773,9);box(d[2],752,'38',773,9,x=500,align=2)
    box(d[4],563,'Table F1. Recording manifest',579,8.8);box(d[4],563,'37',579,8.8,x=500,align=2)
    if extra.exists():
        box(d[4],583,'Tables G1-G4. Additional PC experiments',599,8.8);box(d[4],583,'38',599,8.8,x=500,align=2)
    if (E/'screenshots/20261220_manifest.json').is_file():
        h=evidence_appendix(d)
        box(d[2],770,'Appendix H. Live validation follow-up',789,8.8);box(d[2],770,str(h),789,8.8,x=500,align=2)
        for i,(label,page) in enumerate([('H1. Live clean validation',h),('H2-H3. Completed clean validation and class distribution',h+1),('H4-H5. External AP interruption and reconnect',h+2),('H6-H7. Outage completion and initial alert recovery',h+3),('H8-H9. Alert activation and clearance',h+4),('H10-H11. Completed recovery and physical hardware',h+5)]):
            y=505+i*22;box(d[3],y,'Figures '+label,y+18,8.8);box(d[3],y,str(page),y+18,8.8,x=500,align=2)
        box(d[4],605,'Tables H1-H2. Follow-up experiments and repeat clean timing',625,8.8);box(d[4],605,str(h),625,8.8,x=500,align=2)
    # Fix header logos while retaining original footer and every unaffected page.
    for p in list(d)[1:]:clear(p,50,15,545,69)
    for p in list(d)[1:]:
        logo(p,logos/'ainshams_foe.png',(55,18,155,58))
        logo(p,logos/'uel.png',(440,18,540,58))
    d.save(output,garbage=4,deflate=True)
    d.close()
    print('Rebuilt',output)


def build(output,baseline_only=False):
    if baseline_only:
        return build_historical(output, True)
    from build_progress2_report_layout import build_layout
    return build_layout(output)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--baseline-only',action='store_true')
    parser.add_argument('--output',type=Path,default=OUT)
    args=parser.parse_args();build(args.output,args.baseline_only)




