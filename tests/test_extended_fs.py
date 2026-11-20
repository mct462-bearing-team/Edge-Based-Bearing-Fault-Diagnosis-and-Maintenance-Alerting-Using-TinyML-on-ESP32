"""Sampling hypotheses must not be decided by circular duration/bandwidth clues."""
import numpy as np
import pytest

from confirm_fs import extended_candidates, choose_extended, measure_line


def harmonic_record(n=196608, harmonics=12, shaft=29.5):
    t=np.arange(n)/48000
    x=sum(np.sin(2*np.pi*shaft*k*t)/k for k in range(1,harmonics+1))
    return x+np.random.default_rng(462).normal(0,.001,n)


def test_missing_rpm_and_two_stable_speed_candidates_stay_unresolved():
    # The two hypotheses imply 10 versus 40 seconds; that plausible duration
    # must not decide the rate when both contain stable physical-range peaks.
    candidates=extended_candidates(harmonic_record(480000),None,[12000,48000],10,[1720,1800])
    rate,status,_=choose_extended({'confirmed_fs_hz':None},candidates,None)
    assert all(c['speed_range_stable'] for c in candidates)
    assert rate is None
    assert status=='missing_rpm_unresolved'
    assert [c['full_duration_s'] for c in candidates]==[40,10]
    assert [c['duration_near_10s'] for c in candidates]==[False,True]
    assert candidates[1]['rolloff_hz']==4*candidates[0]['rolloff_hz']
    assert candidates[1]['rolloff_cycles_per_sample']==candidates[0]['rolloff_cycles_per_sample']


def test_missing_fundamental_model_is_explicitly_conditional():
    # Twenty-four real harmonics let BOTH hypotheses align all five peaks.
    # The extra first-line assumption, rather than a tiny error ratio, decides.
    candidates=extended_candidates(harmonic_record(harmonics=24),1770,[12000,48000],4,[1720,1800])
    rate,status,basis=choose_extended({'confirmed_fs_hz':None},candidates,1770)
    assert candidates[0]['quarter_line_segments']==3
    assert candidates[1]['quarter_line_segments']==0
    assert rate==48000
    assert status=='confirmed_by_missing_fundamental_model'
    assert 'conditional' in basis


def test_full_record_resolution_is_not_the_zero_padded_bin_spacing():
    x=harmonic_record()
    candidates=extended_candidates(x,1800,[12000,48000],4,[1720,1800])
    for c in candidates:
        assert c['full_peaks'][0]['resolution_hz']==c['fs_hz']/len(x)
        assert c['segment_seconds']==4
        assert c['segment_samples']==4*c['fs_hz']


def test_near_twofold_error_margin_is_not_rounded_up():
    # A strong prominence advantage cannot override a failed error margin.
    a={'fs_hz':12000,'summed_error_hz':7.1,'geometric_prominence_ratio':120,
       'full_peaks':[{'within_one_bin':True,'resolution_hz':.1}],'quarter_dominates_segments':0,
       'lower_free_segments':0,'quarter_line_segments':0}
    b={**a,'fs_hz':48000,'summed_error_hz':13.9,'geometric_prominence_ratio':3.6}
    rate,status,_=choose_extended({'confirmed_fs_hz':None},[a,b],1748)
    assert 1.95 < a['error_advantage'] < 2
    assert a['prominence_advantage'] > 30
    assert rate is None
    assert status=='ambiguous_extended_checks'


def test_new_contradiction_flags_an_old_rate_instead_of_silently_replacing():
    a={'fs_hz':12000,'summed_error_hz':.1,'geometric_prominence_ratio':100,
       'full_peaks':[{'within_one_bin':True,'resolution_hz':.1}],'quarter_dominates_segments':0,
       'lower_free_segments':3,'quarter_line_segments':0}
    b={**a,'fs_hz':48000,'summed_error_hz':10,'geometric_prominence_ratio':2}
    rate,status,_=choose_extended({'confirmed_fs_hz':48000,'status':'confirmed_by_harmonic_model'},[a,b],1800)
    assert rate is None
    assert status=='contradictory_new_evidence'


def test_monotonic_band_edge_is_not_a_detected_spectral_line():
    f=np.arange(0,100,.01)
    result=measure_line(f,1+f,29,1,10)
    assert not result['local_peak_found']
