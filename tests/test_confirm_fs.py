"""Known-rate signals test the diagnostic without relying on CWRU web labels."""
import numpy as np
import pandas as pd
import pytest
from scipy.io import savemat

from confirm_fs import compare, discover, main, safe_path, extended_candidates, choose_extended


def signal(fs, harmonics=3, weak_first=False):
    t = np.arange(196608)/fs
    first = 2 if weak_first else 1
    x = sum(np.sin(2*np.pi*30*k*t)/k for k in range(first, harmonics+1))
    return x + np.random.default_rng(462).normal(0, .001, len(t))


@pytest.mark.parametrize('fs', [12000, 48000])
def test_recovers_known_clock_with_equal_seconds(fs):
    result = compare(signal(fs), 1800, [12000, 48000], 2)
    assert result['confirmed_fs_hz'] == fs
    assert result['status'] == 'confirmed_by_harmonic_model'
    assert [c['segment_seconds'] for c in result['candidates']] == [2, 2]
    assert [c['segment_samples'] for c in result['candidates']] == [24000, 96000]
    assert all(len(c['segments']) == 3 for c in result['candidates'])


def test_rich_harmonics_retain_both_possible_rates():
    result = compare(signal(48000, harmonics=12), 1800, [12000, 48000], 2)
    assert result['status'] == 'ambiguous'
    assert result['confirmed_fs_hz'] is None


def test_one_competing_segment_vetoes_a_repeated_winner():
    x = signal(48000)
    # Rich harmonics occur only at the start: a single competing segment must
    # not be hidden by majority voting at the other rate.
    t = np.arange(24000)/48000
    x[:24000] += sum(np.sin(2*np.pi*30*k*t)/k for k in range(4, 13))
    result = compare(x, 1800, [12000, 48000], 2)
    assert result['candidates'][0]['pass_count'] == 1
    assert result['candidates'][1]['pass_count'] >= 2
    assert result['status'] == 'ambiguous'


def test_weak_first_harmonic_can_use_second_and_third():
    result = compare(signal(12000, weak_first=True), 1800, [12000, 48000], 2)
    assert result['confirmed_fs_hz'] == 12000


def test_noise_and_nonfinite_values_are_not_confirmation():
    x = np.random.default_rng(462).normal(size=196608)
    assert compare(x, 1800, [12000, 48000], 2)['confirmed_fs_hz'] is None
    x[0] = np.nan
    with pytest.raises(ValueError, match='finite'):
        compare(x, 1800, [12000, 48000], 2)
    with pytest.raises(ValueError, match='RPM'):
        compare(signal(12000), 0, [12000, 48000], 2)


def test_multiple_channels_require_explicit_selection_and_own_rpm(tmp_path):
    path = tmp_path/'invented.mat'
    savemat(path, {'X001_DE_time': np.ones(100), 'X002_DE_time': np.ones(200),
                   'X001RPM': 1800})
    with pytest.raises(ValueError, match='multiple DE'):
        discover(path, {})
    result = discover(path, {'channel_key': 'X002_DE_time'})
    assert result['n_samples'] == 200
    assert result['rpm'] is None  # Never use X001RPM for the selected X002.


def test_end_to_end_keeps_missing_rows_and_does_not_modify_input(tmp_path):
    data = tmp_path/'data'
    data.mkdir()
    savemat(data/'invented_healthy.mat', {'X001_DE_time': signal(48000), 'X001RPM': 1800})
    savemat(data/'invented_fault.mat', {'X002_DE_time': signal(12000), 'X002RPM': 1800})
    savemat(data/'no_rpm.mat', {'X003_DE_time': np.ones(196608)})
    manifest = tmp_path/'manifest.csv'
    pd.DataFrame([
        {'file': 'invented_healthy.mat', 'class_index': 0, 'load_hp': 0},
        {'file': 'invented_fault.mat', 'class_index': 1, 'load_hp': 0},
        {'file': 'no_rpm.mat', 'class_index': 0, 'load_hp': 1},
        {'file': 'absent.mat', 'class_index': 0, 'load_hp': 2},
    ]).to_csv(manifest, index=False)
    before = manifest.read_bytes()
    out = tmp_path/'out'
    main(['--manifest', str(manifest), '--data-dir', str(data), '--out', str(out)])
    frame = pd.read_csv(out/'manifest_with_fs.csv', keep_default_na=False)
    assert len(frame) == 4
    assert frame['fs_status'].tolist() == ['confirmed_by_harmonic_model',
                                          'confirmed_by_harmonic_model',
                                          'missing_rpm_unresolved', 'invalid_file']
    assert frame['confirmed_fs_hz'].tolist() == ['48000', '12000', '', '']
    assert frame['fs_evidence'].str.len().min() > 10
    assert frame['comparison_duration_s'].tolist() == ['4.096', '4.096', '4.096', '']
    assert manifest.read_bytes() == before
    assert (out/'fs_evidence.png').stat().st_size > 10000
    assert 100 <= len((out/'report_paragraph.txt').read_text().split()) <= 130


def test_paths_cannot_escape_raw_directory(tmp_path):
    with pytest.raises(ValueError, match='inside data'):
        safe_path(tmp_path, '../private.mat')
