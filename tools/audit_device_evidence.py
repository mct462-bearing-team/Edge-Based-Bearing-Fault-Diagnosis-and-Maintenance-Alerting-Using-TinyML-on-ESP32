"""Check actual Progress 2 experiments; this does not sign a project gate."""
import json
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from pc.common import EVIDENCE, ROOT, read_json, sha, write_json
from tools.progress2_acceptance import current_status


def audit():
    checks = {}
    failures = []
    def check(name, fn):
        try:
            fn()
            checks[name] = 'PASS'
        except (AssertionError, OSError, KeyError, ValueError) as exc:
            checks[name] = 'FAIL_OR_PENDING'
            message = exc.strerror if isinstance(exc, OSError) else str(exc)
            failures.append(name + ': ' + message)

    board = read_json(EVIDENCE / 'device_board.json')
    model = sha(ROOT / 'models/V1/model.tflite')
    def build_identity():
        build = read_json(EVIDENCE / 'firmware_build.json')
        assert board['execution'] == 'esp32' and board['model_sha256'] == model
        assert board['normalization_sha256'] == sha(ROOT / 'models/common/normalization_v1.json')
        elf = next(a for a in build['artifacts'] if a['path'].endswith('.elf'))
        assert board['firmware_elf_sha256'] == elf['sha256'] == sha(ROOT / elf['path'])
        for name, digest in build['source_hashes'].items():
            assert sha(ROOT / name) == digest, 'Firmware changed: ' + name
    check('same_physical_board_model_and_build', build_identity)

    def parity():
        p = read_json(EVIDENCE / 'esp32_parity_summary.json')
        assert p['execution'] == 'esp32' and p['board_id'] == board['board_id']
        assert p['model_sha256'] == model and p['windows'] == p['same_class_windows'] == 20
        assert p['passed'] and p['all_features_pass']
        assert p['feature_us']['n'] == p['inference_us']['n'] == 20
        pointer = read_json(ROOT / 'runs/device/latest.json')
        folder = ROOT / pointer['relative_capture_dir']
        export = read_json(folder / pointer['export'])
        assert export['serial_capture_sha256'] == sha(folder / 'serial.log')
        assert export['board']['firmware_elf_sha256'] == board['firmware_elf_sha256']
    check('genuine_20_window_parity_and_timer_capture', parity)

    def run_identity(s):
        assert s['execution'] == 'esp32' and s['timing_source'] == 'ESP32 device timer'
        assert s['board_id'] == board['board_id'] and s['model_sha256'] == model
        assert s['firmware_elf_sha256'] == board['firmware_elf_sha256']
        assert s['final_waveform_reads'] == 0 and s['invalid_results'] == 0
        assert s['feature_time_us']['n'] == s['inference_time_us']['n'] == s['statuses']['OK']
        for name, digest in s['source_hashes'].items():
            assert sha(ROOT / name) == digest, 'Run source changed: ' + name

    def clean():
        s = read_json(EVIDENCE / 'device_clean_summary.json');run_identity(s)
        assert s['statuses'] == dict(OK=236, MISSING=0, REJECTED=0)
        assert s['matches_pc_baseline'] and s['confusion_matrix'] == read_json(EVIDENCE / 'v1_validation.json')['confusion_matrix']
        assert s['device_counters']['accepted_unique'] == 236
    check('full_236_window_device_validation', clean)

    def faults():
        s = read_json(EVIDENCE / 'device_faults_summary.json');run_identity(s)
        assert s['statuses'] == dict(OK=17, MISSING=1, REJECTED=2)
        assert s['duplicate_results'] >= 1 and s['out_of_order_receipts'] >= 1
        c = s['device_counters']
        assert c['next_seq'] == 20 and c['accepted_unique'] == 17 and c['missing_final'] == 3
        assert c['incomplete'] >= 1 and c['corrupted'] >= 1 and c['queue_drops'] == 0
        online = [e['online'] for e in s['status_events']]
        assert False in online and online[-1] is True
    check('real_packet_faults_LWT_and_recovery', faults)

    def alert():
        s = read_json(EVIDENCE / 'device_alert_summary.json');run_identity(s)
        assert s['statuses'] == dict(OK=118, MISSING=0, REJECTED=0)
        a = s['alert_test']
        assert a['healthy_windows'] == a['fault_windows'] == 59
        assert a['false_alert_windows'] == a['false_alert_transitions'] == 0
        assert not a['missed_alert'] and a['delay_windows'] == 3 and a['delay_seconds_actual'] > 0
    check('real_healthy_to_fault_alert_experiment', alert)
    result = dict(scope='progress2_device_experiments', passed=not failures,
                  checks=checks, failures=failures, board_id=board['board_id'],
                  model_sha256=model, firmware_elf_sha256=board['firmware_elf_sha256'],
                  contract_approval='PENDING', source_rate_acceptance='PENDING',
                  physical_board_photo='PENDING', project_gate_signed=False,
                  final_waveform_reads=0)
    result.update(current_status())
    write_json(EVIDENCE / 'audit_device.json', result)
    return result


if __name__ == '__main__':
    result = audit()
    print(json.dumps(result, indent=2))
    raise SystemExit(0 if result['passed'] else 1)
