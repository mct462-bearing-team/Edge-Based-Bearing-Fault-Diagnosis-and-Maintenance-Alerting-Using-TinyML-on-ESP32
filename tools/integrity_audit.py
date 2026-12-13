"""Fail closed: PC evidence can pass --scope pc; hardware scope stays blocked."""
import argparse
import csv
import json
from pathlib import Path
import sqlite3
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from ml.feature_reference import FEATURE_NAMES,features
from ml.normalization import fit_normalization
from pc.common import EVIDENCE,PREP,PRIVATE,ROOT,read_json,sha,write_json
from pc.protocol import HEADER,runtime_uuid
from tools.progress2_acceptance import current_status


def audit(scope='pc'):
    checks={};failures=[]
    def check(name,fn):
        try:
            fn();checks[name]='PASS'
        except (AssertionError,ValueError,KeyError,OSError) as exc:
            checks[name]='FAIL';failures.append(name+': '+str(exc))
    def provenance():
        p=read_json(EVIDENCE/'preparation_summary.json')
        assert p['source_manifest_sha256']==sha(ROOT/'data/recordings.csv'),'Original manifest changed'
        assert p['final_waveform_reads']==0 and p['loaded_hp']==[0,1,2],'Final data access'
        assert p['source_rate_acceptance_pending'],'Provisional evidence was promoted'
        assert p['preparation_code_sha256']==sha(ROOT/'ml/prepare.py'),'Preparation code changed; rebuild'
        assert p['total_windows']=={'train':442,'validation':236,'final':237},'Counts differ from declared Progress 1 scenario'
        assert not (PREP/'final_windows.npy').exists(),'Unapproved final preparation'
        rows=list(csv.DictReader((PREP/'master_manifest.csv').open(encoding='utf-8')))
        assert len(rows)==16
        for r in rows:
            if int(r['class_index'])==0:assert r['confirmed_fs_hz']=='' and r['fs_status']=='PROVISIONAL_48K_NOT_CONFIRMED'
            if r['split']=='final':assert r['execution']=='DEFERRED_G6_METADATA_ONLY'
        for split in ('train','validation'):
            for kind in ('windows','features'):
                assert sha(PREP/f'{split}_{kind}.npy')==p['private_artifact_hashes'][f'{split}_{kind}']
            raw=np.load(PREP/f'{split}_windows.npy',allow_pickle=False);f=np.load(PREP/f'{split}_features.npy',allow_pickle=False)
            assert np.array_equal(f,np.stack([features(w) for w in raw])),'Feature cache mismatch'
    check('split_rate_policy_and_source_integrity',provenance)
    def norm():
        n=read_json(ROOT/'models/common/normalization_v1.json');m=read_json(ROOT/'models/V1/model_manifest.json')
        a=np.load(PREP/'train_features.npy',allow_pickle=False);mean,std=fit_normalization(a)
        assert n['fit_hp']==[0,1] and n['fit_split']=='train' and n['feature_names']==list(FEATURE_NAMES)
        assert np.array_equal(mean,np.array(n['mean'],dtype=np.float32)) and np.array_equal(std,np.array(n['std'],dtype=np.float32))
        assert n['training_features_sha256']==sha(PREP/'train_features.npy')
        assert n['preparation_id']==read_json(EVIDENCE/'preparation_summary.json')['preparation_id']
        assert m['normalization_sha256']==sha(ROOT/'models/common/normalization_v1.json')
        assert m['training_code_sha256']==sha(ROOT/'ml/train_v1.py'),'Training code changed; rebuild'
        assert m['model_sha256']==sha(ROOT/'models/V1/model.tflite')==sha(ROOT/'models/V1/v1_fp32.tflite')
        assert m['deployed_flash_bytes'] is None and m['esp32_inference_time_us'] is None
    check('train_only_normalization_and_model_hash',norm)
    def replay():
        baseline=read_json(EVIDENCE/'v1_validation.json')
        for mode in ('clean','faults','alert'):
            s=read_json(EVIDENCE/f'host_{mode}_summary.json')
            assert s['execution']=='host_simulation' and s['final_waveform_reads']==0
            assert s['model_sha256']==baseline['model_sha256']
            assert s['source_hashes'],'Run source hashes missing'
            for name,value in s['source_hashes'].items():assert sha(ROOT/name)==value,'Run code/constants changed: '+name
        clean=read_json(EVIDENCE/'host_clean_summary.json')
        assert clean['matches_pc_baseline'] and clean['statuses']=={'OK':236,'MISSING':0,'REJECTED':0}
        assert clean['confusion_matrix']==baseline['confusion_matrix']
        fault=read_json(EVIDENCE/'host_faults_summary.json')
        assert fault['duplicate_results']>=1 and fault['out_of_order_receipts']>=1
        assert any(s['online'] is False for s in fault['status_events']) and fault['status_events'][-1]['online'] is True
    check('host_integration_and_fault_accounting',replay)
    def privacy():
        # Only select successful runs represented in published summaries.
        published={read_json(EVIDENCE/f'host_{m}_summary.json')['run_id'] for m in ('clean','faults','alert')}
        for folder in (ROOT/'runs/progress2').glob('*'):
            if not (folder/'outcomes.json').exists():continue
            out=read_json(folder/'outcomes.json')
            if out['run_id'] not in published:continue
            plan=read_json(folder/'schedule.json')
            assert all(set(w)=={'run_id','window_id','seq'} for w in plan['windows'])
            for w in plan['windows']:runtime_uuid(w['run_id']);runtime_uuid(w['window_id'])
            for line in (folder/'mqtt_capture.jsonl').read_text().splitlines():
                event=json.loads(line);topic=event['topic'];p=event['payload']
                assert topic.startswith('mct462/v2/')
                assert not {'true_class','recording_id','file_name','split','hp','label'} & p.keys()
                if topic.endswith('/window'):
                    if p['bytes']>=64:
                        header=bytes.fromhex(p['header_hex']);fields=HEADER.unpack(header)
                        assert len(header)==64 and fields[0]==b'MCT2' and fields[-1]==1.0
                if topic.endswith('/result'):
                    assert p['execution']=='host_simulation' and p['feature_us'] is None and p['inference_us'] is None
            db=sqlite3.connect((folder/'public.sqlite').as_uri()+'?mode=ro',uri=True)
            try:
                columns={r[1] for r in db.execute('PRAGMA table_info(results)')}
                assert not {'true_class','recording_id','file_name','split','hp','label'} & columns
            finally:db.close()
    check('runtime_ids_headers_and_public_store_privacy',privacy)
    if scope=='full':
        try:
            from tools.audit_device_evidence import audit as audit_device
            device_passed=audit_device()['passed']
        except (OSError,KeyError,ValueError):device_passed=False
        checks['real_ESP32_raw_features_parity_timing_and_recovery']='PASS_EXPERIMENTS_UNSIGNED_GATE' if device_passed else 'BLOCKED'
        checks['same_board_V1_V5_and_three_person_G6']='BLOCKED'
        if not device_passed:failures+=['Real ESP32 experimental evidence is incomplete; host results cannot substitute.']
        failures+=['V2-V5 comparison and the A/B/C G6 freeze are not complete; these are outside the Progress 2 device experiment audit.']
    result=dict(scope=scope,passed=not failures,checks=checks,failures=failures,
                source_rate_acceptance='PENDING; provisional work authorized by user, no independent clock proof',
                contract_approval='PENDING',hardware_gates='NOT_PASSED',final_waveform_reads=0)
    result.update(current_status())
    write_json(EVIDENCE/f'audit_{scope}.json',result)
    return result


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--scope',choices=['pc','full'],default='pc')
    result=audit(p.parse_args().scope);print(json.dumps(result,indent=2));raise SystemExit(0 if result['passed'] else 1)
