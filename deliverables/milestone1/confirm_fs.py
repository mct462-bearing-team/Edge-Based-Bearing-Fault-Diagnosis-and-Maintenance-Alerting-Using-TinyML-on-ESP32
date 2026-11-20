"""D3: harmonic, sub-shaft, speed-range and bandwidth sampling diagnostics.

Only the selected DE channel and its own RPM scalar are read. Missing RPM
uses an explicitly declared motor-speed prior, never another recording's RPM.
Conflicting evidence remains unresolved; duration/bandwidth are not clock proofs.
External dependencies: NumPy, SciPy, pandas and Matplotlib only.
"""
import argparse
import json
import math
import os
from pathlib import Path
import sys
import tempfile

import numpy as np
import pandas as pd
from scipy.io import loadmat, whosmat
from scipy.signal import butter, detrend, find_peaks, hilbert, sosfiltfilt, welch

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


def measure_line(f, amplitude, target, half_width, duration):
    """Dominant local peak and +/-5 Hz amplitude/median prominence.

    Search windows are declared before selection. The Hann main lobe is excluded
    from the background. Interpolation refines position, not FFT resolution.
    """
    lo, hi = np.searchsorted(f, [max(0, target-half_width), target+half_width])
    indices = find_peaks(amplitude[max(0,lo-1):hi+1])[0] + max(0,lo-1)
    indices = indices[(indices >= lo) & (indices < hi)]
    local_peak_found = bool(indices.size)
    if not indices.size:
        indices = np.arange(lo,hi)
    if not indices.size:
        raise ValueError('No FFT bins inside the declared peak-search interval')
    index = int(indices[np.argmax(amplitude[indices])])
    measured = float(f[index])
    if 0 < index < len(amplitude)-1:
        a,b,c = np.log(np.maximum(amplitude[index-1:index+2],1e-30))
        if a-2*b+c:
            measured += float(np.clip(.5*(a-c)/(a-2*b+c),-.5,.5))*(f[1]-f[0])
    left,right = np.searchsorted(f,[max(0,measured-5),measured+5])
    background_f = f[left:right]
    background_a = amplitude[left:right]
    keep = np.abs(background_f-measured) > 2/duration
    median = float(np.median(background_a[keep])) if keep.any() else 0
    ratio = float(amplitude[index])/max(median,1e-30)
    error = abs(measured-target)
    return {'expected_hz':float(target),'measured_hz':measured,
            'local_peak_found':local_peak_found,
            'amplitude':float(amplitude[index]),'error_hz':error,
            'resolution_hz':1/duration,'error_bins':error*duration,
            'prominence_ratio':ratio,'prominence_db':float(20*np.log10(max(ratio,1e-30))),
            'within_one_bin':bool(error <= 1/duration)}


def fundamental_check(f, amplitude, shaft, duration):
    """Report the requested missing-fundamental heuristic, not a universal law.

    Vibration can contain real sub-shaft motion (for example bearing cage motion).
    A lower peak alone is therefore model-dependent evidence, not clock proof.
    """
    width = max(1/duration,.25)
    def energy(center):
        lo,hi = np.searchsorted(f,[max(0,center-width),center+width])
        return float(np.sum(amplitude[lo:hi]**2))
    one = measure_line(f,amplitude,shaft,width,duration)
    quarter = measure_line(f,amplitude,shaft/4,width,duration)
    e1 = max(energy(shaft),1e-30)
    quarter_ratio = energy(shaft/4)/e1
    four_ratio = energy(4*shaft)/e1
    # Exclude three unpadded resolution bins around DC and the shaft main lobe.
    left,right = np.searchsorted(f,[3/duration,max(200,5*shaft)])
    indices = find_peaks(amplitude[left:right])[0]+left
    prominent = []
    for index in indices:
        if amplitude[index] < .1*one['amplitude']:
            continue
        line = measure_line(f,amplitude,float(f[index]),float(f[1]-f[0])*.6,duration)
        if line['prominence_db'] >= 10 and line['amplitude'] >= .1*one['amplitude']:
            prominent.append(line)
    lower = [line for line in prominent if line['measured_hz'] < shaft-2/duration]
    return {'band_half_width_hz':width,'quarter_energy_ratio':quarter_ratio,
            'four_energy_ratio':four_ratio,'quarter_peak':quarter,
            'quarter_line_present':bool(quarter['prominence_db'] >= 10 and quarter_ratio >= .01),
            'quarter_dominates':bool(quarter['prominence_db'] >= 10 and quarter_ratio >= 1),
            'lowest_prominent_hz':lower[0]['measured_hz'] if lower else None,
            'lowest_prominent_above_dc_hz':prominent[0]['measured_hz'] if prominent else None,
            'lower_peak_count':len(lower),'dc_exclusion_hz':3/duration,
            'first_line_is_shaft_model':not lower}


def extended_candidates(x, own_rpm, candidates, requested_seconds, rpm_range):
    """Equal-duration repetitions plus a separate full-record 1x..5x check."""
    # Rounding to 1/gcd(Fs) makes segment durations exactly equal for all rates.
    common = math.gcd(*candidates)
    seconds = math.floor(min(requested_seconds,len(x)/max(candidates))*common)/common
    if seconds < 1:
        raise ValueError('Need at least one second under every rate hypothesis')
    # Full-record and Welch spectra are computed once in cycles/sample. Changing
    # Fs only rescales their frequency axis: roll-off is NOT an independent clock.
    digital_f, full_amplitude = spectrum(x,1)
    wf, power = welch(x,fs=1,nperseg=min(65536,len(x)),detrend='constant')
    energy_total = float(power.sum())
    rolloff_digital = float(wf[np.searchsorted(np.cumsum(power),.999*energy_total)]) if energy_total else 0
    results = []
    for fs in candidates:
        length = int(round(seconds*fs))
        segments = []
        for position in SEGMENT_POSITIONS:
            start = int(position*(len(x)-length))
            f,a = spectrum(x[start:start+length],fs)
            # This is a physical prior supplied in the task, not an RPM measured
            # in another file. Both hypotheses may contain a line in this range.
            center = sum(rpm_range)/120
            half_range = (rpm_range[1]-rpm_range[0])/120
            speed_line = measure_line(f,a,center,half_range,seconds)
            shaft = own_rpm/60 if own_rpm else speed_line['measured_hz']
            peaks = [measure_line(f,a,k*shaft,5,seconds) for k in range(1,6)]
            segments.append({'start_sample':start,'speed_peak':speed_line,
                             'shaft_hz':shaft,'peaks':peaks,
                             'fundamental':fundamental_check(f,a,shaft,seconds)})
        speed_lines = [s['speed_peak'] for s in segments]
        speed_mean = float(np.mean([p['measured_hz'] for p in speed_lines]))
        spread = float(np.ptp([p['measured_hz'] for p in speed_lines]))
        speed_stable = all(p['local_peak_found'] and p['prominence_db'] >= 10 and rpm_range[0]/60 <= p['measured_hz'] <= rpm_range[1]/60 for p in speed_lines) and spread <= max(.1,1/seconds)
        shaft = own_rpm/60 if own_rpm else speed_mean
        full_f = digital_f*fs
        full_peaks = [measure_line(full_f,full_amplitude,k*shaft,5,len(x)/fs) for k in range(1,6)]
        geometric_prominence = float(np.exp(np.mean(np.log([max(p['prominence_ratio'],1e-30) for p in full_peaks]))))
        lower_free = sum(s['fundamental']['first_line_is_shaft_model'] for s in segments)
        quarters = sum(s['fundamental']['quarter_line_present'] for s in segments)
        dominates = sum(s['fundamental']['quarter_dominates'] for s in segments)
        results.append({'fs_hz':fs,'segment_seconds':seconds,'segment_samples':length,
                        'full_duration_s':len(x)/fs,'duration_near_10s':8 <= len(x)/fs <= 12,
                        'rolloff_hz':rolloff_digital*fs,'rolloff_cycles_per_sample':rolloff_digital,
                        'fraction_energy_above_6khz':float(power[wf*fs > 6000].sum()/energy_total) if energy_total else 0,
                        'shaft_reference_hz':shaft,'speed_peak_hz':speed_mean,'speed_spread_hz':spread,
                        'speed_range_stable':bool(speed_stable),'speed_min_prominence_db':min(p['prominence_db'] for p in speed_lines),
                        'lower_free_segments':lower_free,'quarter_line_segments':quarters,'quarter_dominates_segments':dominates,
                        'segments':segments,'full_peaks':full_peaks,
                        'summed_error_hz':sum(p['error_hz'] for p in full_peaks),
                        'summed_error_bins':sum(p['error_bins'] for p in full_peaks),
                        'geometric_prominence_ratio':geometric_prominence,
                        'harmonics_within_one_bin':sum(p['within_one_bin'] for p in full_peaks)})
    return results


def choose_extended(previous, candidates, own_rpm, margin=2):
    """Require agreement of error and prominence; never let duration/rolloff vote."""
    relative = []
    for c in candidates:
        others = [p for p in candidates if p is not c]
        c['error_advantage'] = min(p['summed_error_hz']/max(c['summed_error_hz'],1e-12) for p in others)
        c['prominence_advantage'] = min(c['geometric_prominence_ratio']/max(p['geometric_prominence_ratio'],1e-30) for p in others)
        # Near-perfect alignments can differ only by interpolation roundoff.
        # A ratio of tiny errors is not meaningful unless their separation
        # exceeds the summed unpadded-resolution budget of both comparisons.
        separated = all(p['summed_error_hz']-c['summed_error_hz'] >= max(sum(q['resolution_hz'] for q in c['full_peaks']),sum(q['resolution_hz'] for q in p['full_peaks'])) for p in others)
        c['error_separation_exceeds_resolution']=bool(separated)
        # Absolute one-bin 1x agreement prevents two bad hypotheses from creating
        # a winner merely because one is less bad. Errors use the FULL-record Fs/N.
        if own_rpm and c['error_advantage'] >= margin and c['prominence_advantage'] >= margin and separated and c['full_peaks'][0]['within_one_bin']:
            relative.append(c)
    old_rate = previous.get('confirmed_fs_hz')
    if old_rate:
        contradiction = [c for c in relative if c['fs_hz'] != old_rate]
        selected = next(c for c in candidates if c['fs_hz'] == old_rate)
        if contradiction or (selected['quarter_dominates_segments'] >= 2 and not selected['full_peaks'][0]['within_one_bin']):
            return None,'contradictory_new_evidence','New checks contradict a previously accepted rate; manual review required'
        return old_rate,previous['status'],'legacy_unique_harmonics; new checks do not contradict; duration/rolloff diagnostic only'
    if own_rpm:
        if len(relative) == 1:
            c = relative[0]
            if c['quarter_dominates_segments'] < 2:
                return c['fs_hz'],'confirmed_by_relative_harmonics',f'full-record 1x..5x error and prominence margins >={margin:g}; own-RPM 1x within Fs/N; quarter test noncontradictory'
        # Additional physical model requested by the user: the shaft is the first
        # prominent line. Keep its conditional nature explicit in the status.
        clean = [c for c in candidates if c['lower_free_segments'] >= 2]
        if len(clean) == 1:
            other = [c for c in candidates if c is not clean[0]]
            if all(c['quarter_line_segments'] >= 2 for c in other) and clean[0]['full_peaks'][0]['within_one_bin']:
                return clean[0]['fs_hz'],'confirmed_by_missing_fundamental_model','unique first-prominent-line model; competing quarter-shaft line; own RPM; conditional absence of true sub-shaft lines'
        return None,'ambiguous_extended_checks','Relative error/prominence margins or missing-fundamental checks do not select one reliable hypothesis'
    stable = [c for c in candidates if c['speed_range_stable']]
    if len(stable) == 1:
        return stable[0]['fs_hz'],'confirmed_by_speed_range_model','unique stable speed-range peak; declared motor-speed prior; duration/rolloff diagnostic only; lower-frequency vibration not assumed absent'
    return None,'missing_rpm_unresolved','No recorded RPM; speed-range candidates remain competing or insufficient; duration/rolloff cannot independently establish Fs'


def evidence_text(result):
    if not result.get('extended_candidates'):
        return f"N={result.get('n_samples',0)}; {result['reason']}"
    rpm = result.get('rpm')
    bounds=result['rpm_range']
    header = f"RPM={rpm:g}; shaft={rpm/60:.5f} Hz" if rpm else f'No recorded RPM; speed range used={bounds[0]:g}-{bounds[1]:g} RPM (declared physical prior, not borrowed RPM)'
    parts = [header, f"N={result['n_samples']}; {result['status']}"]
    for c in result['extended_candidates']:
        peaks = '/'.join(f"{p['measured_hz']:.4f}" for p in c['full_peaks'])
        errors = '/'.join(f"{p['error_hz']:.4f}" for p in c['full_peaks'])
        quarters = '/'.join(f"{s['fundamental']['quarter_energy_ratio']:.5g}" for s in c['segments'])
        fours = '/'.join(f"{s['fundamental']['four_energy_ratio']:.5g}" for s in c['segments'])
        lowest = '/'.join('none' if s['fundamental']['lowest_prominent_above_dc_hz'] is None else f"{s['fundamental']['lowest_prominent_above_dc_hz']:.4f}" for s in c['segments'])
        parts.append(f"fs={c['fs_hz']}: equal T={c['segment_seconds']:.6f} s; full T={c['full_duration_s']:.4f} s; full FFT resolution={c['fs_hz']/result['n_samples']:.5f} Hz; 1x..5x peaks={peaks} Hz; errors={errors} Hz; sum error={c['summed_error_hz']:.5f} Hz; geometric prominence={c['geometric_prominence_ratio']:.3f}; error/prominence advantages={c['error_advantage']:.5f}/{c['prominence_advantage']:.3f}; E(fr/4)/E(fr) first/middle/last={quarters}; E(4fr)/E(fr)={fours}; lowest prominent above-DC peaks={lowest} Hz; no lower line in {c['lower_free_segments']}/3 segments; speed-range peak={c['speed_peak_hz']:.5f} Hz, spread={c['speed_spread_hz']:.5f} Hz, min prominence={c['speed_min_prominence_db']:.2f} dB, stable={c['speed_range_stable']}; Welch f99.9={c['rolloff_hz']:.2f} Hz ({c['rolloff_cycles_per_sample']:.6f} cycles/sample); 8-12 s heuristic={c['duration_near_10s']}")
    parts.append('Decision: '+result['decision_basis'])
    parts.append(result.get('consistency_evidence',''))
    parts.append('Duration and rolloff rescale with assumed Fs; neither is independent timing evidence. Sub-shaft vibration can be physical; the missing-fundamental test is conditional.')
    return '; '.join(p for p in parts if p)


def peer_checks(rows, results):
    """Data-derived peer speeds are consistency checks AFTER independent decisions."""
    for row,result in zip(rows,results):
        if not result.get('extended_candidates'):
            continue
        healthy = str(row.get('class_index',row.get('class',''))).lower() in ('0','healthy','normal')
        peers = []
        for other,check in zip(rows,results):
            if check is result or not check.get('confirmed_fs_hz'):
                continue
            other_healthy = str(other.get('class_index',other.get('class',''))).lower() in ('0','healthy','normal')
            same_load = row.get('hp',row.get('load_hp')) == other.get('hp',other.get('load_hp'))
            if (healthy and other_healthy) or (not healthy and not other_healthy and same_load):
                selected = next(c for c in check['extended_candidates'] if c['fs_hz']==check['confirmed_fs_hz'])
                peers.append(selected['full_peaks'][0]['measured_hz']*60)
        if not peers:
            result['consistency_evidence']='No independently supported peer speed available; no RPM borrowed'
            continue
        # Healthy recordings at DIFFERENT loads define a broad range only.
        # Fault peers at the SAME load use a declared +/-30 RPM tolerance.
        low,high = (min(peers)-30,max(peers)+30) if healthy else (float(np.median(peers))-30,float(np.median(peers))+30)
        for c in result['extended_candidates']:
            derived = c['full_peaks'][0]['measured_hz']*60
            c['peer_consistency']={'derived_rpm':derived,'peer_rpm_min':min(peers),
                                   'peer_rpm_max':max(peers),'allowed_min_rpm':low,
                                   'allowed_max_rpm':high,'consistent':bool(low <= derived <= high)}
        result['consistency_evidence']=f"Supporting peer-only check: independently measured speeds={','.join(f'{p:.2f}' for p in peers)} RPM; allowed={low:.2f}..{high:.2f} RPM; no effect on Fs decision"


def make_figure(rows, results, root, out, anonymous=False):
    chosen=[]
    for healthy in (True,False):
        matches=[i for i,(row,r) in enumerate(zip(rows,results))
                 if (str(row.get('class_index',row.get('class',''))).lower() in ('0','healthy','normal'))==healthy
                 and str(row.get('hp',row.get('load_hp',''))) in ('0','0.0') and r.get('extended_candidates')]
        if not matches:
            raise ValueError('Figure needs healthy and faulty 0 HP recordings with usable data')
        chosen.append(matches[0])
    fig,axes=plt.subplots(2,2,figsize=(7,5.3),constrained_layout=True)
    for column,index in enumerate(chosen):
        row,result=rows[index],results[index]
        x=loadmat(safe_path(root,row['_file']),variable_names=[result['de_key']])[result['de_key']].reshape(-1)
        confirmed=result.get('confirmed_fs_hz')
        candidates=sorted(result['extended_candidates'],key=lambda c:c['fs_hz']!=confirmed) if confirmed else result['extended_candidates']
        for axis,c in zip(axes[:,column],candidates[:2]):
            f,a=spectrum(x[:c['segment_samples']],c['fs_hz'])
            visible=f<=200
            axis.plot(f[visible],a[visible],lw=.8,color='#155e75',label='Hann FFT amplitude')
            axis.set_yscale('log')
            for k,p in enumerate(c['segments'][0]['peaks'][:3],1):
                axis.axvline(k*c['segments'][0]['shaft_hz'],ls='--',lw=.8,color='#9a3412',label='Shaft 1x/2x/3x' if k==1 else None)
                axis.plot(p['measured_hz'],np.interp(p['measured_hz'],f,a),'o',ms=4,color='#7e22ce',label='Measured dominant peaks' if k==1 else None)
            fundamental=c['segments'][0]['fundamental']
            axis.axvline(c['segments'][0]['shaft_hz']/4,color='#64748b',ls=':',lw=.9,label='Quarter-shaft test')
            lowest=fundamental['lowest_prominent_above_dc_hz']
            lowest_text=f'{lowest:.3f} Hz' if lowest is not None else 'none'
            axis.text(.98,.03,f"E(fr/4)/E(fr)={fundamental['quarter_energy_ratio']:.4g}\nE(4fr)/E(fr)={fundamental['four_energy_ratio']:.4g}\nLowest prominent line: {lowest_text}",
                      transform=axis.transAxes,ha='right',va='bottom',fontsize=6.5,
                      bbox={'facecolor':'white','alpha':.9,'edgecolor':'#cbd5e1','pad':3})
            label=row['report_id'] if anonymous else Path(row['_file']).name
            verdict=('supported' if c['fs_hz']==confirmed else 'rejected') if confirmed else 'UNRESOLVED'
            rpm=f"RPM={result['rpm']:g}" if result.get('rpm') else f"speed estimate={c['speed_peak_hz']*60:.2f} RPM"
            maximum=max(float(a[visible].max()),1e-12)
            axis.set(xlim=(0,200),ylim=(maximum*1e-5,maximum*2),
                     xlabel='Frequency (Hz under candidate Fs)',ylabel='Amplitude (source units; log scale)',
                     title=f"{'Healthy' if column==0 else 'Faulty'}: {label}; {rpm}\nFs={c['fs_hz']} Hz; {verdict}; T={c['segment_seconds']:.3f} s")
            axis.title.set_fontsize(8)
            axis.xaxis.label.set_fontsize(8); axis.yaxis.label.set_fontsize(8)
            axis.set_xticks([0,50,100,150,200])
            axis.legend(fontsize=6.5,loc='upper right'); axis.grid(alpha=.2); axis.tick_params(labelsize=7)
    fig.suptitle('D3 - equal-duration hypotheses; conditional physical evidence',fontsize=9)
    fig.savefig(out/'fs_evidence.png',dpi=300)
    plt.close(fig)


def safe_path(root,value):
    path=(root/value).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError('Manifest path must remain inside data directory')
    return path


REPORT_PARAGRAPH = ('Sampling-rate hypotheses were assessed independently for each drive-end recording. Equal-duration, '
    'mean-detrended Hann spectra were compared against RPM/60 shaft harmonics and tested for prominent quarter-shaft '
    'components and a missing fundamental. Full-record FFTs supplied first-to-fifth-harmonic errors, Fs/N tolerances '
    'and local prominence; relative selection required twofold advantages in error and prominence. When RPM was absent, '
    'stable peaks were sought within the declared motor-speed range. Welch spectra supplied 99.9% energy roll-off, '
    'and N/Fs supplied duration. Both depend on the candidate rate and were treated as diagnostics, not independent '
    'timing proof. Cross-recording speeds were supporting checks only. Healthy and faulty rates were not assumed equal; '
    'competing evidence retained empty confirmed-rate fields.')


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--manifest',type=Path,default=Path('data/recordings.csv'))
    parser.add_argument('--data-dir',type=Path,default=Path('data/raw'))
    parser.add_argument('--out',type=Path,default=Path('output/d3'))
    parser.add_argument('--duration',type=float,default=10,help='Maximum equal seconds per hypothesis; capped per recording')
    parser.add_argument('--candidates',type=int,nargs='+',default=[12000,48000])
    parser.add_argument('--rpm-range',type=float,nargs=2,default=[1720,1800],metavar=('LOW','HIGH'))
    parser.add_argument('--margin',type=float,default=2,help='Required advantage in BOTH summed error and prominence')
    parser.add_argument('--publish-dir',type=Path,help='Optional anonymized evidence directory for Git')
    args=parser.parse_args(argv)
    if not np.isfinite(args.duration) or args.duration<=0 or len(args.candidates)<2 or any(fs<12000 for fs in args.candidates) or len(set(args.candidates))!=len(args.candidates):
        parser.error('Need finite positive duration and at least two distinct rates >=12000')
    if not all(np.isfinite(args.rpm_range)) or not 0<args.rpm_range[0]<args.rpm_range[1] or not np.isfinite(args.margin) or args.margin<1:
        parser.error('Need ordered positive RPM bounds and finite margin >=1')
    args.out.mkdir(parents=True,exist_ok=True)
    if args.manifest.exists():
        frame=pd.read_csv(args.manifest,dtype=str,keep_default_na=False)
        file_column=next((name for name in ('file_name','file','path','filename') if name in frame),None)
        if file_column is None:
            raise ValueError('Manifest needs file_name, file, path or filename')
        rows=frame.to_dict('records')
    else:
        print('WARNING: manifest absent; scanning MAT contents; class/load unknown')
        rows=[{'file_name':p.relative_to(args.data_dir).as_posix(),'class':'unknown','load_hp':'unknown'} for p in sorted(args.data_dir.rglob('*.mat'))]
        file_column='file_name'
    if not rows:
        raise ValueError('No recordings found')
    results=[]
    for i,row in enumerate(rows,1):
        row['_file']=row[file_column]
        row['report_id']=f'R{i:02d}'
        try:
            result={'status':'ready',**discover(safe_path(args.data_dir,row['_file']),row)}
        except (ValueError,OSError,NotImplementedError,TypeError,IndexError) as exc:
            result={'status':'invalid_file','reason':str(exc),'n_samples':0}
        result['file']=row['_file']
        results.append(result)
    lengths=[r['n_samples'] for r in results if r['status']=='ready']
    if not lengths:
        raise ValueError('No valid DE recordings')
    # Reproduce v1's exact baseline, rather than assuming an expected rate table.
    legacy_seconds=min(2,float(np.floor(min(lengths)/max(args.candidates))))
    if legacy_seconds<1:
        raise ValueError('Less than one second under all hypotheses')
    for row,result in zip(rows,results):
        if result['status']!='ready':
            continue
        try:
            x=np.asarray(loadmat(result['path'],variable_names=[result['de_key']])[result['de_key']]).reshape(-1)
            if np.iscomplexobj(x) or not np.isfinite(x).all():
                raise ValueError('DE samples must be finite and real')
            old=compare(x,result['rpm'],args.candidates,legacy_seconds) if result['rpm'] else {'status':'missing_rpm','confirmed_fs_hz':None}
            if old.get('candidates'):
                try:
                    secondary_checks(x,old,row,legacy_seconds)
                except ValueError as exc:
                    old['secondary_warning']=str(exc)
            checks=extended_candidates(x,result['rpm'],args.candidates,args.duration,args.rpm_range)
            rate,status,basis=choose_extended(old,checks,result['rpm'],args.margin)
            result.update(status=status,confirmed_fs_hz=rate,decision_basis=basis,
                          old_status=old['status'],old_fs_hz=old['confirmed_fs_hz'],
                          legacy_candidates=old.get('candidates',[]),extended_candidates=checks,
                          rpm_range=args.rpm_range,shaft_hz=result['rpm']/60 if result['rpm'] else None)
            if old.get('confirmed_fs_hz') and old['confirmed_fs_hz']!=rate:
                print('*** CHANGED PREVIOUSLY ACCEPTED RATE: '+row['_file']+' ***',flush=True)
            print(f"{row['_file']:<30} {str(rate or 'unresolved'):>10} Hz  {status}",flush=True)
        except (ValueError,OSError,TypeError) as exc:
            result.update(status='invalid_signal',reason=str(exc),confirmed_fs_hz=None)
    peer_checks(rows,results)
    for row,result in zip(rows,results):
        chosen=next((c for c in result.get('extended_candidates',[]) if c['fs_hz']==result.get('confirmed_fs_hz')),None)
        row.update(confirmed_fs_hz=result.get('confirmed_fs_hz') or '',fs_status=result['status'],
                   fs_evidence=evidence_text(result),decision_basis=result.get('decision_basis',result.get('reason','')),
                   old_fs_status=result.get('old_status','invalid_file'),old_confirmed_fs_hz=result.get('old_fs_hz') or '',
                   previously_accepted_changed=bool(result.get('old_fs_hz') and result['old_fs_hz']!=result.get('confirmed_fs_hz')),
                   de_key_used=result.get('de_key',''),rpm_from_file=result.get('rpm') or '',
                   n_samples_checked=result['n_samples'],duration_s=chosen['full_duration_s'] if chosen else '',
                   rolloff_hz=chosen['rolloff_hz'] if chosen else '',
                   rolloff_cycles_per_sample=result['extended_candidates'][0]['rolloff_cycles_per_sample'] if result.get('extended_candidates') else '',
                   comparison_duration_s=result['extended_candidates'][0]['segment_seconds'] if result.get('extended_candidates') else '')
    clean=[{k:v for k,v in row.items() if k!='_file'} for row in rows]
    pd.DataFrame(clean).to_csv(args.out/'manifest_with_fs.csv',index=False,lineterminator='\n')
    details=[{k:v for k,v in r.items() if k!='path'} for r in results]
    (args.out/'candidate_details.json').write_text(json.dumps(details,indent=2,allow_nan=False),encoding='utf-8')
    caption='Figure D3. Healthy and faulty 0 HP drive-end spectra under supported and alternative rate hypotheses. Each recording uses equal seconds under both hypotheses; durations can differ between recordings. First segments are shown after mean removal and Hann windowing, with logarithmic amplitude axes. Dashed lines mark 1x/2x/3x; the dotted line marks quarter-shaft frequency; dots mark measured peaks. Insets report energy ratios and the lowest prominent line above excluded DC bins. Selection also uses full-record relative errors, speed-range stability or the conditional missing-fundamental model. Zero padding refines interpolation, not resolution.'
    (args.out/'figure_caption.txt').write_text(caption+'\n',encoding='utf-8')
    (args.out/'report_paragraph.txt').write_text(REPORT_PARAGRAPH+'\n',encoding='utf-8')
    try:
        make_figure(rows,results,args.data_dir,args.out)
    except ValueError as exc:
        print('FIGURE WARNING: '+str(exc))
    comparison=[]
    for row,r in zip(rows,results):
        if r.get('old_fs_hz') or not r.get('extended_candidates'):
            continue
        item={'file':row['_file'],'report_id':row['report_id'],'old_status':r['old_status'],
              'new_status':r['status'],'confirmed_fs_hz':r.get('confirmed_fs_hz') or ''}
        for c in r['extended_candidates']:
            prefix=str(c['fs_hz'])+'_'
            for key in ('summed_error_hz','geometric_prominence_ratio','error_advantage','prominence_advantage','speed_peak_hz','speed_spread_hz','speed_min_prominence_db','speed_range_stable','full_duration_s','rolloff_hz','lower_free_segments','quarter_line_segments'):
                item[prefix+key]=c[key]
            item[prefix+'quarter_energy_ratio']=c['segments'][0]['fundamental']['quarter_energy_ratio']
            item[prefix+'four_energy_ratio']=c['segments'][0]['fundamental']['four_energy_ratio']
        comparison.append(item)
    pd.DataFrame(comparison).to_csv(args.out/'remaining_six_comparison.csv',index=False,lineterminator='\n')
    summary=pd.DataFrame(clean).groupby(['class_index' if 'class_index' in clean[0] else 'class','fs_status','confirmed_fs_hz'],dropna=False).size().to_string()
    unresolved=[row for row in rows if not row['confirmed_fs_hz']]
    changed=[row for row in rows if row['previously_accepted_changed']]
    text='D3 EXTENDED CHECKS\nRates are conditional physical-model evidence, not measured clock timestamps.\n\n'+summary+'\n\nUNRESOLVED:\n'+'\n'.join(row['_file']+': '+row['decision_basis'] for row in unresolved)+'\n\nPreviously accepted rates changed: '+str(len(changed))+'\n'
    text+='Healthy and faulty recordings are decided independently; compare the per-class table above. No class-wide rate is assumed.\n'
    healthy_rates=sorted({row['confirmed_fs_hz'] for row in rows if str(row.get('class_index',row.get('class',''))).lower() in ('0','healthy','normal') and row['confirmed_fs_hz']})
    faulty_rates=sorted({row['confirmed_fs_hz'] for row in rows if str(row.get('class_index',row.get('class',''))).lower() not in ('0','healthy','normal','unknown') and row['confirmed_fs_hz']})
    text+=f'Supported healthy rates={healthy_rates}; supported faulty rates={faulty_rates}; supported sets differ={healthy_rates!=faulty_rates}. Unresolved recordings remain excluded from these sets.\n'
    text+='Roll-off and duration are derived under each candidate Fs and are not independent confirmations.\n'
    (args.out/'results_summary.txt').write_text(text,encoding='utf-8')
    print(text)
    instructions=f'''Run from the folder containing confirm_fs.py.
Verified environment: Python {sys.version.split()[0]}, numpy {np.__version__}, scipy {__import__('scipy').__version__}, pandas {pd.__version__}, matplotlib {matplotlib.__version__}.
Folder layout: confirm_fs.py, requirements-d3.txt, data/recordings.csv and data/raw/{{train,validation,final}}/*.mat.

Windows PowerShell:
  py -3.11 -m venv .venv
  .\\.venv\\Scripts\\python.exe -m pip install -r requirements-d3.txt
  .\\.venv\\Scripts\\python.exe confirm_fs.py --manifest data/recordings.csv --data-dir data/raw --out output/d3 --duration {args.duration:g} --candidates {' '.join(map(str,args.candidates))} --rpm-range {args.rpm_range[0]:g} {args.rpm_range[1]:g} --margin {args.margin:g}
Linux/macOS: use python3.11 to create .venv and .venv/bin/python in the last two commands.

Method and declared thresholds:
- Recompute v1 baseline using equal 2-second segments and its original three-harmonic criteria; preserve previously accepted rates unless contradicted. No per-file rate table is embedded.
- Extended equal-duration segments start at first/middle/last positions. Duration is capped by N/max(candidate Fs), to a common integer-sample grid. Segments can overlap and are repeatability checks, not independent replications.
- Full-record FFTs use all N samples under each hypothesis. Their durations differ; their unpadded tolerances are Fs/N. These full-record diagnostics are separate from the equal-duration comparison. Hann window and mean removal apply to both.
- Dominant 1x..5x peaks are searched within +/-5 Hz. Prominence is amplitude/local median within +/-5 Hz, excluding the +/-2/T main lobe. The geometric mean combines five amplitude ratios. A relative winner needs error advantage >=2 AND prominence advantage >=2 AND own-RPM 1x agreement within Fs/N. The error-sum separation must also exceed the larger summed Fs/N resolution budget, so ratios of interpolation-roundoff errors cannot create a winner. Thresholds are not relaxed for near misses.
- Missing fundamental: integrate amplitude-squared around fr/4, fr and 4fr with half-width max(1/T,0.25 Hz). A quarter line needs >=10 dB prominence and >=1% of shaft-band energy. The first-line model excludes 3/T Hz around DC and 2/T around the shaft; lower lines need >=10 dB prominence and >=10% of shaft-peak amplitude. Absence of lower lines can support a hypothesis but assumes those lines are not true sub-shaft vibration. Cage/structural components can violate that assumption.
- Missing RPM: the input task supplies the 1720-1800 RPM physical range. It also contains the own-recording RPM scalars in the selected files (no web speed/rate table is read). Candidate peaks must be local maxima inside that range, all three segments >=10 dB and drift <=max(0.1 Hz,1/T). A unique stable candidate is conditional on this motor-speed prior; if both qualify, leave Fs empty. No peer RPM is substituted.
- Welch nperseg=min(65536,N), Hann window, 50% overlap, constant detrending. f99.9 contains 99.9% of Welch energy. Its cycles/sample value is invariant under Fs changes. Energy above 6 kHz under a 48 kHz hypothesis does not independently prove 48 kHz.
- The 8-12 second flag is a stated approximately-10-second heuristic only. It cannot decide an ambiguous Fs. A selected rate can have a recording duration outside this range.
- Cross-recording checks run AFTER decisions. Healthy peers supply a broad measured-speed range across loads, expanded by 30 RPM. Fault peers use same-load measured 1x speeds and median +/-30 RPM. They never determine another recording's speed or rate.

Outputs: manifest_with_fs.csv; candidate_details.json (every measured peak/error/prominence); remaining_six_comparison.csv; fs_evidence.png at 300 dpi; figure_caption.txt; 100-130-word report_paragraph.txt; results_summary.txt.
Original manifest/rate metadata columns are retained for provenance and never used to choose Fs. Raw recordings and the input manifest are unchanged. Unresolved duration_s/rolloff_hz remain empty; BOTH candidate values are still reported in fs_evidence/JSON. No unresolved recording is resampled. No classifier training, tuning or final diagnosis evaluation is performed.
The local D3 package includes private metadata and omits raw MAT files. Share it only with the project team. The milestone report and submission use the same current analysis, including explicit unresolved D3 and physical D1 evidence; rebuild them with python tools/build_milestone1.py from the repository checkout.
'''
    (args.out/'run_instructions.txt').write_text(instructions,encoding='utf-8')
    if args.publish_dir:
        import hashlib
        target=args.publish_dir
        target.mkdir(parents=True,exist_ok=True)
        safe_fields=['report_id','hp','class_index','split','n_samples_checked','old_fs_status','old_confirmed_fs_hz','confirmed_fs_hz','fs_status','fs_evidence','decision_basis','previously_accepted_changed','duration_s','rolloff_hz','rolloff_cycles_per_sample','comparison_duration_s']
        pd.DataFrame(clean).reindex(columns=safe_fields).to_csv(target/'manifest_summary.csv',index=False,lineterminator='\n')
        pd.DataFrame(comparison).drop(columns='file',errors='ignore').to_csv(target/'six_recordings_comparison.csv',index=False,lineterminator='\n')
        detail_fields=['status','confirmed_fs_hz','decision_basis','old_status','old_fs_hz','rpm','n_samples','rpm_range','shaft_hz','legacy_candidates','extended_candidates','consistency_evidence']
        safe_details=[{'report_id':row['report_id'],'source_sha256':row.get('source_sha256',''),**{key:r[key] for key in detail_fields if key in r}} for row,r in zip(rows,results)]
        (target/'candidate_details.json').write_text(json.dumps(safe_details,indent=2,allow_nan=False),encoding='utf-8')
        for name in ('report_paragraph.txt','figure_caption.txt','run_instructions.txt'):
            (target/name).write_text((args.out/name).read_text(encoding='utf-8'),encoding='utf-8')
        try:
            make_figure(rows,results,args.data_dir,target,anonymous=True)
        except ValueError as exc:
            print('PUBLISHED FIGURE WARNING: '+str(exc))
        safe_text=text
        for row in rows:
            safe_text=safe_text.replace(row['_file'],row['report_id'])
        (target/'results_summary.txt').write_text(safe_text,encoding='utf-8')
        for path in target.iterdir():
            if path.is_file() and path.suffix in ('.txt','.md','.csv','.json'):
                path.write_text(path.read_text(encoding='utf-8-sig'),encoding='utf-8',newline='\n')
        hashes=[]
        for path in sorted(target.iterdir()):
            if path.is_file() and path.name!='SHA256SUMS.txt':
                hashes.append(hashlib.sha256(path.read_bytes()).hexdigest()+'  '+path.name)
        (target/'SHA256SUMS.txt').write_text('\n'.join(hashes)+'\n',encoding='utf-8',newline='\n')
    return results


if __name__=='__main__':
    main()
