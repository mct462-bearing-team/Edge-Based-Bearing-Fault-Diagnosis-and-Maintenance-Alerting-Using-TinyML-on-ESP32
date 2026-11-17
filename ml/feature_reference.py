"""Provisional 17-feature reference; B and C must approve the G0 contract."""

import numpy as np

FEATURE_NAMES = (
    "mean", "std", "rms", "absolute_peak", "peak_to_peak", "skewness",
    "excess_kurtosis", "crest_factor", "shape_factor", "impulse_factor",
    "spectral_centroid_hz", "spectral_spread_hz", "spectral_entropy",
    "dominant_frequency_hz", "low_band_power", "mid_band_power",
    "high_band_power",
)
N = 2048
FS = 12000
EPS = 1e-12


def features(samples):
    """Return ordered float32 features for one finite, raw 2048-sample window."""
    x = np.asarray(samples, dtype=np.float32)
    if x.shape != (N,) or not np.isfinite(x).all():
        raise ValueError("expected exactly 2048 finite samples")
    x = x.astype(np.float64)
    mu = x.mean()
    d = x - mu
    m2 = np.mean(d ** 2)
    m3 = np.mean(d ** 3)
    m4 = np.mean(d ** 4)
    rms = np.sqrt(np.mean(x ** 2))
    peak = np.max(np.abs(x))
    avg_abs = np.mean(np.abs(x))
    spectrum = np.fft.rfft(x * np.hanning(N))
    power = np.abs(spectrum[1:]) ** 2  # exclude DC, include Nyquist
    freq = np.fft.rfftfreq(N, 1 / FS)[1:]
    total = power.sum()
    prob = power / total if total > EPS else np.zeros_like(power)
    centroid = np.sum(freq * prob)
    spread = np.sqrt(np.sum((freq - centroid) ** 2 * prob))
    nonzero = prob > 0
    entropy = -np.sum(prob[nonzero] * np.log(prob[nonzero])) / np.log(N // 2)
    result = np.asarray([
        mu, np.sqrt(m2), rms, peak, x.max() - x.min(),
        m3 / m2 ** 1.5 if m2 > EPS else 0.0,
        m4 / m2 ** 2 - 3.0 if m2 > EPS else 0.0,
        peak / max(rms, EPS), rms / max(avg_abs, EPS),
        peak / max(avg_abs, EPS), centroid, spread, entropy,
        freq[np.argmax(power)] if total > EPS else 0.0,
        power[(freq > 0) & (freq < 1000)].sum(),
        power[(freq >= 1000) & (freq < 3000)].sum(),
        power[(freq >= 3000) & (freq <= 6000)].sum(),
    ], dtype=np.float32)
    if not np.isfinite(result).all():
        raise ValueError("non-finite feature")
    return result
