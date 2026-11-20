"""D3: compare RPM-anchored 1x/2x/3x peaks under candidate sample rates.

Only the selected DE channel and its own RPM scalar are read. Missing RPM,
multiple passing rates and inadequate evidence are reported, never guessed.
External dependencies: NumPy, SciPy, pandas and Matplotlib only.
"""
import argparse
import json
import os
from pathlib import Path
import sys
import tempfile

import numpy as np
import pandas as pd
from scipy.io import loadmat, whosmat
from scipy.signal import butter, detrend, find_peaks, hilbert, sosfiltfilt

# Use a writable cache on Windows without changing machine-wide settings.
os.environ.setdefault('MPLCONFIGDIR', str(Path(tempfile.gettempdir())/'mct462-mpl-cache'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt

FAULT_MULTIPLIERS = {'inner': 5.4152, 'outer': 3.5848, 'ball': 4.7135}
GEOMETRY_SOURCE = 'https://engineering.case.edu/bearingdatacenter/bearing-information'
# These are repeatability checks, not independent statistical replications:
# short recordings can make the segments overlap under a high-rate hypothesis.
SEGMENT_POSITIONS = (0, .5, 1)


def discover(path, row):
    """Use MAT variable names, not the filename, to identify the DE and RPM keys."""
    variables = {name: shape for name, shape, _ in whosmat(path)}
    channels = [name for name in variables if name.endswith('_DE_time')]
    selected = row.get('channel_key', '').strip()
    if selected:
        if selected not in channels: raise ValueError('Manifest DE channel not found')
    elif len(channels) == 1:
        selected = channels[0]
    else:
        raise ValueError('Missing or multiple DE channels; provide channel_key explicitly')
    shape = variables[selected]
    if len([d for d in shape if d > 1]) > 1:
        raise ValueError('DE variable is not a sample vector')
    count = int(np.prod(shape))
    # A MAT container can contain more than one recording. Never borrow its RPM.
    rpm_key = selected[:-len('_DE_time')] + 'RPM'
    rpm = None
    if rpm_key in variables:
        value = np.asarray(loadmat(path, variable_names=[rpm_key])[rpm_key])
        if value.size != 1: raise ValueError('RPM must be a scalar')
        rpm = float(value.item())
        if not np.isfinite(rpm) or rpm <= 0: raise ValueError('RPM must be positive and finite')
    return {'path': path, 'de_key': selected, 'rpm_key': rpm_key,
            'rpm': rpm, 'n_samples': count}


def spectrum(samples, fs):
    """Remove the constant mean, Hann-window, then calculate one-sided amplitude."""
    x = detrend(np.asarray(samples, dtype=float), type='constant')
    window = np.hanning(len(x))
    # Padding refines the plotted grid; independent resolution is still 1/T.
    nfft = 1 << int(np.ceil(np.log2(8*len(x))))
    amplitude = np.abs(np.fft.rfft(x*window, n=nfft))/window.sum()
    amplitude[1:-1] *= 2
    return np.fft.rfftfreq(nfft, 1/fs), amplitude


def peak_near(frequency, amplitude, expected, shaft_hz, duration):
    """Choose the strongest local maximum; report its actual error/prominence."""
    search = np.flatnonzero(np.abs(frequency-expected) <= .2*shaft_hz)
    maxima, _ = find_peaks(amplitude)
    choices = np.intersect1d(search, maxima)
    if not choices.size: choices = search
    if not choices.size: raise ValueError('Expected peak lies outside the spectrum')
    index = int(choices[np.argmax(amplitude[choices])])
    measured = float(frequency[index])
    # Parabolic interpolation of log amplitude reduces FFT-bin rounding error.
    if 0 < index < len(amplitude)-1:
        a,b,c = np.log(np.maximum(amplitude[index-1:index+2], 1e-30))
        denominator = a-2*b+c
        if denominator != 0:
            offset = float(np.clip(.5*(a-c)/denominator, -.5, .5))
            measured += offset*float(frequency[1]-frequency[0])
    distance = np.abs(frequency-measured)
    # Ignore the main lobe when estimating the local spectral median.
    background = (distance < .4*shaft_hz) & (distance > 2/duration)
    if not background.any(): raise ValueError('Segment too short for a local background')
    level = max(float(amplitude[index]), 1e-30)
    median = max(float(np.median(amplitude[background])), 1e-30)
    prominence = float(20*np.log10(level/median))
    error = abs(measured-expected)
    tolerance = max(.15, .01*expected)
    return {'expected_hz': float(expected), 'measured_hz': measured,
            'error_hz': error, 'tolerance_hz': tolerance,
            'prominence_db': prominence,
            'good': bool(error <= tolerance and prominence >= 10)}


def compare(samples, rpm, candidates, duration):
    """Every hypothesis receives exactly the SAME seconds, not the same samples."""
    if not np.isfinite(rpm) or rpm <= 0: raise ValueError('A positive own-recording RPM is required')
    x = np.asarray(samples).reshape(-1)
    if np.iscomplexobj(x) or not np.isfinite(x).all(): raise ValueError('DE samples must be finite and real')
    if not np.isfinite(duration) or duration <= 0 or not candidates:
        raise ValueError('Specify finite positive duration and candidate rates')
    results = []
    for fs in candidates:
        if fs <= 0: raise ValueError('Rates must be positive')
        length = int(round(duration*fs))
        if length < 32 or length > len(x): raise ValueError('Not enough samples for equal-duration comparison')
        shaft = rpm/60
        segments = []
        for position in SEGMENT_POSITIONS:
            start = int(position*(len(x)-length))
            f,amplitude = spectrum(x[start:start+length],fs)
            peaks = [peak_near(f,amplitude,k*shaft,shaft,duration) for k in (1,2,3)]
            # Weak 1x can be supported by both 2x and 3x. A strong misaligned
            # 1x is not silently ignored; duration/envelope checks never vote.
            good = [p['good'] for p in peaks]
            passes = all(good) or (peaks[0]['prominence_db'] < 10 and good[1] and good[2])
            segments.append({'start_sample': start, 'position_fraction': position,
                             'peaks': peaks, 'passes': bool(passes)})
        pass_count = sum(s['passes'] for s in segments)
        results.append({'fs_hz': int(fs), 'segment_samples':length,
                        'segment_seconds':length/fs, 'full_duration_s':len(x)/fs,
                        'peaks':segments[0]['peaks'], 'segments':segments,
                        'pass_count':pass_count, 'passes':pass_count >= 2})
    accepted = [r for r in results if r['passes']]
    # Do not discard even one passing segment at a competing rate. Rich
    # harmonic spectra can support both hypotheses, despite one having more votes.
    any_support = [r for r in results if r['pass_count'] > 0]
    unique = len(accepted)==1 and len(any_support)==1
    status = 'confirmed_by_harmonic_model' if unique else ('ambiguous' if len(any_support)>1 else 'insufficient_evidence')
    return {'status':status,'confirmed_fs_hz':accepted[0]['fs_hz'] if unique else None,
            'rpm':float(rpm),'shaft_hz':rpm/60,'n_samples':len(x),'candidates':results}


def fault_type(row):
    value = str(row.get('class', row.get('class_index',''))).lower()
    return {'1':'inner','2':'outer','3':'ball','inner':'inner','inner race':'inner','inner-race':'inner',
            'outer':'outer','outer race':'outer','outer-race':'outer','ball':'ball'}.get(value)


def secondary_checks(samples, result, row, duration):
    """Geometry/envelope evidence is reported separately; it cannot decide fs."""
    kind = fault_type(row)
    if kind is None: return
    ratio = FAULT_MULTIPLIERS[kind]
    for candidate in result['candidates']:
        fs = candidate['fs_hz']
        segment = detrend(samples[:candidate['segment_samples']], type='constant')
        # A fixed physical 500-5000 Hz band is a declared diagnostic choice.
        filtered = sosfiltfilt(butter(4,[500,5000],fs=fs,btype='bandpass',output='sos'),segment)
        envelope = np.abs(hilbert(filtered))
        f,a = spectrum(envelope,fs)
        candidate['fault_sanity'] = {'type':kind,'multiplier':ratio,'source':GEOMETRY_SOURCE,
                                   **peak_near(f,a,ratio*result['shaft_hz'],result['shaft_hz'],duration)}


def evidence_text(result):
    if not result.get('candidates'):
        return f"N={result.get('n_samples', 0)}; DE={result.get('de_key', 'unavailable')}; {result['reason']}"
    parts = [f"RPM={result['rpm']:g}; shaft={result['shaft_hz']:.4f} Hz; N={result['n_samples']}; {result['status']}"]
    for c in result['candidates']:
        peaks='/'.join(f"{p['measured_hz']:.3f}" for p in c['peaks'])
        errors='/'.join(f"{p['error_hz']:.3f}" for p in c['peaks'])
        db='/'.join(f"{p['prominence_db']:.1f}" for p in c['peaks'])
        parts.append(f"fs={c['fs_hz']}: first-segment peaks={peaks} Hz, errors={errors} Hz, prominence={db} dB; segment passes={c['pass_count']}/3; full duration={c['full_duration_s']:.3f} s")
        sanity = c.get('fault_sanity')
        if sanity:
            parts.append(f"secondary {sanity['type']} envelope: measured={sanity['measured_hz']:.3f}, expected={sanity['expected_hz']:.3f} Hz, error={sanity['error_hz']:.3f} Hz, prominence={sanity['prominence_db']:.1f} dB")
    parts.append('At least 2/3 segment passes and no competing segment pass required; shaft-harmonic interpretation assumed; duration is not clock evidence')
    return '; '.join(parts)


def make_figure(items, results, root, out, duration):
    chosen = []
    for healthy in (True,False):
        eligible = [i for i,(row,r) in enumerate(zip(items,results))
                    if (str(row.get('class_index',row.get('class',''))).lower() in ('0','healthy','normal'))==healthy
                    and str(row.get('hp',row.get('load_hp',''))) in ('0','0.0') and r.get('candidates')]
        if not eligible: raise ValueError('Need one healthy and one faulty 0 HP recording with RPM for the figure')
        chosen.append(eligible[0])
    fig,axes = plt.subplots(2,2,figsize=(11,7),constrained_layout=True)
    for column,index in enumerate(chosen):
        row,result = items[index],results[index]
        path = safe_path(root,row['_file'])
        x = loadmat(path,variable_names=[result['de_key']])[result['de_key']].reshape(-1)
        label = 'Healthy' if column==0 else 'Faulty'
        confirmed = result['confirmed_fs_hz']
        candidates = sorted(result['candidates'],key=lambda c: c['fs_hz'] != confirmed) if confirmed else result['candidates']
        for axis,c in zip(axes[:,column],candidates[:2]):
            f,a = spectrum(x[:c['segment_samples']],c['fs_hz'])
            visible = f <= 200
            # Limit plotting and vertical scaling to the stated 0-200 Hz band.
            # A log amplitude axis keeps weaker shaft peaks visible alongside
            # stronger unrelated lines without changing their measured values.
            axis.plot(f[visible],a[visible],lw=.8,color='#155e75',label='Hann FFT amplitude')
            axis.set_yscale('log')
            for k,peak in enumerate(c['peaks'],1):
                axis.axvline(k*result['shaft_hz'],color='#9a3412',ls='--',lw=.8,label='RPM/60 harmonics' if k==1 else None)
                height = np.interp(peak['measured_hz'],f,a)
                axis.plot(peak['measured_hz'],height,'o',color='#7e22ce',ms=4,label='Measured search peaks' if k==1 else None)
            verdict = ('supported' if confirmed==c['fs_hz'] else 'rejected') if confirmed else 'UNRESOLVED'
            maximum = max(float(a[visible].max()),1e-12)
            axis.set(xlim=(0,200),ylim=(maximum*1e-5,maximum*2),xlabel='Frequency (Hz under candidate fs)',ylabel='Amplitude (source units; log scale)',
                     title=f"{label}: {Path(row['_file']).name}; RPM={result['rpm']:g}\nfs={c['fs_hz']} Hz; {verdict}; {c['pass_count']}/3 segments pass")
            axis.tick_params(labelsize=8); axis.legend(fontsize=7); axis.grid(alpha=.2)
    fig.suptitle(f'D3 candidate-rate evidence - first of three equal {duration:g} s segments',fontsize=12)
    fig.savefig(out/'fs_evidence.png',dpi=300); plt.close(fig)


def safe_path(root,value):
    path=(root/value).resolve()
    if not path.is_relative_to(root.resolve()): raise ValueError('Manifest path must remain inside data directory')
    return path


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest',type=Path,default=Path('data/recordings.csv'))
    parser.add_argument('--data-dir',type=Path,default=Path('data/raw'))
    parser.add_argument('--out',type=Path,default=Path('output/d3'))
    parser.add_argument('--duration',type=float,default=5,help='Requested seconds; capped equally for all files/candidates')
    parser.add_argument('--candidates',type=int,nargs='+',default=[12000,48000])
    args=parser.parse_args(argv)
    if not np.isfinite(args.duration) or args.duration<=0 or any(fs<12000 for fs in args.candidates) or len(set(args.candidates))!=len(args.candidates) or len(args.candidates)<2:
        parser.error('Finite positive duration and at least two distinct candidate rates >=12000 are required')
    args.out.mkdir(parents=True,exist_ok=True)
    if args.manifest.exists():
        frame=pd.read_csv(args.manifest,dtype=str,keep_default_na=False)
        file_column=next((c for c in ['file_name','file','path','filename'] if c in frame),None)
        if file_column is None: raise ValueError('Manifest needs file_name, file, path or filename')
        rows=frame.to_dict('records')
    else:
        print('WARNING: manifest absent; scanning MAT contents. Class/load remain unknown, so a class-labelled figure may be unavailable.')
        rows=[{'file_name':p.relative_to(args.data_dir).as_posix(),'class':'unknown','load_hp':'unknown'} for p in sorted(args.data_dir.rglob('*.mat'))]
        file_column='file_name'
    if not rows: raise ValueError('No recordings found')
    results=[]
    for row in rows:
        row['_file']=row[file_column]
        try:
            item=discover(safe_path(args.data_dir,row['_file']),row)
            result={'status':'ready',**item}
        except (ValueError,OSError,NotImplementedError,TypeError,IndexError) as exc:
            result={'status':'invalid_file','reason':str(exc),'n_samples':0}
        result['file']=row['_file']
        results.append(result)
    lengths=[r['n_samples'] for r in results if r['status']=='ready']
    if not lengths: raise ValueError('No valid DE recordings')
    # This dataset cannot provide 5 seconds at 48k for the short fault files.
    # Use the same whole-second duration globally instead of an unfair truncation.
    duration=min(args.duration,float(np.floor(min(lengths)/max(args.candidates))))
    if duration<1: raise ValueError('Less than one second available under all candidate rates')
    print(f'Equal comparison duration: {duration:g} s; independent FFT resolution: {1/duration:g} Hz')
    for row,result in zip(rows,results):
        if result['status']=='ready':
            if result['rpm'] is None:
                result.update(status='missing_rpm',reason='Own-recording RPM scalar absent; no speed borrowed or inferred from filename')
            else:
                try:
                    x=np.asarray(loadmat(result['path'],variable_names=[result['de_key']])[result['de_key']]).reshape(-1)
                    result.update(compare(x,result['rpm'],args.candidates,duration))
                except (ValueError,OSError,TypeError) as exc:
                    result.update(status='invalid_signal',reason=str(exc),candidates=[],confirmed_fs_hz=None)
                else:
                    try: secondary_checks(x,result,row,duration)
                    except ValueError as exc: result['secondary_warning']=str(exc)
        row['confirmed_fs_hz']=result.get('confirmed_fs_hz') or ''
        row['fs_status']=result['status']
        row['fs_evidence']=evidence_text(result)
        row['de_key_used']=result.get('de_key','')
        row['rpm_from_file']=result.get('rpm') or ''
        row['n_samples_checked']=result.get('n_samples',0)
        row['duration_s']=result['n_samples']/result['confirmed_fs_hz'] if result.get('confirmed_fs_hz') else ''
        row['comparison_duration_s']=duration
        print(f"{row['_file']:<30} {str(row['confirmed_fs_hz']):>6} Hz  {result['status']}")
        if not row['confirmed_fs_hz']: print('  WARNING: '+row['fs_evidence'])
    clean=[{k:v for k,v in row.items() if k!='_file'} for row in rows]
    pd.DataFrame(clean).to_csv(args.out/'manifest_with_fs.csv',index=False,lineterminator='\n')
    serializable=[{k:v for k,v in r.items() if k!='path'} for r in results]
    (args.out/'candidate_details.json').write_text(json.dumps({'duration_s':duration,'records':serializable},indent=2),encoding='utf-8')
    try: make_figure(rows,results,args.data_dir,args.out,duration)
    except ValueError as exc: print('FIGURE WARNING: '+str(exc))
    caption=f"Figure D3. Healthy and faulty 0 HP DE spectra under two candidate sampling rates, with logarithmic amplitude axes. The first {duration:g} s segment is shown for each hypothesis after mean removal and Hann windowing. Dashed lines mark RPM/60, 2x and 3x; dots mark dominant search peaks. Titles report passes across first, middle and last segments (which may overlap). Unresolved titles retain conflicting evidence rather than assign a rate. Zero padding aids interpolation, not independent resolution."
    (args.out/'figure_caption.txt').write_text(caption+'\n',encoding='utf-8')
    paragraph='Each recording was assessed independently using its own stored RPM/60 shaft reference. Equal-duration segments at the beginning, middle and end were mean-detrended, Hann-windowed and transformed by FFT under each candidate rate. Dominant peaks near the first three shaft harmonics were compared using frequency errors and local spectral prominence. Selection required two passing segments and no passing segment at a competing rate; overlapping segments were repeatability checks, not independent replications. Sample counts and implied durations provided plausibility checks, not timing proof. Bearing-geometry envelope frequencies supplied secondary fault evidence without determining the rate. Healthy and faulty rates were not assumed equal. Missing RPM and conflicting or insufficient harmonic evidence left confirmed-rate fields empty; selected rates remain conditional on the shaft-harmonic interpretation.'
    (args.out/'report_paragraph.txt').write_text(paragraph+'\n',encoding='utf-8')
    counts=pd.Series([str(r.get('confirmed_fs_hz')) for r in results if r.get('confirmed_fs_hz')]).value_counts().to_dict()
    statuses=pd.Series([r['status'] for r in results]).value_counts().to_dict()
    print('CONFIRMED UNDER MODEL:',counts,'STATUS COUNTS:',statuses)
    for category in ['0','1','2','3','healthy','inner race','outer race','ball','unknown']:
        subset=[row for row in rows if str(row.get('class_index',row.get('class',''))).lower()==category]
        if subset: print('CLASS',category,':',[(row['_file'],row['confirmed_fs_hz'] or row['fs_status']) for row in subset])
    table='\n'.join(f"{row['_file']} | class={row.get('class_index',row.get('class','unknown'))} | HP={row.get('hp',row.get('load_hp','unknown'))} | N={row['n_samples_checked']} | RPM={row['rpm_from_file'] or 'missing'} | fs={row['confirmed_fs_hz'] or 'unresolved'} | {row['fs_status']}" for row in rows)
    (args.out/'results_summary.txt').write_text('Rate counts under the harmonic model: '+str(counts)+'\nStatus counts: '+str(statuses)+'\nAmbiguous/missing cases:\n'+'\n'.join(row['_file']+': '+row['fs_status'] for row in rows if not row['confirmed_fs_hz'])+'\nNo rate was selected using the approximately 10-second heuristic.\n\nALL RECORDINGS (class 0=healthy, 1=inner, 2=outer, 3=ball):\n'+table+'\n',encoding='utf-8')
    instructions=f'''D3 reproduction (run from the folder containing confirm_fs.py)

Verified environment: Python {sys.version.split()[0]}, numpy {np.__version__}, scipy {__import__('scipy').__version__}, pandas {pd.__version__}, matplotlib {matplotlib.__version__}.

Folder layout:
  confirm_fs.py
  requirements-d3.txt
  data/recordings.csv       existing manifest, retained locally
  data/raw/train/*.mat     paths relative to data/raw, as listed in manifest
  data/raw/validation/*.mat
  data/raw/final/*.mat

Windows PowerShell commands (an existing .venv can be reused):
  py -3.11 -m venv .venv
  .\\.venv\\Scripts\\python.exe -m pip install -r requirements-d3.txt
  .\\.venv\\Scripts\\python.exe confirm_fs.py --manifest data/recordings.csv --data-dir data/raw --out output/d3 --duration 5 --candidates 12000 48000

Linux/macOS: python3.11 -m venv .venv; use .venv/bin/python in the last two commands.
The supplied run uses {duration:g} seconds for EVERY hypothesis and recording: the shortest recording cannot supply five seconds under 48000 Hz. No padding or time stretching creates missing samples. FFT zero padding only refines the frequency grid.

Acceptance rules (declared diagnostic rules, not a statistical confidence level):
  Search each of 1x, 2x and 3x within +/-20% of shaft frequency.
  Pick the strongest local maximum in each search interval.
  Error <= max(0.15 Hz, 1% of expected frequency); prominence >=10 dB.
  Prominence is peak amplitude / local median, expressed as 20 log10.
  The median excludes +/-2/T Hz around that peak.
  Each segment needs all three harmonics, or good 2x/3x if 1x is below 10 dB.
  A rate needs >=2 of 3 passing segments and NO passing segment at another rate.
  Segments start at 0%, 50%, 100% of the available start-index range under each hypothesis; they can overlap.
  Missing RPM is never borrowed from another key or recording.
  candidate_details.json stores every segment, peak, error and prominence.

Secondary checks: 4th-order Butterworth 500-5000 Hz bandpass, zero-phase filtering, Hilbert amplitude envelope. Drive-end bearing ratios: inner=5.4152, outer=3.5848, rolling element=4.7135, times RPM/60. Source: {GEOMETRY_SOURCE}
These geometry ratios are physical constants; no web sampling-rate table is used. Duration and envelope checks cannot override an ambiguous primary result.

manifest_with_fs.csv is a SEPARATE output. The input manifest and raw MAT files are not modified. Original metadata columns such as original_sample_rate_hz are preserved for provenance and NEVER used in the decision; they do not override confirmed_fs_hz. confirmed_by_harmonic_model is conditional physical evidence, not an independent clock measurement. Do not decimate unresolved recordings or treat empty rates as 12000 Hz. No classifier is trained or evaluated by this diagnostic.

Raw MAT recordings are not included in the D3 output package; retain the existing local data/raw folder. The ZIP includes the private input manifest for reproducibility and should be shared only with the project team. The existing integrated Progress 1 PDF uses the earlier diagnostic; this package supplies its own matching paragraph and figure.
'''
    (args.out/'run_instructions.txt').write_text(instructions,encoding='utf-8')
    return results


if __name__=='__main__': main()
