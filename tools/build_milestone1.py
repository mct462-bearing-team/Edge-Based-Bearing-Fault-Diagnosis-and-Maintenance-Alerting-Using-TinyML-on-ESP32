"""Build an honest Progress 1 report; final-test arrays are never loaded.

Run with the project venv from the repository root. All data-derived outputs
are local/ignored. D3 and D1 are not passed without real evidence.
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

OUT = ROOT / "output/milestone1"
LOCAL = ROOT / "data/processed/milestone1"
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
    for r in rows:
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
        row = dict(r, sample_count=str(size), confirmed_fs_hz="", fs_evidence=evidence,
                   fs_status="unconfirmed", assumed_fs_hz=str(ASSUMED_FS),
                   window_length=str(N), hop=str(HOP), raw_window_count=str(window_count(size)),
                   window_count_status="conditional on no resampling", variable_metadata=meta)
        result.append(row)
    return result


def window_count(samples, n=N, hop=HOP):
    if samples < 0 or n <= 0 or hop <= 0:
        raise ValueError("Invalid window-count arguments")
    return 0 if samples < n else 1 + (samples - n) // hop


def export_records(rows):
    fields = [k for k in rows[0] if k != "variable_metadata"]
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
    fig.suptitle("D4 PREVIEW - time and frequency axes await D3 confirmation", fontsize=12)
    fig.savefig(OUT / "signal_inspection_preview.png", dpi=180); plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(10, 3.1), constrained_layout=True)
    for ax, r in zip(axes, [selected[0], selected[1]]):
        ax.axis("off")
        lines = [CLASSES[int(r["class_index"])] + " 0 HP", "Variables stored in the actual MAT file:"]
        lines += [name + "  " + str(tuple(shape)) for name, shape, _ in r["variable_metadata"]]
        lines += ["", "No explicit Fs or timestamp vector found", "Fs cannot be confirmed from these names"]
        ax.text(.02, .95, "\n".join(lines), va="top", fontsize=10, family="monospace")
    fig.savefig(OUT / "sampling_evidence_gap.png", dpi=180); plt.close(fig)
    return stats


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
    p("<b>Review draft.</b> Dataset selection and metadata checks are complete. Board measurements are deferred at the team's request. Sampling-frequency confirmation required by D3 is unresolved; D4 physical axes and D5 post-resampling counts therefore remain provisional. No final-test waveform or model result was inspected.")
    h("D1 Team and board identification")
    table([["Name","Student ID","Role","Responsibility"]]+list(TEAM),[145,65,35,255])
    p("Declared hardware: ESP32-WROOM-32 development board, 38 pins, CH340 USB-to-serial bridge; build target esp32. CH340 identifies the USB bridge, not the ESP32 processor. The exact chip model and operating parameters require the physical check.")
    table([["Board evidence","Status"],["Chip model, CPU MHz, flash bytes, free heap bytes","Not measured; board disconnected"],["Serial Monitor screenshot","Pending actual run; no simulated screenshot"],["Persistent board label","Use a team identifier based on the three IDs; no official team number supplied"]],[190,310])
    p("The diagnostic sketch is firmware/board_check/board_check.ino. Select the appropriate ESP32 board in Arduino IDE, upload using a data-capable USB cable, open Serial Monitor at 115200 baud and reset the board. Record the actual values and insert the screenshot before final submission. The sketch has not been compiled or run on hardware in this review.")
    sub("Contents and figures")
    p("Page 2: D2 recording subset. Page 3: D3 sampling evidence. Page 4: D4 signal inspection. Page 5: D5 split counts. Pages 6-7: D6 proposal and features.<br/>Figure 1: Sampling metadata gap (p3). Figure 2: Four-class signal preview (p4). Figure 3: Proposed system (p6).")
    page(); h("D2 Recording subset and manifest")
    p("We selected the official CWRU normal baseline and 12k drive-end fault collections. Four conditions are represented at each load from 0 to 3 HP. Each fault class uses a 0.007-inch fault at every load. Outer-race recordings use the 6 o'clock position consistently. This controlled subset meets D2's minimum of one size per fault class; claims will be limited to this subset.")
    table([["Class","HP","Split","Selected DE variable","Raw samples"]]+[[CLASSES[int(r['class_index'])],r['hp'],r['split'],r['channel_key'],f"{int(r['sample_count']):,}"] for r in rows],[85,30,70,185,130])
    p("The local manifest includes source URLs, SHA-256 hashes, load, fault size and location, selected DE variable, sample count, split and sampling evidence fields. Raw inputs and private manifests are excluded from Git. One baseline MAT container also includes an earlier recording's DE variable; only the manifest-selected variable is used, preventing accidental duplication. Source hashes are distinct across the selected files.")
    p("Final-test inspection was restricted to file hashes and variable metadata. Reading variable dimensions to count future windows is not a model evaluation or an examination of final waveforms.")
    page(); h("D3 Sampling frequency evidence")
    p("<b>Not confirmed from the data.</b> We inspected the variables and dimensions stored in every selected MAT file. The available variable metadata does not identify an explicit sampling-frequency scalar or an independent timestamp vector. A variable ending in DE_time is the acceleration time series, not a time-coordinate array. Sample count and RPM alone do not uniquely determine the sample interval.")
    image("sampling_evidence_gap.png",500,155)
    p("<b>Figure 1.</b> Actual variable names and dimensions from one healthy and one faulty 0 HP recording. This documents the missing timing evidence and does not prove a 12 kHz rate.")
    p("The nominal fault rate comes from the official 12k table, and 12 kHz for healthy recordings was supplied by the team. Neither source satisfies D3's explicit requirement for confirmation from each recording itself. Therefore confirmed_fs_hz is blank for all recordings and fs_evidence records the unresolved condition. assumed_fs_hz is kept separate for preview calculations.")
    p("An independently recorded time vector, explicit sampling metadata, or a verified duration per recording would support a rate calculation. In their absence, the team must obtain the instructor's accepted data-based estimation procedure. Spectral peaks or RPM consistency can provide assumption-dependent estimates, but cannot be presented as a unique sampling-rate proof without those assumptions and acceptance.")
    p("If a recording is confirmed at 48 kHz, low-pass anti-alias filtering and 4:1 decimation must occur on the PC before forming 12 kHz windows. The time and frequency axes and counts in this draft must then be regenerated. No resampling has been performed on an unconfirmed rate.")
    page(); h("D4 Signal inspection preview")
    image("signal_inspection_preview.png",500,465)
    p("<b>Figure 2.</b> First 2,048 raw DE samples at 0 HP for all four classes; matching one-sided rectangular-window FFT magnitudes. All time plots share amplitude and time limits; all spectra share magnitude and 0-6 kHz limits. Axes assume 12 kHz pending D3; this preview is not a confirmed-rate submission figure.")
    ranked=sorted(stats,key=lambda r:r['rms'],reverse=True)
    p("Measured on these four raw windows, RMS is " + "; ".join(f"{s['class']} {s['rms']:.4f}" for s in stats) + " in source units.")
    p(f"{ranked[0]['class']} has the greatest RMS in this selected window; {ranked[-1]['class']} has the lowest. Peak amplitude also varies across the four windows. Localized excursions and the concentration of spectral components differ visually. These are observations from one window per class, not class-wide diagnostic conclusions; frequency interpretations await confirmed sampling rates.")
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
    p("Later comparisons will use V1 FP32, V2 50% pruning, V3 80% pruning, V4 full INT8 and V5 selected pruning plus INT8 on one board/configuration. Training uses only 0/1 HP; choices use 2 HP. The 3 HP final test remains sealed until code and models are frozen. This is a proposal, not model-performance evidence.")
    page(); h("D6 Initial feature list and completion record")
    table([["Feature","Domain","Reason for inclusion"]]+FEATURES,[145,65,290])
    p("The feature order and equations are in contracts/features_v1.md. The frequency reference uses a symmetric Hann window, an unnormalized real FFT and power with DC excluded and Nyquist included; zero guards prevent non-finite ratios. D4 deliberately shows a magnitude spectrum for inspection, not the unnormalized feature power. The feature proposal awaits B/C agreement before implementation is frozen.")
    sub("Completion and reproduction")
    p("D1 team sheet and diagnostic source are prepared; measured board output and screenshot are deferred by the team. D2 selection/manifest are prepared. D3 remains open. D4 is an assumed-rate preview. D5 raw counts are calculated; post-resampling counts await D3. D6 architecture and feature rationales are prepared. Role assignments are not evidence of work personally performed by each student; the final contribution table must record actual tasks after member verification.")
    p("Reproduce using the project environment: python tools/build_milestone1.py. This reads MAT metadata and four training windows; final sample arrays are not loaded. Private manifest and outputs stay local. Install report dependencies from requirements-milestone1.txt.")
    p("Sources: Progress 1.pdf (D1-D6); MCT462_Project_Description.pdf (system requirements and integrity constraints); official CWRU normal baseline and 12k drive-end fault tables; Espressif Arduino-ESP32 Esp.h API for the diagnostic sketch. Website rates are provenance evidence, not D3 confirmation.")
    def footer(canvas,doc):
        canvas.saveState(); canvas.setFont('Helvetica',8); canvas.setFillColor(colors.HexColor('#64748b'))
        canvas.drawString(42,23,'MCT462 Progress 1 | Review draft | D1 measurement and D3 evidence pending')
        canvas.drawRightString(553,23,str(doc.page)); canvas.restoreState()
    SimpleDocTemplate(str(OUT/'MCT462_Progress1_Review_Draft.pdf'),pagesize=(595.28,841.89),rightMargin=47,leftMargin=47,topMargin=36,bottomMargin=40,title='MCT462 Progress 1 review draft',author='MCT462 project team').build(story,onFirstPage=footer,onLaterPages=footer)


def main():
    OUT.mkdir(parents=True, exist_ok=True); LOCAL.mkdir(parents=True, exist_ok=True)
    rows = validate_manifest(ROOT / 'data/recordings.csv')
    if coverage_gaps(rows): raise ValueError('Class/load coverage is incomplete')
    rows = inspect_metadata(rows)
    export_records(rows)
    stats=signal_figures(rows); system_diagram(); build_report(rows,stats)
    print('Created local report, manifest, counts and figures in output/milestone1')
    print('D1 measured evidence deferred; D3 confirmation unresolved; D4/D5 provisional')


if __name__ == '__main__': main()
