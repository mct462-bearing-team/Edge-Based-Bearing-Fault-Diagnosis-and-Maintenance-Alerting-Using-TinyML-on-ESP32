"""Structured Progress 2 report, using measured evidence and existing captures only."""
from pathlib import Path
import csv, hashlib, json, re
from xml.sax.saxutils import escape
from PIL import Image, ImageChops
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.utils import ImageReader
from reportlab.pdfgen import canvas
from reportlab.platypus import Paragraph, Table, TableStyle

ROOT=Path(__file__).resolve().parents[1]
E=ROOT/'docs/evidence/progress2'; S=E/'screenshots'; L=S/'20261220'
LOGOS=[ROOT/'pc/static/logos'/x for x in ('ainshams_foe.png','uel.png')]
MODEL='db673226aecdb2c50548f3afcf4f7f3721a091e9ce71c8138f46a1fba98d2c35'
ELF='e81f2051e6547f4c4df1c083acd40722e30749c8df399dbd49eec6fcb19f112c'
W,H=A4; M=44; CW=W-2*M
NAVY=colors.HexColor('#173653'); INK=colors.HexColor('#233746'); GREY=colors.HexColor('#506779'); GRID=colors.HexColor('#cfdae3'); PALE=colors.HexColor('#eef4f8')
def read(n): return json.loads((E/n).read_text(encoding='utf-8'))
def sha(p): return hashlib.sha256(p.read_bytes()).hexdigest()
def logo_pixels(path):
    # Remove only the blank padding, not any artwork, so visible logos
    # have equal height without changing original files or aspect ratio.
    with Image.open(path) as source:
        rgba=source.convert('RGBA')
        white=Image.new('RGBA',rgba.size,'white')
        white.alpha_composite(rgba)
        rgb=white.convert('RGB')
    box=ImageChops.difference(rgb,Image.new('RGB',rgb.size,'white')).convert('L').point(lambda v:255 if v>25 else 0).getbbox()
    if not box:raise ValueError(f'Blank logo: {path}')
    x0,y0,x1,y1=box
    return rgb.crop((max(0,x0-3),max(0,y0-3),min(rgb.width,x1+3),min(rgb.height,y1+3)))
def data(n):
    with (E/n).open(encoding='utf-8-sig',newline='') as f:return list(csv.reader(f))
def archived(n):
    s=(E/'capture_pages'/n).read_text(encoding='utf-8').split('<tbody>',1)[1].split('</tbody>',1)[0]
    return [re.findall(r'<td>(.*?)</td>',x) for x in re.findall(r'<tr>(.*?)</tr>',s)]
def st(size=10.5,bold=False,color=INK):return ParagraphStyle('text',fontName='Helvetica-Bold' if bold else 'Helvetica',fontSize=size,leading=size*1.20,textColor=color,splitLongWords=True)
class Layout:
    def __init__(self,out,index):
        self.c=canvas.Canvas(str(out),pagesize=A4,invariant=1,pageCompression=1);self.c.setTitle('MCT462 Progress 2 Technical Report');self.c.setAuthor('MCT462 team')
        self.n=0;self.index=index;self.entries={x:[] for x in ('toc','fig','tab')}
    def mark(self,k,s):self.entries[k].append((s,self.n))
    def start(self,title='',toc=False):
        if self.n:self.c.showPage()
        self.n+=1;self.y=H-77;self.title=title
        c=self.c;c.setStrokeColor(GRID);c.line(M,43,W-M,43);c.setFillColor(NAVY);c.setFont('Helvetica',8.5);c.drawString(M,26,'MCT 462 | Progress 2 Technical Report');c.drawRightString(W-M,26,f'Page {self.n}')
        if self.n>1:
            for i,logo in enumerate(LOGOS):
                im=logo_pixels(logo);w,h=im.size
                ht=35;wd=ht*w/h;c.drawImage(ImageReader(im),M if i==0 else W-M-wd,H-55,wd,ht)
            c.line(M,H-64,W-M,H-64)
        if title:self.head(title,1,toc)
    def check(self,h):
        if self.y-h<52:raise ValueError(f'Overflow page {self.n}: {self.title} (bottom {self.y-h:.1f})')
    def p(self,s,size=10.5,bold=False,color=INK,space=8):
        p=Paragraph(escape(str(s)).replace('\n','<br/>'),st(size,bold,color));_,h=p.wrap(CW,1000);self.check(h);p.drawOn(self.c,M,self.y-h);self.y-=h+space
    def head(self,s,level=2,toc=True):
        if toc:self.mark('toc',s)
        self.p(s,19 if level==1 else 13.1,True,NAVY,8)
    def bullet(self,s):self.p('•  '+s,10.2,space=5)
    def table(self,title,header,rows,widths=None,size=9.1,pad=5):
        if title:self.mark('tab',title);self.p(title,10.2,True,NAVY,4)
        widths=widths or [1/len(header)]*len(header)
        a=[[Paragraph(escape(str(x)),st(size,True,colors.white)) for x in header]]+[[Paragraph(escape(str(x)),st(size)) for x in row] for row in rows]
        t=Table(a,colWidths=[CW*x/sum(widths) for x in widths]);t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),NAVY),('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,PALE]),('VALIGN',(0,0),(-1,-1),'TOP'),('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6),('TOPPADDING',(0,0),(-1,-1),pad),('BOTTOMPADDING',(0,0),(-1,-1),pad),('GRID',(0,1),(-1,-1),.35,GRID)]))
        _,h=t.wrap(CW,1000);self.check(h);t.drawOn(self.c,M,self.y-h);self.y-=h+10
    def fig(self,title,path,maxh=450,crop=None):
        with Image.open(path) as im:
            im=im.convert('RGB');im=im.crop(crop) if crop else im;w,h=im.size;sc=min(CW/w,maxh/h);w*=sc;h*=sc;self.check(h+28);self.c.drawImage(ImageReader(im),M+(CW-w)/2,self.y-h,w,h)
        self.y-=h+5;self.mark('fig',title);self.p(title,10,True,NAVY,10)
    def list(self,k):
        for title,page in self.index.get(k,[]):
            self.check(15);c=self.c;sz=9.2;indent=9 if k=='toc' and re.match(r'^\d+\.\d+',title) else 0;x=M+indent;y=self.y-11;c.setFont('Helvetica',sz);c.setFillColor(INK);c.drawString(x,y,title);a=x+c.stringWidth(title,'Helvetica',sz)+6;b=W-M-c.stringWidth(str(page),'Helvetica',sz)-6
            if a>b:raise ValueError('Index entry too long: '+title)
            c.setFillColor(GREY)
            for i in range(int((b-a)/3.5)):c.circle(a+i*3.5,y+1,.42,stroke=0,fill=1)
            c.setFillColor(INK);c.drawRightString(W-M,y,str(page));self.y-=12.2
    def diagram(self):
        c=self.c;top=self.y;self.check(205)
        def box(x,y,w,h,s,fill):
            c.setFillColor(fill);c.setStrokeColor(GRID);c.roundRect(M+x,top-y-h,w,h,5,fill=1,stroke=1);p=Paragraph(s.replace('\n','<br/>'),st(9.9,True,NAVY));_,a=p.wrap(w-16,900);p.drawOn(c,M+x+8,top-y-(h+a)/2)
        def arrow(x,z,y):c.setStrokeColor(NAVY);c.line(M+x,top-y,M+z,top-y);c.line(M+z,top-y,M+z-5,top-y+3);c.line(M+z,top-y,M+z-5,top-y-3)
        box(0,0,137,53,'PC replay\nRaw samples + UUID',PALE);box(177,0,140,53,'Local MQTT broker\nAuthenticated Wi-Fi',PALE);box(357,0,CW-357,53,'ESP32\nPacket + queue + 17 features + NN',colors.HexColor('#e3f3e9'));arrow(137,177,27);arrow(317,357,27)
        box(0,72,137,53,'Collector\nPublic SQLite predictions',PALE);box(177,72,140,53,'Dashboard\nAlerts and counters',PALE);arrow(137,177,99);c.line(M+430,top-53,M+430,top-63);c.line(M+430,top-63,M+68,top-63);c.line(M+68,top-63,M+68,top-72)
        box(0,145,137,48,'Private truth map\nPC only',colors.HexColor('#fff0d1'));box(177,145,140,48,'Evaluator\nJoin neutral IDs',colors.HexColor('#fff0d1'));arrow(137,177,169);c.line(M+68,top-125,M+68,top-134);c.line(M+68,top-134,M+247,top-134);c.line(M+247,top-134,M+247,top-145)
        c.setFont('Helvetica',9);c.setFillColor(GREY);c.drawString(M+337,top-154,'Ground truth stays');c.drawString(M+337,top-166,'on the PC only.')
        self.y-=200;title='Figure 1. System architecture and trust boundary';self.mark('fig',title);self.p(title,10,True,NAVY)

def compose(out,index):
    r=Layout(out,index);pg=r.start;p=r.p;h=r.head;t=r.table;f=r.fig;b=r.bullet
    c13=read('historical_device_clean_20261213.json');c20=read('device_clean_summary.json');outage=read('device_physical-outage_summary.json');recovery=read('device_alert-recovery_summary.json');a=outage['external_outage_test'];rr=recovery['alert_recovery_test'];extra=list(read('extra_experiments.json')['tables'].values());noise=read('noise_10seeds.json')
    for v in (c13,c20,outage,recovery):assert v['model_sha256']==MODEL and v['firmware_elf_sha256']==ELF
    assert a['all_windows_ok'] and rr['passed'] and c13['matches_pc_baseline'] and c20['matches_pc_baseline']
    pg();r.mark('toc','Cover');c=r.c
    for i,logo in enumerate(LOGOS):
        im=logo_pixels(logo);w0,h0=im.size
        ht=82;wd=ht*w0/h0;c.drawImage(ImageReader(im),M+18 if i==0 else W-M-18-wd,H-166,wd,ht)
    def center(s,y,size,bold=False):
        c.setFillColor(NAVY if bold else INK);c.setFont('Helvetica-Bold' if bold else 'Helvetica',size);c.drawCentredString(W/2,H-y,s)
    for s,y,z,bo in [('Ain Shams University | Faculty of Engineering',200,13,True),('University of East London',219,13,True),('Department of Mechatronics Engineering',248,11,False),('MCT 462 - Selected Topics in Industrial Mechatronics',267,11,False),('Fall 2026',284,11,False),('Progress 2 Technical Report',358,26,True),('TinyML Bearing Fault Diagnosis',395,17,True),('and Maintenance Alerting on ESP32',418,17,True),('Submitted by',478,12,True),('Michael Hany Shawky | 23P0409',501,12,False),('Youssef Gerges Ayad | 23P0413',523,12,False),('Paula Adel Harby | 23P0405',545,12,False),('Submitted to: Dr. Mohamed Nabil',594,13,True),('Submitted: 20 December 2026',619,12,False)]:center(s,y,z,bo)
    c.setStrokeColor(GRID);c.line(M+25,H-307,W-M-25,H-307)
    pg('Team contribution record',True);p('Roles as allocated by the team.')
    t('Table 1. Team roles and delivered artifacts',['Member / ID','Role','Delivered artifacts'],[['Michael Hany Shawky / 23P0409','A - Data / ML','ml/prepare.py; ml/feature_reference.py; ml/normalization.py; ml/train_v1.py; models/V1'],['Youssef Gerges Ayad / 23P0413','C - IoT / testing','pc/replay.py; pc/evaluator.py; pc/collector.py; pc/dashboard.py'],['Paula Adel Harby / 23P0405','B - Firmware','firmware/main/features.cpp; model_runner.cpp; protocol.cpp; device evidence']],[32,17,51],9,6)
    h('Executive summary',1);p('A PC replays raw CWRU drive-end vibration windows over MQTT. The physical ESP32 computes 17 features and classifies four conditions; labels stay with the private PC evaluator. The 20 December follow-up verifies clean repeat, real external Wi-Fi outage recovery and alert clearance. Replay throughput is not continuous acquisition; 3 HP remains sealed.')
    t(None,['Measured key result','Value'],[['[ESP32] 2 HP clean (13 / 20 Dec)','Both 236 / 0 / 0 OK / rejected / missing; accuracy and macro-F1 1.0000'],['[ESP32] Parity','17/17 features; 20/20 classes agree'],['Repeat feature median / p95','55.344 / 60.669 ms'],['Repeat inference median / p95','1.177 / 2.853 ms'],['Clean achieved replay rate (13 / 20 Dec)','1.018 / 1.097 windows/s; 5 requested'],['V1 raw / gzip','6,788 / 5,350 bytes'],['External outage','40/40 OK; resumed seq 6'],['Alert recovery','60/60 OK; activate after 3, clear after 5'],['[PC] Held-out 0 HP load','Accuracy 0.9272; macro-F1 0.8846']],[48,52],9.1,6)
    pg('Table of Contents',True);r.list('toc')
    pg('List of Figures',True);r.list('fig')
    pg('List of Tables',True);r.list('tab')
    pg('Abbreviations',True);t(None,['Term','Meaning'],[('CRC','Cyclic redundancy check'),('CWRU','Case Western Reserve University'),('DE','Drive end (accelerometer position)'),('ELF / SHA-256','Firmware executable / exact-byte fingerprint'),('FFT / PSD','Fast Fourier transform / power spectral density'),('FIR','Finite impulse response'),('FP32 / float32','32-bit floating-point numbers'),('G0 / G6','Project gates: contract definition / freeze before final test'),('HP','Horsepower (load 0 to 3)'),('K-of-N','Trigger when K of the last N predictions are faulty'),('LWT','Last Will and Testament: broker offline message'),('MQTT / QoS','Publish/subscribe messaging / delivery quality level'),('NN','Neural network'),('p95','95th percentile'),('Parity','Agreement between PC and device values for same input'),('RMS','Root mean square'),('SNR','Signal-to-noise ratio'),('SQLite','Local relational database engine'),('TFLite / TFLM','TensorFlow Lite model format / TensorFlow Lite Micro'),('TinyML','Machine learning on constrained embedded systems'),('TLS','Transport Layer Security'),('UART / NVS','Serial link / non-volatile storage'),('UUIDv4','Random ID with no class or file information'),('z-score','Feature standardized using training mean and standard deviation')],[24,76],9.2,5)
    pg('1. Introduction',True);h('1.1 Problem and objectives');p('The objective is to classify four bearing conditions (healthy, inner race, outer race, ball) on a low-cost microcontroller and raise a maintenance alert, fully offline. Ground truth stays on the PC; split recordings before windowing; fit normalization on training only; transmit raw windows; measure size and timing.')
    h('1.2 Scope and requirement status');t('Table 2. Progress 2 requirement status',['Deliverable','Implemented and verified','Section'],[['D1 Data pipeline','Source hash, channel and count checks; FIR conversion; recording split','3'],['D2 Features','17 formulas in Python and C++; training-only normalization','4'],['D3 V1 FP32','Training curves, 2 HP metrics, TFLite and C array','5'],['D4 Parity and timing','20 raw-window parity; clean 13/20 Dec repeats and timings','8.2-8.5'],['D5 Payload and replay','v2 CRC, UUIDs, injection and outage recovery','6, 9'],['D6 Firmware','ESP-IDF, TFLite Micro, bounded parser, counters, LWT','6'],['D7 Evaluator','Unique ID join; missing, rejected and duplicate accounting','7, 8'],['D8 Dashboard and alert','Prediction-only dashboard; repeat, outage, alert recovery','9.2, 10']],[30,58,12],9.1,6)
    h('1.3 Relation to Progress 1');p('Progress 1 established ESP32-D0WD-V3 rev. 3.1, 160 MHz, 4 MiB flash, 303,320 B free heap, ESP-IDF v6.1 and sampling-rate diagnostics. Healthy 48 kHz remains a working assumption; R05 and R12 remain unresolved. Progress 2 adds FIR conversion, recording-level split, V1 export and edge replay. Original manifest and golden feature fixtures are unchanged.')
    pg('2. System architecture',True);p('Only raw samples and neutral identifiers cross the edge boundary. Labels join predictions in the PC evaluator after replay; the public dashboard database contains predictions only. The PC and broker use loopback and the ESP32 communicates via Wi-Fi.')
    r.diagram();t('Table 3. Measured device configuration',['Item','Value'],[['Board identity','esp32-e08cfe5df634'],['Chip','ESP32-D0WD-V3, revision 3.1, 2 cores'],['CPU clock','160 MHz'],['Flash','4,194,304 bytes (4 MiB)'],['ESP-IDF','v6.1'],['TFLite Micro tensor arena','32,768 bytes'],['Model SHA-256',MODEL],['Firmware ELF SHA-256',ELF]],[34,66],9,5);p('UART identity and build evidence: Appendix D. Artifact hashes: Appendix G.',9.6)
    pg('2. System architecture (bench evidence)');f('Figure 2. ESP32 and laptop on the physical bench',L/'S02_physical_setup_cropped.webp',310);p('Existing team photograph (20 Dec), cropped to the laptop and USB-powered board. The completed dashboard is visible. This is replay-based validation, not a live accelerometer measurement.',9.8)
    h('3. Data and preprocessing',1);p('Drive-end only: source hash, vector shape and sample count are checked on 12 non-final files. The 2 HP healthy file uses X099_DE_time, avoiding the extra X098 channel. Recordings are assigned to splits before windowing.')
    t('Table 4. Recordings and windows by split',['Class','Train (0/1 HP)','Validation (2 HP)','Final (3 HP), plan only'],[['Healthy','2 rec / 88','1 rec / 59','1 rec / 59'],['Inner race','2 rec / 118','1 rec / 59','1 rec / 60'],['Outer race','2 rec / 118','1 rec / 59','1 rec / 59'],['Ball','2 rec / 118','1 rec / 59','1 rec / 59'],['Total','8 rec / 442','4 rec / 236','4 rec / 237']],[20,25,25,30],9,4);p('Final counts use previously recorded dimensions; final waveform reads: 0. Recording manifest: Appendix E.',9.5)
    pg('3. Data and preprocessing (FIR conversion)');p("Team decision P2-ACCEPT-20261214: healthy 0/1/2 HP is assumed 48 kHz and converted to nominal 12 kHz using Kaiser FIR polyphase 4:1 decimation. Fault data use 12 kHz; diameter 0.007 inch; outer race at 6 o'clock. See Appendix E and [4]-[6], [11].")
    f('Figure 3. [PC] Healthy 0 HP spectrum before and after FIR decimation',E/'resampling_revised.png',500);p('Before/after spectra use the declared 48 kHz healthy assumption. The synthetic 10 kHz rejection test separately shows the would-be 2 kHz alias; 6 kHz is the output Nyquist frequency.')
    pg('3. Data and preprocessing (class examples)');p('Prepared 0 HP signals demonstrate the four classes; these are not independent test results.')
    f('Figure 4. [PC] Four classes at 0 HP: time signals and spectra',E/'four_class_prepared.png',565);p('Rows: 0 Healthy, 1 Inner race, 2 Outer race, 3 Ball. Shared axis limits; magnitude / N differs from the unnormalized Hann power used by model features.',10)
    pg('4. Features and normalization',True);p('Input: 2048 float32 samples at nominal 12 kHz, output: 17 float32 values. Spectral features use a symmetric Hann window and unnormalized 2048-point FFT over bins 1-1024 (DC excluded, Nyquist included). Power is Re² + Im²; entropy is divided by log(1024). Bands: below 1 kHz, 1-3 kHz and 3-6 kHz.')
    names=['mean','std','rms','absolute_peak','peak_to_peak','skewness','excess_kurtosis','crest_factor','shape_factor','impulse_factor','spectral_centroid_hz','spectral_spread_hz','spectral_entropy','dominant_frequency_hz','low_band_power','mid_band_power','high_band_power'];units=['source acceleration unit']*5+['dimensionless']*5+['Hz','Hz','dimensionless','Hz']+['source acceleration unit squared; unnormalized FFT power sum']*3
    t('Table 5. The 17 features',['#','Feature','Unit'],[[i+1,n,u] for i,(n,u) in enumerate(zip(names,units))],[9,40,51],9,4)
    p('Standardization: z = (x - mean) / std. Population mean/std use 442 training windows only; std floored at 1e-6 then cast to float32. Same norm_constants.h constants on PC and firmware; no validation refit or clipping.')
    p('Numeric precision: ESP32 time-domain moments, sums and power accumulation use double. FFT butterflies, Hann and twiddle arrays use float32 (constant-input analytic spectrum uses double). Final 17 values are cast to float32; z-score normalization and TFLite Micro inference are FP32.')
    pg('5. V1 model training and export',True);p('[PC] Network: 17 -> Dense(32, ReLU) -> Dense(16, ReLU) -> Dense(4, softmax), 1,172 parameters. Seed 462; Adam at 0.001, batch 32, 160 epochs; class weights n/(4 × class count). Best 2 HP macro-F1 selects checkpoint; ties broken by validation cross-entropy (epoch 160).')
    t('Table 6. [PC] Validation and export results',['Metric','Value'],[['Validation windows','236'],['Accuracy / macro-F1','1.0000 / 1.0000'],['Keras / TFLite class agreement','236 / 236'],['Largest probability difference','5.59e-09'],['Raw TFLite size','6,788 bytes'],['Gzip size','5,350 bytes']],[55,45],9.8,7)
    t('Table 7. [PC] Per-class validation metrics',['Class','Precision','Recall','F1','Support'],[[n,'1.0000','1.0000','1.0000','59'] for n in ['Healthy','Inner race','Outer race','Ball']],[28,18,18,18,18],9.5,6)
    h('Model-selection note',toc=False);p('Validation reached 100% at epoch 5. The selected checkpoint used the same 2 HP validation macro-F1 and validation loss, so these are not untouched test results. Only one recording per class is represented. This V1 is fixed for Progress 2, not frozen for the G6 final test. Section 11 compares logistic regression and held-out load generalization.')
    pg('5. V1 model training and export (plots)');f('Figure 5. [PC] Training and 2 HP validation curves',E/'training_curves.png',265);f('Figure 6. [PC] V1 FP32 confusion matrix on 2 HP validation',E/'confusion_revised.png',305);p('Rows are true classes; columns are predictions. Each class has 59 validation windows.',9.8)
    pg('6. Firmware and MQTT protocol v2',True);p('ESP-IDF C++ computes features with fixed normalization constants and TensorFlow Lite Micro FP32 inference [7], [9], [10]. A queue separates MQTT callbacks from inference. UART commands run raw-window parity and store network credentials in NVS. No labels or expected classes are compiled into the device.')
    h('6.1 Window packet');p('Each message is 8,256 bytes: 64-byte header plus 2048 float32LE samples (8192 bytes). v2 adds scale and uses distinct topics so a v1 parser rejects it.',10)
    t('Table 8. Protocol v2 header',['Offset','Field','Value'],[['0-3','Magic','MCT2'],['4, 5','Version, flags','2, 0'],['6-7','Header bytes','64'],['8-23','Run ID','UUIDv4'],['24-39','Window ID','UUIDv4'],['40-43','Sequence','Zero-based u32'],['44-45','Sample count','2048'],['46, 47','Format, reserved','1 (float32LE), 0'],['48-51','Sampling rate','12000 Hz'],['52-55','Payload bytes','8192'],['56-59','CRC-32/ISO-HDLC','All bytes except this field'],['60-63','Scale','1.0; other values rejected'],['64-8255','Samples','Raw drive-end amplitude']],[18,33,49],8.8,3)
    h('6.2 Topics, run control and recovery');p('Topics under mct462/v2/: control, ack, window, receipt, result, health and status; MQTT 3.1.1 QoS 1 [8]. Only status is retained, with offline LWT. START includes run ID, variant, model hash and expected count; END follows a 5 s drain.',9.8)
    b('Four sends maximum (one plus three retries); wait 2 s for matching result. Exact duplicates return cached result without another inference; future sequence numbers are rejected.')
    b('SKIP advances past terminal failure. Each rejected arrival is counted once as incomplete, corrupted or out of order.')
    p('Double arithmetic is a plausible contributor to latency; isolated profiling is not established.',9.5)
    pg('7. Evaluation methodology and evidence types',True);p('The evaluator matches unique run/window IDs to the separate PC truth map. Accuracy counts correct matched unique OK predictions; coverage is OK / expected windows. Macro-F1 averages four class F1 values (zero division = 0). Host evidence does not replace actual device evidence.')
    t('Table 9. Evidence types',['Type','What it shows','What it does not show'],[['[PC] Host experiment','Real MQTT loopback, Python features, exact TFLite model','ESP32 timing, memory or Wi-Fi behavior'],['[ESP32] Real measurement','UART parity and authenticated MQTT on one board','Continuous acquisition or field performance'],['Archived view','Saved genuine measurement/log reconstruction','A live session or a new test']],[25,40,35],9.5,7)
    h('8. Results',1);h('8.1 PC host replay');p('The host receives the same raw packets, computes features and runs the same model. The answer key remains with the separate evaluator.')
    t('Table 10. [PC] Host replay outcomes',['Run','Expected','OK / rejected / missing','Accuracy on OK','Coverage'],[['Clean validation','236','236 / 0 / 0','1.0000','1.00'],['Fault injection','20','17 / 2 / 1','1.0000','0.85'],['Alert sequence','118','118 / 0 / 0','1.0000','1.00']],[27,14,25,19,15],9.2,7)
    pg('8. Results (real ESP32 validation)');h('8.2 ESP32 clean validation');p('13 December and independent 20 December repeat: same board, V1 model and firmware. Both clean confusion matrices equal the PC result (Figure 6), 59 per class, 25% each. Duplicate result events are not scored twice.')
    runs=(c13,c20)
    t('Table 11. [ESP32] Clean validation: original and repeat',['Metric','13 Dec 2026','20 Dec 2026'],[['Expected windows',*[v['expected_windows'] for v in runs]],['OK / rejected / missing',*[f"{v['statuses']['OK']} / {v['statuses']['REJECTED']} / {v['statuses']['MISSING']}" for v in runs]],['Accuracy / macro-F1','1.0000 / 1.0000','1.0000 / 1.0000'],['Coverage','1.00','1.00'],['Duplicate result events',*[v['duplicate_results'] for v in runs]],['Elapsed (s)',*[f"{v['elapsed_s']:.1f}" for v in runs]],['Requested / achieved (windows/s)',*[f"5 / {v['achieved_windows_per_second']:.3f}" for v in runs]],['Feature median / p95 (ms)',*[f"{v['feature_time_us']['median']/1000:.3f} / {v['feature_time_us']['p95']/1000:.3f}" for v in runs]],['Inference median / p95 (ms)',*[f"{v['inference_time_us']['median']/1000:.3f} / {v['inference_time_us']['p95']/1000:.3f}" for v in runs]],['PC send-to-result median / p95 (ms)',*[f"{v['end_to_end_ms']['median']:.0f} / {v['end_to_end_ms']['p95']:.0f}" for v in runs]],['Low-water heap (B)',*[f"{v['device_counters']['low_water_heap']:,}" for v in runs]]],[46,27,27],9.5,6)
    p('Timing n = 236 per run. Fault and alert results are in Sections 9 and 10. Dashboard collector rate of 1.12 windows/s uses a different interval than the achieved repeat replay rate of 1.097 windows/s.')
    h('8.3 PC-to-device parity');p('Twenty shuffled raw validation windows were processed after ten warm-up windows. All 20/20 classes agree. All 17 features satisfy |device - PC| <= max(1e-5, 0.01 × |PC|); largest nonzero relative error 1.56e-05%. Errors and neutral measurements appear in Appendices A/B.')
    pg('8. Results (timing and throughput)');h('8.4 Timing and throughput')
    t('Table 12. [ESP32] Clean-run timing, n = 236 per run',['Stage (ms)','13 Dec median / p95','20 Dec median / p95'],[['Feature extraction','55.544 / 62.031','55.344 / 60.669'],['Inference','1.180 / 1.945','1.177 / 2.853'],['PC send to result','1164 / 1422','1109 / 1375']],[42,29,29],9.5,5)
    p('A 2048-sample window spans 0.171 s at 12 kHz; about 5.86 windows/s is needed for gap-free processing. Historical compute-only capacity = 1/(0.055544 + 0.001180) = 17.63 windows/s; feature+inference duty cycle about 33%. Stop-and-wait transport limits measured throughput (1.018 and 1.097 windows/s at requested 5). End-to-end timings show a shorter ~200-500 ms cluster and a larger ~1.1-1.3 s cluster; logs do not isolate the root cause.')
    f('Figure 7. [ESP32] Historical clean timing distributions (13 Dec)',E/'device_timing.png',360);p('Compute time, end-to-end latency and transport throughput are distinct. No continuous acquisition claim; pipelined replay is future work.',10)
    pg('8. Results (size and memory)');h('8.5 Size and memory')
    t('Table 13. [ESP32] Model, firmware and memory sizes',['Quantity','Measured value'],[['Raw TFLite model','6,788 bytes'],['Gzip of the model','5,350 bytes'],['Deployed diagnostic application','1,243,936 bytes'],['Bootloader / partition table','26,176 / 3,072 bytes'],['Flash code / flash data','740,414 / 393,532 bytes'],['Static DRAM used / region','164,123 / 180,736 bytes (90.81%)'],['Static IRAM used / region','91,755 / 131,072 bytes (70.0%)'],['Tensor arena','32,768 bytes'],['Free heap at UART board capture','100,024 bytes'],['Heap low-water, clean (13 Dec)','24,900 bytes'],['Heap low-water, repeat (20 Dec)','25,348 bytes'],['Heap low-water, alert (13 Dec)','19,832 bytes'],['Heap low-water, external outage (20 Dec)','19,476 bytes']],[61,39],9.6,6)
    p('The diagnostic app includes runtime, Wi-Fi/MQTT, buffers and diagnostic raw-window assets, which explain reduced heap versus Progress 1 (303,320 B). DRAM 90.81% and outage low-water heap 19,476 B are memory risks. Production build size remains to be measured. Appendix D preserves build and flash excerpts; Appendix G lists hashes.')
    pg('9. Fault handling and recovery',True);h('9.1 Injected faults');p('Historical fault run injected corruption, incomplete packets, skipped and future sequences, a duplicate and an outage. The older device outage was UART-commanded, not an external hotspot interruption.')
    t('Table 14. Fault accounting, 20 expected windows',['Observation','[PC] host','[ESP32] device'],[['OK / rejected / missing','17 / 2 / 1','17 / 2 / 1'],['Incomplete / corrupted / out-of-order rejects','1 / 1 / 1','1 / 1 / 1'],['Duplicate result events','1','2'],['Counter missing_final','3','3'],['Queue drops','n/a','0'],['Status sequence','online -> offline -> online','online -> offline -> online']],[49,25.5,25.5],9,5)
    p('Device accuracy on OK = 1.0000, coverage = 0.85, fixed four-class macro-F1 = 0.25. missing_final = 3 counts all unaccepted windows (including two rejected); the future reject is an extra arrival. Clean seq 147 repeated after 2 s timeout (first result 2.422 s). Fault seq 4 was intentionally duplicated; seq 11 retried at 2.000 s and returned at 2.641 s. Duplicates were not scored twice.',9.6)
    h('9.2 Real external Wi-Fi outage');p('20 Dec: the operator disabled and restored a dedicated 2.4 GHz Windows Mobile Hotspot while ESP32 stayed USB-powered. PC broker/dashboard stayed available via loopback. Appendix F.2 shows the original captures.',9.8)
    t('Table 14a. [ESP32] External hotspot interruption',['Measure','Value'],[['OK / rejected / missing; duplicates','40 / 0 / 0; 0'],['Before / after; resume sequence',f"{a['before_outage_ok']} / {a['after_reconnect_ok']}; seq {a['resume_seq']}"],['Prompt to broker offline event (actual switch time not logged)',f"{a['prompt_to_offline_s']:.2f} s"],['Broker offline to online (includes restoration)',f"{a['offline_to_online_observed_s']:.2f} s"],['Identity','New LWT then online; same board/model']],[65,35],9.2,4)
    p('Paused replay resumed at seq 6; no buffered in-flight or continuous acquisition claim. One class only: accuracy 1.0000; fixed four-class macro-F1 0.25.',9.5)
    pg('10. Dashboard and maintenance alert',True);h('10.1 Dashboard design');p('Offline prediction-only dashboard uses public SQLite read-only: status, latest class and model score, history, class counts, alert state, stage timings, counters and collector throughput. End-to-end latency and truth labels stay with the evaluator. Model score is not calibrated probability of correctness. Replay is ordered by class, not shuffled.')
    f('Figure 8. [ESP32] Live clean repeat: Online, 16 accepted',L/'S12_clean_online.webp',235);f('Figure 9. [ESP32] Completed clean repeat: 236 accepted',L/'S16_clean_completed.webp',235);p('Existing 20 Dec captures; completed means retained results, not ongoing acquisition.',9.8)
    pg('10. Dashboard and maintenance alert (recovery views)');p('Existing dashboard captures show the return to Healthy and the completed 60-window run. Alerts are computed from real device predictions by the collector, not from private labels.')
    f('Figure 10. [ESP32] Recovery: Healthy, CLEAR after fifth healthy',L/'S25_recovery_clear.webp',280);f('Figure 11. [ESP32] Completed recovery: 40 Healthy, 20 Outer race',L/'S26_recovery_completed.webp',280);p('Completed run, final CLEAR. See Appendix F.3 for the initial Healthy and ACTIVE stages.',9.8)
    pg('10. Dashboard and maintenance alert (rule and test)');h('10.2 Alert rule');p('Trigger when 3 of last 5 valid predictions are faulty; clear after 5 consecutive healthy predictions. Missing, rejected and duplicate results never count as healthy. The rule is not optimized or frozen.')
    h('10.3 Healthy-to-outer-race experiment');t('Table 15. Alert experiment, healthy then outer race',['Measure','[PC] host','[ESP32] device'],[['Healthy / fault windows','59 / 59','59 / 59'],['OK / rejected / missing','118 / 0 / 0','118 / 0 / 0'],['Accuracy on OK / coverage','1.0000 / 1.00','1.0000 / 1.00'],['False alert transitions / windows','0 / 0','0 / 0'],['Missed alert','No','No'],['Detection delay (windows)','3','3'],['Observed delay (s)','0.140','2.844']],[50,25,25],9.4,4)
    p('Device fixed four-class macro-F1 = 0.50; only two bearing classes occur.',9.4,space=4)
    f('Figure 12. [ESP32] Historical healthy-to-fault alert timeline',E/'device_alert_timeline.png',185)
    h('10.4 Alert recovery');p('20 Dec: 20 Healthy -> 20 Outer race -> 20 Healthy; zero boundary resets, 60/60 OK and zero initial false alerts. Activate seq 22 (2.625 s from first fault send); clear seq 44 (5.578 s from first recovery healthy send). Signal-time delay = 3 × 0.171 s ~ 0.51 s, distinct from wall-clock replay delay. Fixed four-class macro-F1 = 0.50, because two classes are absent; all predictions correct. Appendix F.3 contains live evidence.',10)
    pg('11. Additional PC experiments',True);p('[PC] Exploratory nonfinal experiments using 0/1/2 HP only. These do not show industrial generalization or ESP32 timing and are not frozen.')
    h('11.1 Leave-one-load-out');t('Table 15a. [PC] Exploratory V1-shaped NN: leave one load out',extra[0][0],extra[0][1:],size=10,pad=7)
    p('Each held-out load is excluded from fitting, including normalization. The exploratory network uses the V1 shape, not the fixed deployed model. Held-out 0 HP accuracy 0.9272 and macro-F1 0.8846 demonstrate a generalization limitation. Load-related distribution shift or fewer healthy training windows are possible hypotheses, not proven causes.')
    h('11.2 Logistic baseline');t('Table 15b. [PC] Logistic baseline: train 0/1 HP, evaluate 2 HP',extra[1][0],[[str(x).replace('Frozen V1','Fixed V1') for x in row] for row in extra[1][1:]],[50,25,25],10,7)
    p('Logistic matches V1 on this correlated validation set; superiority is not established. Final 3 HP evaluation must wait for the G6 freeze.')
    pg('11. Additional PC experiments (noise and alert study)');h('11.3 Noise robustness');p('SNR (signal-to-noise ratio) = 10 log10(Psignal/Pnoise), in dB. Additive white Gaussian noise is applied to each prepared 12 kHz raw time-domain window before features, scaled per window to the target SNR. Fixed V1 and normalization remain unchanged. Original seed 462 values are retained.')
    assert noise['model_sha256']==MODEL and noise['windows']==236 and len(noise['seeds'])==10 and noise['final_waveform_reads']==0
    rows=[]
    for snr,n,acc,mf in extra[2][1:]:
        if snr=='Clean':rows.append([snr,n,acc,mf,'1.0000 (clean)','1.0000 (clean)'])
        else:
            v=noise['results'][str(snr)];assert f"{v['per_seed'][0]['accuracy']:.4f}"==acc and f"{v['per_seed'][0]['macro_f1']:.4f}"==mf
            rows.append([snr,n,acc,mf,f"{v['accuracy_mean']:.4f} ± {v['accuracy_sample_std']:.4f}",f"{v['macro_f1_mean']:.4f} ± {v['macro_f1_sample_std']:.4f}"])
    t('Table 15c. [PC] Gaussian noise: original seed and ten-seed repeat',['SNR (dB)','n','462 acc.','462 F1','Acc. mean ± SD','F1 mean ± SD'],rows,[13,9,15,15,24,24],8.7,6)
    p('Seeds 462-471; sample standard deviation (ddof=1) across seed-level metrics. The drop at 10 and 0 dB indicates limited robustness on these windows, not real sensor-noise performance.',9.7)
    h('11.4 K-of-N study');t('Table 15d. [PC] Stored healthy-to-fault predictions, not frozen',extra[3][0],extra[3][1:],[25,25,26,24],9.5,5);p('Zero false-alert windows for all tested rules in this ordered sequence; broader false-alert performance is not established.',9.8)
    pg('12. Limitations',True)
    for s in ['Healthy sampling rate is assumed; independent clock proof is absent.', "Validation has one 2 HP recording per class; 0.007-inch faults, outer race at 6 o'clock; correlated windows; no industrial generalization.", 'Held-out 0 HP accuracy 0.9272 and macro-F1 0.8846 limit cross-load generalization.', 'Repeat achieved 1.097 windows/s at 5 requested; no continuous 12 kHz acquisition.', 'Static DRAM 90.81%; outage low-water heap 19,476 B.', 'MQTT authenticated, not TLS encrypted; dashboard has no authentication (loopback only).', 'One board, replayed data; no live sensor. External outage paused replay before resuming.', 'One bench photograph is provided.']:b(s)
    h('13. Acceptance record',1);t('Table 16. Progress 2 acceptance record',['Item','Recorded disposition'],[['Decision / authority','Team decision P2-ACCEPT-20261214 (14 December 2026)'],['Healthy preprocessing','Accepted assumption: 48 kHz -> anti-alias FIR 4:1 -> 12 kHz'],['Acquisition-clock confirmation','Not asserted; confirmed_fs_hz stays empty'],['Protocol and replay','Working v2 with START / SKIP / END'],['Feature parity','abs(device - PC) <= max(1e-5, 0.01 × abs(PC))'],['Institutional/instructor signatures','not part of this submission'],['Final 3 HP / G6','Sealed; no freeze or final-test access granted']],[38,62],9.4,6)
    p('The acceptance records the working Progress 2 policy only. Independent healthy-clock evidence remains unavailable; final testing is not authorized.',9.8)
    pg('14. Conclusion and future work',True);p('V1 and the 17-feature chain run on the physical ESP32 and match the PC reference on tested windows. The 20 December follow-up completed 236/236 clean, 40/40 external-outage and 60/60 alert-recovery windows, without boundary resets during recovery.')
    for s in ['Obtain independent healthy-clock evidence.','Profile and test pipelined replay toward continuous operation.','Measure production build size separately from diagnostic application.','Build and measure V2-V5 on the same device/configuration.','Complete G6 freeze before the final 3 HP test.']:b(s)
    h('15. Reproduction',1);p('From repository root, use Python 3.11 and requirements-progress2.txt.')
    t('Table 17. What can be reproduced, and what it needs',['Command','Needs'],[['python tools/build_progress2_report.py','Public checkout and report evidence'],['python tools/package_progress2.py','Public checkout and allowlists'],['python -m pytest -q','Public checkout'],['python tools/check_bootstrap.py','Git checkout'],['python tools/reproduce.py --rebuild','Private 0/1/2 HP source files and manifest'],['python tools/progress2_noise_10seeds.py','Prepared 2 HP dataset and fixed V1 only'],['python tools/audit_device_evidence.py','Original local device logs under runs/'],['tools/flash_and_measure.ps1; tools/run_all_device_checks.py','Physical board and local Wi-Fi']],[61,39],9.2,5)
    p('Repeat the follow-up with python tools/run_device_validation.py --mode physical-outage or --mode alert-recovery and the connected device. See Appendix F.',9.6)
    pg('16. References',True)
    for ref in ['[1] MCT 462 Progress 2 assignment, D1-D8, course material.','[2] MCT462 Progress 1 Technical Report, supplied, secs. 2, 4, 6, 8.','[3] Project repository: source, contracts, models and sanitized evidence. https://github.com/mct462-bearing-team/Edge-Based-Bearing-Fault-Diagnosis-and-Maintenance-Alerting-Using-TinyML-on-ESP32.','[4] Case Western Reserve University, Bearing Data Center, Normal Baseline Data. https://engineering.case.edu/bearingdatacenter/normal-baseline-data.','[5] Case Western Reserve University, Bearing Data Center, Download a Data File. https://engineering.case.edu/bearingdatacenter/download-data-file.','[6] W. A. Smith and R. B. Randall, “Rolling element bearing diagnostics using the Case Western Reserve University data: A benchmark study,” Mechanical Systems and Signal Processing, vols. 64-65, pp. 100-131, Dec. 2015, doi: 10.1016/j.ymssp.2015.04.021.','[7] R. David et al., “TensorFlow Lite Micro: Embedded Machine Learning for TinyML Systems,” Proc. MLSys, 2021.','[8] OASIS, MQTT Version 3.1.1, OASIS Standard, Oct. 2014.','[9] Espressif Systems, ESP-IDF Programming Guide v6.1, ESP32. https://docs.espressif.com/projects/esp-idf/en/v6.1/esp32/. Accessed Dec. 20, 2026.','[10] Espressif Systems, esp-tflite-micro v1.4.1, ESP Component Registry. https://components.espressif.com/components/espressif/esp-tflite-micro/versions/1.4.1/examples. Accessed Dec. 20, 2026.','[11] Case Western Reserve University, Bearing Data Center, 12k Drive End Bearing Fault Data. https://engineering.case.edu/bearingdatacenter/12k-drive-end-bearing-fault-data.']:p(ref,10.7,space=14)
    pg('Appendix A. Per-feature parity',True);p('[ESP32] Twenty neutral raw validation windows; all features passed the accepted 1% relative tolerance with 1e-5 absolute floor near zero.')
    rows=data('esp32_parity.csv');t('Table A1. [ESP32] Maximum PC-device error per feature, 20 windows',['Feature','Max absolute error','Max relative error (%)','Pass'],[[v[1],f'{float(v[2]):.7g}',f'{float(v[3]):.6g}','Yes' if v[5]=='True' else 'No'] for v in rows[1:]],[40,25,25,10],9.2,5)
    pg('Appendix B. Twenty neutral-window measurements',True);p('[ESP32] Values from the hash-checked archived S04b capture. No true class is listed.')
    t('Table B1. [ESP32] Device class index and stage times by window UUID',['Window UUID','Class index','Feature (µs)','Inference (µs)'],archived('S04b.html'),[57,13,15,15],8.9,5);p('Class index: 0 Healthy, 1 Inner race, 2 Outer race, 3 Ball.',10)
    pg('Appendix C. Message samples',True);t('Table C1. [ESP32] Ten observed input headers, clean run',['Seq','Window UUID','Bytes','CRC (wire hex)'],archived('S05.html'),[10,57,13,20],9.2,6)
    p('Topic mct462/v2/window; run 348d4f68-45c2-433e-8eb8-a15b1e5a8f5c. All have 2048 samples, 12000 Hz and scale 1.0, with no class, recording or split fields. Firmware verifies CRC over complete packets.')
    p('Observed fault-run status messages (hashes shortened):',10,True,NAVY)
    for on in (True,False,True):
        event=dict(online=on,execution='esp32',device_id='esp32-e08cfe5df634')
        if on:event.update(firmware_sha=ELF[:16]+'…',model_sha=MODEL[:16]+'…')
        p(json.dumps(event,ensure_ascii=False),9.4,color=GREY)
    pg('Appendix D. Evidence captures',True);p('Archived views reconstructed from saved genuine UART, build and flash evidence; no new live terminal session or new measurement. Cropped measurement areas omit obsolete administrative footer text.')
    f('Figure D1. S01 archived view: serial identity and run boundaries',S/'S01_archive_view.jpg',380,crop=(20,20,980,562));p('Captured 13 Dec 2026, 23:06:48 UTC. Original image SHA-256: '+sha(S/'S01_archive_view.jpg'),9.1,color=GREY)
    pg('Appendix D. Evidence captures (build and flash)');f('Figure D2. S11 archived view: verified build, size and flash',S/'S11_archive_view.jpg',615,crop=(20,20,980,1110));p('Captured 13 Dec 2026, 23:10:35 UTC. Original image SHA-256: '+sha(S/'S11_archive_view.jpg'),9.1,color=GREY)
    pg('Appendix E. Recording manifest',True);p('CWRU public file IDs and approximate RPM from official tables [4], [11]. Source Hz * = healthy working assumption, not clock-confirmed. 3 HP rows are metadata-only; no final waveform reads.')
    rows=data('recording_manifest_revised.csv');rows[0][4]='Fault diameter (in)';rows[0][5]='Fault location';t('Table E1. Recording manifest',rows[0],rows[1:],[9,13,6,11,15,14,11,12,9],8.5,6)
    pg('Appendix F. Live validation follow-up, 20 Dec',True);h('F.1 Clean repeat');p('[ESP32] Same physical board, V1 and firmware as earlier experiments. All source windows are 2 HP validation; no final waveform reads. See Table 11 for clean comparison and Figures 8/9 for the live/completed views.')
    t('Table F1. [ESP32] Follow-up experiments',['Experiment','OK / rejected / missing','Accuracy','Result'],[['Clean (four classes)','236 / 0 / 0','100%','59 per class'],['External hotspot toggle','40 / 0 / 0','100%','6 + 34; same run'],['Alert recovery','60 / 0 / 0','100%','CLEAR -> ACTIVE -> CLEAR']],[30,27,15,28],9.3,6)
    f('Figure F1. [ESP32] Clean distribution: 59 each (25%)',L/'S17_clean_distribution.webp',245);p('Dashboard shows device timing; end-to-end latency is available to the private PC evaluator. Run '+c20['run_id']+' | board '+c20['board_id']+'.',9.6,color=GREY)
    pg('Appendix F. Live validation follow-up (outage)');h('F.2 External Wi-Fi outage');p('[ESP32] Dedicated hotspot disabled then restored; board stayed USB-powered. LWT then same board/model online. Resume seq 6; all 40 windows accepted. Operator prompt to broker offline event: 13.25 s (actual switching time not separately measured); offline to online: 28.94 s including operator restoration. Run '+outage['run_id']+'.',9.6)
    f('Figure F2. [ESP32] Offline: six unique predictions retained',L/'S20_outage_offline.webp',171);f('Figure F3. [ESP32] Online after reconnection: same run',L/'S21_outage_reconnected.webp',171);f('Figure F4. [ESP32] Completed outage: 40/40 accepted',L/'S22_outage_completed.webp',171)
    pg('Appendix F. Live validation follow-up (alert recovery)');h('F.3 Alert recovery');p('[ESP32] 20 Healthy, 20 Outer race, 20 Healthy. Actual collector history: activate seq 22 (2.625 s); clear seq 44 (5.578 s); 60/60 OK, zero initial false alerts and zero reset boundaries. Return-to-Healthy and completion in Figures 10/11. Run '+recovery['run_id']+'.',9.8)
    f('Figure F5. [ESP32] First phase: Healthy and CLEAR',L/'S23_recovery_healthy.webp',252);f('Figure F6. [ESP32] Outer race: ACTIVE after three predictions',L/'S24_recovery_active.webp',252)
    pg('Appendix G. Artifact register',True);p('Full SHA-256 values identify the exact measured artifacts. Firmware build artifacts remain local and are not tracked; hashes below come from the build record.')
    paths=['ml/feature_reference.py','pc/protocol.py','firmware/main/features.cpp','firmware/main/protocol.cpp','firmware/main/model_runner.cpp','models/V1/model.tflite','models/common/normalization_v1.json','docs/decisions/PROGRESS2_REQUESTER_ACCEPTANCE.json']
    vals=[[n,sha(ROOT/n)] for n in paths]+[[x['path']+' (not tracked)',x['sha256']] for x in read('firmware_build.json')['artifacts'][:2]]
    t('Table G1. Artifact hashes',['Artifact','SHA-256'],vals,[40,60],8.2,7)
    p('The fixed model SHA begins db673226 and the ELF SHA begins e81f2051. Report generation and additional PC experiments do not replace them.',10)
    r.c.save();return r.entries

def build_layout(output):
    for logo in LOGOS:
        if not logo.is_file():raise FileNotFoundError(f'Original logo required: {logo.relative_to(ROOT)}')
    if sha(ROOT/'models/V1/model.tflite')!=MODEL:raise ValueError('Fixed model hash changed')
    output=Path(output);output.parent.mkdir(parents=True,exist_ok=True)
    first=output.with_name(output.stem+'.index-pass.pdf')
    try:
        index=compose(first,{})
        second=compose(output,index)
        if index!=second:raise ValueError('Index pagination changed')
    finally:
        if first.exists():first.unlink()
    print('Rebuilt',output)
