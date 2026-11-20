"""Build Progress 1 evidence, including restricted per-recording rate diagnostics.

Run with the project venv from the repository root. All data-derived outputs
are local/ignored except sanitized deliverables. No model accesses final data.
"""
import csv
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
import numpy as np
from scipy.io import loadmat, whosmat
os.environ.setdefault('MPLCONFIGDIR', str(Path(tempfile.gettempdir()) / 'mct462-mpl-cache'))
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_JUSTIFY
from reportlab.platypus import SimpleDocTemplate, Paragraph, Table, TableStyle, Spacer, Image, PageBreak

from ml.inventory_mat import validate_manifest, coverage_gaps
from ml.sampling_rate import candidate_evidence

OUT = ROOT / "output/milestone1"
LOCAL = ROOT / "data/processed/milestone1"
PUBLISH = ROOT / "deliverables/milestone1"
N, HOP, ASSUMED_FS = 2048, 2048, 12000
CLASSES = ["Healthy", "Inner race", "Outer race", "Ball"]
TEAM = [("Michael Hany Shawky", "23P0409", "A", "Data and machine learning"),
        ("Paula Adel Harby", "23P0405", "B", "ESP32 firmware"),
        ("youssef Gerges Ayad", "23P0413", "C", "IoT integration and testing")]
FEATURES = [
    ("Mean", "Time", "Detect an offset from zero and document sensor bias."),
    ("Population standard deviation", "Time", "Summarize vibration variation around the mean."),
    ("RMS", "Time", "Summarize overall vibration level."),
    ("Absolute peak", "Time", "Capture the largest shock amplitude."),
    ("Peak to peak", "Time", "Capture the full amplitude excursion."),
    ("Skewness", "Time", "Describe positive and negative amplitude asymmetry."),
    ("Excess kurtosis", "Time", "Describe unusually impulsive amplitude distributions."),
    ("Crest factor", "Time", "Compare the largest peak with overall RMS level."),
    ("Shape factor", "Time", "Describe waveform shape relative to mean absolute level."),
    ("Impulse factor", "Time", "Compare the largest peak with mean absolute level."),
    ("Spectral centroid", "Frequency", "Locate the center of spectral power."),
    ("Spectral spread", "Frequency", "Describe the bandwidth around that center."),
    ("Spectral entropy", "Frequency", "Describe power concentration versus spectral dispersion."),
    ("Dominant frequency", "Frequency", "Locate the strongest spectral component."),
    ("Power below 1 kHz", "Frequency", "Track the low-frequency contribution."),
    ("Power from 1 to 3 kHz", "Frequency", "Track the middle-frequency contribution."),
    ("Power from 3 to 6 kHz", "Frequency", "Track higher-frequency resonant content.")]


def inspect_metadata(rows):
    """All-recording metadata inspection is permitted; no final sample reads."""
    result = []
    for index, r in enumerate(rows, 1):
        path = (ROOT / "data/raw" / r["file_name"]).resolve()
        if not path.is_relative_to((ROOT / "data/raw").resolve()):
            raise ValueError("Unsafe manifest path")
        if hashlib.sha256(path.read_bytes()).hexdigest() != r["source_sha256"]:
            raise ValueError("Source hash mismatch")
        meta = whosmat(path)
        matches = [shape for name, shape, _ in meta if name == r["channel_key"]]
        if len(matches) != 1:
            raise ValueError("Explicit DE channel missing")
        size = int(np.prod(matches[0]))
        # A sample count alone cannot establish seconds or sampling frequency.
        evidence = "No explicit Fs or timestamps identified in variable metadata; D3 unresolved"
        row = dict(r, report_id=f'R{index:02d}', sample_count=str(size), confirmed_fs_hz="", fs_evidence=evidence,
                   fs_status="unconfirmed", assumed_fs_hz=str(ASSUMED_FS),
                   window_length=str(N), hop=str(HOP), raw_window_count=str(window_count(size)),
                   window_count_status="conditional on no resampling", variable_metadata=meta)
        result.append(row)
    return result


def sampling_audit(rows):
    """D3 only: no feature extraction, classifier, model selection or test metrics."""
    own_rpm = {}
    for r in rows:
        key = r['channel_key'].replace('_DE_time', 'RPM')
        obj = loadmat(ROOT/'data/raw'/r['file_name'], variable_names=[key])
        if key in obj:
            rpm = float(np.asarray(obj[key]).item())
            if np.isfinite(rpm) and rpm > 0: own_rpm[r['report_id']] = rpm
    for r in rows:
        key = r['channel_key']
        obj = loadmat(ROOT/'data/raw'/r['file_name'], variable_names=[key])
        if r['report_id'] in own_rpm:
            rpm = own_rpm[r['report_id']]
            rpm_source = 'RPM scalar in this MAT recording'
        else:
            # Speed reference comes from data, not a copied sampling-rate table.
            peers = [own_rpm[p['report_id']] for p in rows if p['hp'] == r['hp'] and p['report_id'] in own_rpm]
            if not peers: raise ValueError('No independent RPM reference at this load')
            rpm = float(np.median(peers))
            rpm_source = 'Median RPM of same-load recordings; not an own-recording speed measurement'
        result = candidate_evidence(obj[key].reshape(-1), rpm)
        r['rate_audit'] = result
        r['rpm_reference'] = str(rpm)
        r['rpm_evidence'] = rpm_source
        r['fs_status'] = result['status']
        r['confirmed_fs_hz'] = str(result['supported_fs_hz'] or '')
        if result['status'] == 'signal_supported':
            r['fs_evidence'] = f"RPM-anchored harmonic consistency supports only {result['supported_fs_hz']} Hz among 12000/48000; >=6/8 harmonics at >=10 dB in each of 3 blocks. Conditional on shaft-harmonic interpretation, not timestamps. {rpm_source}."
        elif result['status'] == 'ambiguous':
            r['fs_evidence'] = f"Both 12000 and 48000 Hz pass the harmonic consistency rule; fourfold harmonic ambiguity. No unique confirmation. {rpm_source}."
        else:
            r['fs_evidence'] = f"Neither candidate passes the harmonic rule; no unique confirmation. {rpm_source}."
    # Record a machine-readable audit with no filenames or raw waveforms.
    evidence = [{'report_id':r['report_id'], 'source_sha256':r['source_sha256'], 'rpm_evidence':r['rpm_evidence'], **r['rate_audit']} for r in rows]
    (OUT/'sampling_rate_evidence.json').write_text(json.dumps(evidence,indent=2),encoding='utf-8')
    return rows


def window_count(samples, n=N, hop=HOP):
    if samples < 0 or n <= 0 or hop <= 0:
        raise ValueError("Invalid window-count arguments")
    return 0 if samples < n else 1 + (samples - n) // hop


def export_records(rows):
    fields = [k for k in rows[0] if k not in ("variable_metadata", "rate_audit")]
    for target in [OUT / "manifest_milestone1.csv", LOCAL / "manifest_milestone1.csv"]:
        with target.open("w", newline="", encoding="utf-8-sig") as f:
            w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
            w.writeheader(); w.writerows(rows)
    fields2 = ["class", "split", "recordings", "raw_windows", "status"]
    with (OUT / "split_counts.csv").open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.DictWriter(f, fieldnames=fields2); w.writeheader()
        for cls in range(4):
            for split in ["train", "validation", "final"]:
                group = [r for r in rows if int(r["class_index"]) == cls and r["split"] == split]
                w.writerow(dict(zip(fields2, [CLASSES[cls], split, len(group), sum(int(r["raw_window_count"]) for r in group), "conditional on no resampling"])))
    (LOCAL / "inspection.json").write_text(json.dumps(rows, indent=2), encoding="utf-8")
    safe_fields = ['report_id','hp','class_index','split','sample_count','confirmed_fs_hz','fs_status','fs_evidence','rpm_reference','rpm_evidence','assumed_fs_hz','window_length','hop','raw_window_count','window_count_status']
    with (PUBLISH/'manifest_summary.csv').open('w',newline='',encoding='utf-8-sig') as stream:
        writer=csv.DictWriter(stream,fieldnames=safe_fields,extrasaction='ignore')
        writer.writeheader(); writer.writerows(rows)


def signal_figures(rows):
    selected = [next(r for r in rows if r["hp"] == "0" and int(r["class_index"]) == c) for c in range(4)]
    signals, specs, stats = [], [], []
    for r in selected:
        assert r["split"] == "train"
        x = np.asarray(loadmat(ROOT / "data/raw" / r["file_name"], variable_names=[r["channel_key"]])[r["channel_key"]]).reshape(-1)[:N]
        if len(x) != N or not np.isfinite(x).all(): raise ValueError("Invalid training window")
        signals.append(x)
        # One-sided rectangular-window magnitude, coherent amplitude scaling.
        mag = np.abs(np.fft.rfft(x)) / N; mag[1:-1] *= 2
        specs.append(mag)
        stats.append({"class": CLASSES[int(r["class_index"])], "rms": float(np.sqrt(np.mean(x*x))), "peak": float(np.max(np.abs(x)))})
    fig, axes = plt.subplots(4, 2, figsize=(10.2, 9.5), constrained_layout=True)
    ymax = max(np.max(np.abs(x)) for x in signals) * 1.08
    specmax = max(np.max(x) for x in specs) * 1.08
    for i, (x, mag) in enumerate(zip(signals, specs)):
        axes[i, 0].plot(np.arange(N) / ASSUMED_FS * 1000, x, lw=.55, color="#155e75")
        axes[i, 0].set(xlim=(0, N / ASSUMED_FS * 1000), ylim=(-ymax, ymax), title=CLASSES[i] + " at 0 HP", xlabel="Time (ms), assumed 12 kHz", ylabel="Amplitude (source units)")
        axes[i, 1].plot(np.fft.rfftfreq(N, 1 / ASSUMED_FS) / 1000, mag, lw=.65, color="#92400e")
        axes[i, 1].set(xlim=(0, 6), ylim=(0, specmax), title="Same 2048 samples", xlabel="Frequency (kHz), assumed rate", ylabel="One-sided magnitude")
        for ax in axes[i]: ax.grid(alpha=.2); ax.tick_params(labelsize=8)
    fig.suptitle("Four-class signal inspection at 0 HP - 12 kHz working scale", fontsize=12)
    fig.savefig(OUT / "signal_inspection.png", dpi=180); plt.close(fig)
    return stats


def sampling_figure(rows):
    from scipy.signal import periodogram
    fig,axes=plt.subplots(2,2,figsize=(10.2,5.8),constrained_layout=True)
    for j,cls in enumerate([0,1]):
        r=next(r for r in rows if r['hp']=='0' and int(r['class_index'])==cls)
        obj=loadmat(ROOT/'data/raw'/r['file_name'],variable_names=[r['channel_key']])
        x=obj[r['channel_key']].reshape(-1)
        f,power=periodogram(x,fs=1,window='hann',nfft=1<<int(np.ceil(np.log2(len(x)))))
        axes[0,j].plot(f,10*np.log10(np.maximum(power,1e-30)),color='#155e75',lw=.65)
        for fs,color,style in [(12000,'#92400e','--'),(48000,'#7e22ce',':')]:
            for h in range(1,9):
                target=h*float(r['rpm_reference'])/60/fs
                axes[0,j].axvline(target,color=color,ls=style,lw=.6,label=str(fs)+' Hz hypothesis' if h==1 else None)
        axes[0,j].set(xlim=(0,.022),xlabel='Normalized frequency (cycles/sample)',ylabel='PSD (dB, relative source units)',title=CLASSES[cls]+' at 0 HP - '+r['report_id'])
        axes[0,j].legend(fontsize=7)
        for c,color,offset in zip(r['rate_audit']['candidates'],['#92400e','#7e22ce'],[-.17,.17]):
            values=np.array([b['harmonic_prominence_db'] for b in c['blocks']])
            axes[1,j].bar(np.arange(1,9)+offset,values.mean(axis=0),width=.32,color=color,label=str(c['candidate_fs_hz'])+' Hz')
        axes[1,j].axhline(10,color='#334155',ls='--',label='10 dB threshold')
        axes[1,j].set(xlabel='Candidate shaft harmonic order',ylabel='Mean prominence (dB)',xticks=np.arange(1,9),title='Three-block check: '+r['fs_status'].replace('_',' '))
        axes[1,j].legend(fontsize=7)
    fig.savefig(OUT/'sampling_rate_evidence.png',dpi=180); plt.close(fig)


def system_diagram():
    fig, ax = plt.subplots(figsize=(10.6, 5.4)); ax.set(xlim=(0, 12), ylim=(0, 7)); ax.axis("off")
    def box(x, y, w, h, text, color="#e0f2fe"):
        ax.add_patch(FancyBboxPatch((x,y), w,h, boxstyle="round,pad=0.05", facecolor=color, edgecolor="#334155"))
        ax.text(x+w/2,y+h/2,text,ha="center",va="center",fontsize=9)
    def arrow(a,b,text,dx=0,dy=0):
        ax.annotate("",xy=b,xytext=a,arrowprops=dict(arrowstyle="->",color="#334155",lw=1.3))
        ax.text((a[0]+b[0])/2+dx,(a[1]+b[1])/2+dy,text,fontsize=8,ha="center",va="center",bbox=dict(facecolor="white",edgecolor="none",pad=1))
    box(.2,3.7,2.1,1.3,"PC replay\nRaw windows\nNeutral UUID\nand sequence")
    box(4.1,3.7,2.2,1.3,"PC MQTT broker\nLocal network only")
    box(8.2,3.4,3.4,2,"ESP32 edge node\nValidate length ID and CRC\nExtract 17 features\nNormalize using train constants\nClassify locally")
    box(4.1,.4,2.2,1.4,"PC evaluation\nPrivate truth map\nMatch UUID to label\nCalculate metrics", "#fef3c7")
    box(8.2,.4,3.4,1.4,"PC dashboard and alerts\nPredictions history counters\nOnline state timings and alert")
    arrow((2.3,4.35),(4.1,4.35),"Raw samples + UUID\nNo truth labels",dy=.5)
    arrow((6.3,4.7),(8.2,4.7),"Raw payload",dy=.35)
    arrow((8.2,3.8),(6.3,3.8),"ID class confidence\nfeature and inference times",dy=-.48)
    arrow((5.2,3.7),(5.2,1.8),"Predictions and IDs",dx=-1.05)
    arrow((6.3,1.1),(8.2,1.1),"Metrics and\nalert state",dy=.45)
    ax.text(.3,2.4,"Ground truth stays inside\nthe PC evaluation boundary.\nNo truth labels in MQTT.",fontsize=9,color="#92400e")
    ax.text(.2,6.4,"D6 proposed architecture - offline PC and one ESP32",fontsize=13,weight="bold")
    fig.savefig(OUT / "system_block_diagram.png",dpi=190,bbox_inches="tight"); plt.close(fig)


def build_report(rows, stats):
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle("BodyJ", parent=styles["BodyText"], fontName="Helvetica", fontSize=10, leading=14, alignment=TA_JUSTIFY, spaceAfter=8))
    styles.add(ParagraphStyle("SmallCell", parent=styles["BodyText"], fontSize=8, leading=10))
    story = []
    def p(text): story.append(Paragraph(text,styles["BodyJ"]))
    def h(text): story.append(Paragraph(text,styles["Heading1"]))
    def sub(text): story.append(Paragraph(text,styles["Heading2"]))
    def table(data,widths=None):
        cells = [[Paragraph(str(c), styles["SmallCell"]) for c in row] for row in data]
        t=Table(cells,colWidths=widths,repeatRows=1,hAlign="LEFT")
        t.setStyle(TableStyle([("BACKGROUND",(0,0),(-1,0),colors.HexColor("#e2e8f0")),("VALIGN",(0,0),(-1,-1),"TOP"),("LINEBELOW",(0,0),(-1,0),.6,colors.HexColor("#64748b")),("LINEBELOW",(0,1),(-1,-1),.25,colors.HexColor("#cbd5e1")),("LEFTPADDING",(0,0),(-1,-1),6),("RIGHTPADDING",(0,0),(-1,-1),6),("TOPPADDING",(0,0),(-1,-1),5),("BOTTOMPADDING",(0,0),(-1,-1),5)]))
        story.append(t); story.append(Spacer(1,10))
    def image(name,w,ht): story.append(Image(str(OUT/name),width=w,height=ht))
    def page(): story.append(PageBreak())

    story.append(Paragraph("MCT462 Progress 1 Technical Report",styles["Title"]))
    p("Ain Shams University | Mechatronics Engineering | Fall 2026<br/>Bearing fault diagnosis and maintenance alerting using TinyML on ESP32<br/>Prepared 20 November 2026")
    p("This report documents the selected recordings, sampling-rate consistency analysis, signal inspection, recording-level split and proposed offline edge system. Sixteen source files cover the four bearing conditions and four loads. The sampling analysis distinguishes a supported candidate rate from a non-unique result; assumptions are stated in D3. No classifier was trained, evaluated or tuned on final-test data.")
    h("D1 Team and board identification")
    table([["Name","Student ID","Role","Responsibility"]]+list(TEAM),[145,65,35,255])
    p("Declared hardware: ESP32-WROOM-32 development board, 38 pins, CH340 USB-to-serial bridge; build target esp32. CH340 identifies the USB bridge, not the ESP32 processor. The exact chip model and operating parameters require the physical check.")
    table([["Physical board check","Measurement record"],["Chip model / CPU frequency (MHz)","To be populated from the connected board"],["Flash size / free heap (bytes)","To be populated from the connected board"],["Serial Monitor screenshot","Insert the actual 115200-baud capture here"],["Board identification","Keep this one board for all project measurements; use an agreed physical team label"]],[190,310])
    p("The diagnostic sketch is firmware/board_check/board_check.ino. Select the appropriate classic ESP32 target, upload using a data-capable USB cable, open Serial Monitor at 115200 baud and reset the board. Insert the measured values and real screenshot in this section. The source is prepared; compilation and hardware execution are performed with the connected board. CH340 is not an ESP32 model identifier.")
    sub("Contents and figures")
    p("Page 2: D2 recording subset. Pages 3-4: D3 method and results. Page 5: D4 signal inspection. Page 6: D5 split counts. Pages 7-8: D6 architecture and feature proposal.<br/>Figure 1: RPM-anchored sampling evidence (p3). Figure 2: Four-class time and frequency plots (p5). Figure 3: Proposed system architecture (p7).")
    page(); h("D2 Recording subset and manifest")
    p("We selected the official CWRU normal baseline and 12k drive-end fault collections. Four conditions are represented at each load from 0 to 3 HP. Each fault class uses a 0.007-inch fault at every load. Outer-race recordings use the 6 o'clock position consistently. This controlled subset meets D2's minimum of one size per fault class; claims will be limited to this subset.")
    table([["Recording","Class","HP","Split","DE samples"]]+[[r['report_id'],CLASSES[int(r['class_index'])],r['hp'],r['split'],f"{int(r['sample_count']):,}"] for r in rows],[65,105,30,130,170])
    p("The local manifest includes source URLs, SHA-256 hashes, load, fault size and location, selected DE variable, sample count, split and sampling evidence fields. Raw inputs and private manifests are excluded from Git. One baseline MAT container also includes an earlier recording's DE variable; only the manifest-selected variable is used, preventing accidental duplication. Source hashes are distinct across the selected files.")
    p("Only the explicitly selected DE variable is used. Source filenames and original variable identifiers remain in the private local manifest; the shared manifest uses R01-R16 identifiers and the sampling audit retains file hashes for traceability. Final-test access is limited to the sampling diagnostics and dimensions required by Progress 1. It produces no classifier predictions, feature selection, threshold tuning or accuracy results.")
    page(); h("D3 Sampling frequency evidence")
    p("We calculate a normalized-frequency periodogram directly from each DE signal. For a candidate rate Fs and an independent speed reference, predicted shaft harmonics occur at h(RPM/60)/Fs cycles per sample, h=1,...,8. Candidates are 12,000 and 48,000 Hz, the acquisition-rate alternatives identified in the project context; neither is assigned from the recording filename. Three disjoint blocks are checked. Each uses a Hann periodogram; zero padding only interpolates the spectrum and does not increase physical resolution.")
    p("A harmonic is supported when its peak is at least 10 dB above the local median PSD outside the peak guard band. A candidate passes if at least six of eight harmonics are supported in every block. Peak search half-width is max(2/L, 1.2% of target frequency), background radius is 0.4 shaft orders, and the guard is max(4/L, 4% of target frequency), where L is the block length. Exactly one passing candidate is recorded as signal-supported; two passing candidates are reported as ambiguous.")
    image("sampling_rate_evidence.png",500,285)
    p("<b>Figure 1.</b> Actual signal spectra in cycles/sample and three-block harmonic prominence for healthy and inner-race recordings at 0 HP. Healthy data support both rate hypotheses; the inner-race data support 12 kHz alone under the shaft-harmonic model. The 10 dB threshold is shown.")
    page(); h("D3 Per recording evidence and interpretation")
    table([["Record","RPM reference","12k support","48k support","Rate evidence result"]]+[[r['report_id'],r['rpm_reference']+(' *' if 'Median' in r['rpm_evidence'] else ''),str(r['rate_audit']['candidates'][0]['min_supported_harmonics'])+'/8',str(r['rate_audit']['candidates'][1]['min_supported_harmonics'])+'/8','12,000 Hz supported' if r['fs_status']=='signal_supported' else '12k / 48k ambiguous'] for r in rows],[50,100,80,80,190])
    p("Support columns are the minimum number of passing harmonics across all three blocks. An asterisk marks a same-load median RPM reference: those two healthy recordings have no own-recording RPM scalar. The reference is calculated from RPM values stored in other recordings at the same load, and is not an independently measured speed for those two files.")
    p("<b>Result.</b> The twelve faulty recordings support 12 kHz alone within this candidate set and harmonic model. All four healthy recordings pass both hypotheses. At 48 kHz, a fourfold harmonic family can also align with the 12 kHz hypothesis; selecting the higher score would hide this non-uniqueness. Therefore confirmed_fs_hz contains 12000 for signal-supported rows with the conditional method in fs_evidence, and is blank for ambiguous rows. This is signal-based consistency evidence, not a direct clock or timestamp measurement.")
    p("<b>Method limits.</b> A unique physical sample rate cannot be guaranteed from unlabeled amplitudes alone. This method assumes a shaft-synchronous spectral family and the stated candidate set. Healthy-recording timing metadata or an instructor-accepted independent time reference is needed to disambiguate those four files. This limitation is retained in the report rather than filled with an invented rate.")
    p("The shared manifest_summary.csv includes confirmed_fs_hz, fs_evidence, RPM provenance, status and sample counts for every recording. Detailed block-level results are in sampling_rate_evidence.json. If a source is established as 48 kHz, apply anti-alias filtering and 4:1 decimation before windowing and regenerate the corresponding counts. No rate conversion is applied on the basis of an ambiguous outcome.")
    page(); h("D4 Signal inspection")
    image("signal_inspection.png",500,465)
    p("<b>Figure 2.</b> First 2,048 raw DE samples at 0 HP and the one-sided magnitude spectra of those same windows. Common limits are used across the four time plots and across the four spectra. The working scale is 12 kHz; for healthy data it is a hypothesis, not a D3-confirmed physical axis. Magnitudes use a rectangular FFT divided by N and double interior positive-frequency bins.")
    ranked=sorted(stats,key=lambda r:r['rms'],reverse=True)
    p(f"RMS in source units is healthy {stats[0]['rms']:.4f}, inner-race {stats[1]['rms']:.4f}, outer-race {stats[2]['rms']:.4f} and ball {stats[3]['rms']:.4f}. {ranked[0]['class']} has the largest RMS in these windows. The outer-race example shows repeated impacts; the spectra differ in power concentration and relative peak strength. These observations describe selected windows, with the healthy frequency scale subject to D3's ambiguity.")
    page(); h("D5 Split plan and window counts")
    p("Assign each recording before windowing: 0/1 HP training, 2 HP validation, 3 HP final test. Window length N=2,048 and hop H=2,048 samples; windows do not overlap or cross recording boundaries. Drop each recording's incomplete tail. For L samples, count=0 if L&lt;N; otherwise 1+floor((L-N)/H).")
    p("<b>Conditional raw counts.</b> These counts use stored sample dimensions and assume that no resampling is needed. They are not final 12 kHz post-preparation counts until D3 is resolved.")
    summary=[["Class","Training rec / windows","Validation rec / windows","Final rec / windows"]]
    for cls in range(4):
        line=[CLASSES[cls]]
        for split in ['train','validation','final']:
            g=[r for r in rows if int(r['class_index'])==cls and r['split']==split]
            line.append(f"{len(g)} / {sum(int(r['raw_window_count']) for r in g):,}")
        summary.append(line)
    summary.append(["Total"]+[f"{sum(r['split']==s for r in rows)} / {sum(int(r['raw_window_count']) for r in rows if r['split']==s):,}" for s in ['train','validation','final']])
    table(summary,[85,140,140,135])
    table([["Class","HP","Raw samples","Raw windows","Dropped tail"]]+[[CLASSES[int(r['class_index'])],r['hp'],r['sample_count'],r['raw_window_count'],str(int(r['sample_count'])%N)] for r in rows],[95,30,125,125,125])
    p("Recording counts are balanced across classes, but raw window counts are not because recording lengths differ. After rate confirmation and preprocessing, we plan to compute class weights from training data only and report macro F1 and per-class recall; validation and final distributions will remain unchanged. Adjacent windows are correlated and are not independent recordings.")
    page(); h("D6 Proposed system")
    image("system_block_diagram.png",500,260)
    p("<b>Figure 3.</b> Planned offline architecture. MQTT carries raw windows to ESP32 and prediction messages back. No ground-truth label, recording filename or load/split code is encoded in topics or runtime UUIDs. The evaluator keeps the private truth map and matches predictions by neutral identifier.")
    p("The PC prepares the dataset once, including justified resampling if required, then sends raw 2,048-sample float32 windows. ESP32 checks identifier, length and integrity, extracts features, applies training-only normalization constants and runs the compact model. Replies include numeric class, confidence, window identifier, feature-extraction time and inference time separately.")
    p("The dashboard will show online status, predictions, history, per-class counts, counters, throughput and maintenance alerts. A rule based on recent predictions will be selected using validation data to control false alarms and delay. Disconnection detection, reconnection and explicit counters for malformed, duplicate, missing and out-of-order windows belong to later implementation and are not claimed as working here.")
    p("At the nominal 12 kHz rate, 2,048 samples span 170.67 ms and give FFT spacing of 5.859375 Hz. This is a manageable starting point for edge memory and feature calculation. These physical interpretations depend on rate confirmation. Baseline hop is 2,048; changing the window or hop later requires updating the manifest and comparisons.")
    p("Later comparisons will use V1 FP32, V2 50% pruning, V3 80% pruning, V4 full INT8 and V5 selected pruning plus INT8 on one board/configuration. Training uses only 0/1 HP; choices use 2 HP. Classifier evaluation on 3 HP remains sealed until code and models are frozen; the current D3 diagnostic does not perform model selection. This is a proposal, not model-performance evidence.")
    page(); h("D6 Initial feature list and reproducibility")
    table([["Feature","Domain","Reason for inclusion"]]+FEATURES,[145,65,290])
    p("The feature order and equations are in contracts/features_v1.md. The frequency reference uses a symmetric Hann window, an unnormalized real FFT and power with DC excluded and Nyquist included; zero guards prevent non-finite ratios. D4 deliberately shows a magnitude spectrum for inspection, not the unnormalized feature power. The feature proposal awaits B/C agreement before implementation is frozen.")
    sub("Completion and reproduction")
    p("Michael owns data preparation and machine learning; Paula owns ESP32 firmware and the physical board diagnostic; youssef owns IoT integration and testing. This is the supplied ownership allocation. The project evidence contains source inventory checks, sampling-rate analysis, four-class figures, counts and architecture; personal contributions beyond that allocation must be verified by the members. D1 physical readings and screenshot are entered after connecting the designated board.")
    p("Reproduce with the project environment: python tools/build_milestone1.py, followed by python tools/verify_milestone1.py. Sampling diagnostics use only the selected DE signal and RPM scalar; plots use four training windows. No model or final accuracy calculation is performed. Install pinned report dependencies from requirements-milestone1.txt. Raw data and complete source manifests remain local; sanitized report artifacts are published in deliverables/milestone1.")
    p("Sources: Progress 1.pdf (D1-D6); MCT462_Project_Description.pdf (system requirements and integrity constraints). Dataset provenance: <link href='https://engineering.case.edu/bearingdatacenter/12k-drive-end-bearing-fault-data'>CWRU 12k drive-end fault table</link> and <link href='https://engineering.case.edu/bearingdatacenter/normal-baseline-data'>normal baseline table</link>. Diagnostic API: <link href='https://github.com/espressif/arduino-esp32/blob/master/cores/esp32/Esp.h'>Espressif Arduino-ESP32 Esp.h</link>. Website rates identify the candidate acquisition modes; they are not substituted for D3 signal evidence.")
    def footer(canvas,doc):
        canvas.saveState(); canvas.setFont('Helvetica',8); canvas.setFillColor(colors.HexColor('#64748b'))
        canvas.drawString(42,23,'MCT462 Progress 1 | Bearing condition monitoring | 20 November 2026')
        canvas.drawRightString(553,23,str(doc.page)); canvas.restoreState()
    SimpleDocTemplate(str(OUT/'MCT462_Progress1_Report.pdf'),pagesize=(595.28,841.89),rightMargin=47,leftMargin=47,topMargin=36,bottomMargin=40,title='MCT462 Progress 1 Technical Report',author='MCT462 project team',invariant=1).build(story,onFirstPage=footer,onLaterPages=footer)


def main():
    OUT.mkdir(parents=True, exist_ok=True); LOCAL.mkdir(parents=True, exist_ok=True); PUBLISH.mkdir(parents=True,exist_ok=True)
    rows = validate_manifest(ROOT / 'data/recordings.csv')
    if coverage_gaps(rows): raise ValueError('Class/load coverage is incomplete')
    rows = inspect_metadata(rows)
    rows = sampling_audit(rows)
    export_records(rows)
    stats=signal_figures(rows); sampling_figure(rows); system_diagram(); build_report(rows,stats)
    import shutil
    for name in ['MCT462_Progress1_Report.pdf','signal_inspection.png','sampling_rate_evidence.png','system_block_diagram.png','split_counts.csv','sampling_rate_evidence.json']:
        shutil.copy2(OUT/name,PUBLISH/name)
    # Canonical LF bytes keep published checksums valid after Git checkout.
    for name in ['manifest_summary.csv','split_counts.csv','sampling_rate_evidence.json']:
        path=PUBLISH/name
        path.write_text(path.read_text(encoding='utf-8-sig'),encoding='utf-8',newline='\n')
    for name in ['board_check.ino','INSTRUCTIONS.txt']:
        shutil.copy2(ROOT/'firmware/board_check'/name,OUT/name)
    package_files = ['MCT462_Progress1_Report.pdf','signal_inspection.png','sampling_rate_evidence.png','system_block_diagram.png','split_counts.csv','sampling_rate_evidence.json','manifest_summary.csv']
    checksums = '\n'.join(hashlib.sha256((PUBLISH/name).read_bytes()).hexdigest()+'  '+name for name in package_files)+'\n'
    (PUBLISH/'SHA256SUMS.txt').write_text(checksums,encoding='utf-8',newline='\n')
    import zipfile
    readme = 'MCT462 Progress 1\n\nCurrent report: MCT462_Progress1_Report.pdf\nShared evidence: deliverables/milestone1\nD1 physical readings and screenshot require the connected board.\nD3: twelve faulty recordings support 12 kHz conditionally; four healthy recordings remain ambiguous between 12 and 48 kHz. No ambiguous rate has been invented.\nD4/D5 working scales and counts must be revisited if healthy source rates are established at 48 kHz.\nNo final classifier evaluation or tuning was performed.\nThe report is the current version; earlier review-named outputs are historical.\n'
    (OUT/'READ_ME_FIRST.txt').write_text(readme,encoding='utf-8')
    with zipfile.ZipFile(OUT/'MCT462_Progress1_Package.zip','w',zipfile.ZIP_DEFLATED) as archive:
        for name in package_files+['SHA256SUMS.txt']:
            archive.write(PUBLISH/name,name)
        for name in ['board_check.ino','INSTRUCTIONS.txt']:
            archive.write(ROOT/'firmware/board_check'/name,'board_check/'+name)
        archive.write(OUT/'READ_ME_FIRST.txt','READ_ME_FIRST.txt')
    print('Created local report, manifest, counts and figures in output/milestone1')
    print('D1 requires connected-board evidence; D3 reports signal support and ambiguity without inventing rates')


if __name__ == '__main__': main()
