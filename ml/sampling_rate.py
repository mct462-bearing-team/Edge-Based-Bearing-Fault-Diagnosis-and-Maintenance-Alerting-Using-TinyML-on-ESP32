"""RPM-anchored candidate-rate consistency checks, with explicit ambiguity.

This is not a timestamp measurement. A supported rate is conditional on the
observed harmonic family being shaft-synchronous and the 12/48 kHz candidate set.
Strong support for both candidates must never be resolved by choosing a winner.
"""
import numpy as np
from scipy.signal import periodogram

CANDIDATE_RATES = (12000, 48000)
HARMONICS = tuple(range(1, 9))


def candidate_evidence(samples, rpm, rates=CANDIDATE_RATES):
    x = np.asarray(samples, dtype=np.float64).reshape(-1)
    if x.size < 12288 or not np.isfinite(x).all():
        raise ValueError('Need at least 12288 finite samples for three blocks')
    if not np.isfinite(rpm) or rpm <= 0:
        raise ValueError('A positive independently supplied RPM is required')
    if any(fs <= 0 for fs in rates):
        raise ValueError('Candidate rates must be positive')
    block_length = len(x) // 3
    spectra = []
    for block in range(3):
        segment = x[block*block_length:(block+1)*block_length]
        nfft = 1 << int(np.ceil(np.log2(max(262144, block_length))))
        frequency, power = periodogram(segment, fs=1.0, window='hann', nfft=nfft)
        spectra.append((frequency, power))
    candidates = []
    for fs in rates:
        fr = rpm / 60.0 / fs
        blocks = []
        for frequency, power in spectra:
            prominences = []
            for harmonic in HARMONICS:
                target = harmonic * fr
                search = np.abs(frequency-target) <= max(2/block_length, target*.012)
                background = ((np.abs(frequency-target) < fr*.4) &
                              (np.abs(frequency-target) > max(4/block_length, target*.04)))
                if not search.any() or not background.any():
                    raise ValueError('Insufficient frequency resolution for RPM reference')
                peak = max(float(power[search].max()), 1e-30)
                floor = max(float(np.median(power[background])), 1e-30)
                prominences.append(float(10*np.log10(peak/floor)))
            blocks.append({'harmonic_prominence_db': prominences,
                           'supported_harmonics': sum(v >= 10 for v in prominences)})
        # No class label, load or expected rate is used in this decision.
        supported = all(b['supported_harmonics'] >= 6 for b in blocks)
        candidates.append({'candidate_fs_hz': int(fs), 'blocks': blocks,
                           'supported': supported,
                           'min_supported_harmonics': min(b['supported_harmonics'] for b in blocks)})
    accepted = [c['candidate_fs_hz'] for c in candidates if c['supported']]
    status = 'signal_supported' if len(accepted) == 1 else ('ambiguous' if accepted else 'unsupported')
    return {'status': status, 'supported_fs_hz': accepted[0] if len(accepted) == 1 else None,
            'rpm_reference': float(rpm), 'block_length_samples': block_length,
            'candidate_rates_hz': list(rates), 'candidates': candidates,
            'assumptions': 'Shaft-synchronous harmonic family; correct RPM; candidates limited to 12/48 kHz. Not a direct timebase measurement.'}
