import numpy as np
import pytest
from ml.sampling_rate import candidate_evidence


def synthetic(fs, harmonics=8):
    rpm = 1800
    n = np.arange(65536)
    x = sum(np.sin(2*np.pi*h*(rpm/60/fs)*n)/h for h in range(1,harmonics+1))
    return x + np.random.default_rng(462).normal(0,.001,len(n)), rpm


@pytest.mark.parametrize('fs', [12000,48000])
def test_known_rate_harmonics(fs):
    x,rpm=synthetic(fs)
    result=candidate_evidence(x,rpm)
    assert result['status']=='signal_supported'
    assert result['supported_fs_hz']==fs


def test_harmonic_alias_remains_ambiguous():
    x,rpm=synthetic(48000,32)
    result=candidate_evidence(x,rpm)
    assert result['status']=='ambiguous'
    assert result['supported_fs_hz'] is None


def test_no_clock_reference_is_not_confirmation():
    x,rpm=synthetic(12000)
    with pytest.raises(ValueError): candidate_evidence(x,0)
    with pytest.raises(ValueError): candidate_evidence(x[:100],rpm)
    x[0]=np.nan
    with pytest.raises(ValueError): candidate_evidence(x,rpm)


def test_noise_does_not_establish_a_rate():
    result=candidate_evidence(np.random.default_rng(462).normal(size=65536),1800)
    assert result['status']=='unsupported'
    assert result['supported_fs_hz'] is None
