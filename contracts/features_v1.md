# Draft feature contract v1 — awaiting A/B/C G0 approval

Input: exactly 2,048 finite drive-end acceleration samples, float32 little-endian, at 12,000 samples/second. Python may accumulate in float64; ESP32 uses float32. Output: the following 17 float32 values in this exact order. This is a proposal from the A hand-off, not a signed implementation contract.

| Index | Feature | Definition |
| --- | --- | --- |
| 1 | mean | `mean(x)` |
| 2 | standard deviation | `sqrt(mean((x-mean)^2))`, population form |
| 3 | RMS | `sqrt(mean(x^2))` |
| 4 | absolute peak | `max(abs(x))` |
| 5 | peak-to-peak | `max(x)-min(x)` |
| 6 | skewness | `m3/m2^(3/2)`, or 0 when `m2 <= 1e-12` |
| 7 | excess kurtosis | `m4/m2^2-3`, or 0 when `m2 <= 1e-12` |
| 8 | crest factor | peak / `max(RMS,1e-12)` |
| 9 | shape factor | RMS / `max(mean(abs(x)),1e-12)` |
| 10 | impulse factor | peak / `max(mean(abs(x)),1e-12)` |
| 11 | spectral centroid | `sum(f*P)/sum(P)`; zero if total power is at most `1e-12` |
| 12 | spectral spread | `sqrt(sum((f-centroid)^2*P)/sum(P))`; zero if total power is at most `1e-12` |
| 13 | spectral entropy | `-sum(p*log(p))/log(1024)`, with `0*log(0)=0` |
| 14 | dominant frequency | frequency of greatest power; first bin wins a tie; zero if total power is at most `1e-12` |
| 15 | low-band power | `sum(P)` for `0 < f < 1000 Hz` |
| 16 | mid-band power | `sum(P)` for `1000 <= f < 3000 Hz` |
| 17 | high-band power | `sum(P)` for `3000 <= f <= 6000 Hz` |

Here `m2`, `m3`, `m4` are means of centered powers. Apply the symmetric Hann window `0.5*(1-cos(2*pi*n/(N-1)))`, then an unnormalized 2,048-point real FFT. Exclude DC; include Nyquist. `P=real^2+imag^2`, `p=P/sum(P)`. Do not rescale the FFT or band powers implicitly.

For the ten synthetic windows, proposed per-feature comparison is `abs(ESP32-Python) <= max(1e-5, 1e-3*abs(Python))`; B may propose specific justified exceptions before G0 approval. Reject NaN/Inf. The Python reference is `ml/feature_reference.py`; golden raw payloads and expected outputs are in `fixtures/golden/`. B and C must explicitly approve this file and any later change via a versioned contract PR.
