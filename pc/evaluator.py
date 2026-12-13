"""Private post-run scoring. Public collector never imports the answer key."""
import argparse
import csv
from pathlib import Path
from pc.common import classification, read_json, timing, write_csv, write_json


def evaluate(run_dir):
    run_dir=Path(run_dir)
    key=read_json(run_dir/'private/key.json');out=read_json(run_dir/'outcomes.json')
    if any(r['split']!='validation' for r in key):raise ValueError('Only 2 HP validation is allowed before G6')
    if len({(k['run_id'],k['window_id']) for k in key})!=len(key):raise ValueError('Duplicate private IDs')
    actual={(r['run_id'],r['window_id']):r for r in out['windows']}
    if len(actual)!=len(out['windows']) or set(actual)!={(k['run_id'],k['window_id']) for k in key}:raise ValueError('Run key/outcome mismatch')
    truth=[];pred=[];rows=[];feature=[];infer=[];latency=[];statuses={'OK':0,'MISSING':0,'REJECTED':0}
    for k in key:
        r=actual[(k['run_id'],k['window_id'])];status=r['status'];statuses[status]+=1
        row=dict(run_id=k['run_id'],window_id=k['window_id'],seq=r['seq'],status=status,true_class=k['class_index'],predicted_class='',confidence='',feature_us='',inference_us='',host_feature_us='',host_inference_us='',end_to_end_ms='')
        if status=='OK':
            result=r['result'];truth.append(k['class_index']);pred.append(result['class_index'])
            feature.append(result.get('host_feature_us') if out['execution']=='host_simulation' else result['feature_us'])
            infer.append(result.get('host_inference_us') if out['execution']=='host_simulation' else result['inference_us'])
            latency.append(r['elapsed_ms'])
            row.update(predicted_class=result['class_index'],confidence=result['confidence'],feature_us=result['feature_us'],inference_us=result['inference_us'],host_feature_us=result.get('host_feature_us',''),host_inference_us=result.get('host_inference_us',''),end_to_end_ms=r['elapsed_ms'])
        rows.append(row)
    metrics=classification(truth,pred)
    metrics.update(run_id=out['run_id'],execution=out['execution'],model_sha256=out['model_sha256'],expected_windows=len(key),
                   statuses=statuses,coverage=len(truth)/len(key) if key else 0,
                   correct_over_all_sent=sum(a==b for a,b in zip(truth,pred))/len(key) if key else 0,
                   accuracy_denominator='matched unique OK results; missing/rejected reported separately',
                   duplicate_results=out['duplicate_results'],out_of_order_receipts=out['out_of_order_receipts'],
                   invalid_results=out['invalid_results'],device_counters=out['device_counters'],
                   achieved_windows_per_second=len(truth)/max(out['elapsed_s'],1e-9),elapsed_s=out['elapsed_s'],
                   feature_time_us=timing(feature),inference_time_us=timing(infer),end_to_end_ms=timing(latency),
                   timing_source='HOST SIMULATION, not ESP32' if out['execution']=='host_simulation' else 'ESP32 device timer',
                   final_waveform_reads=0,protocol_status='v2 DRAFT; A/B/C signature pending',
                   status_events=out['status_events'],rate_policy=out['rate_policy'],started_utc=out.get('started_utc'),source_hashes=out.get('source_hashes',{}))
    write_csv(run_dir/'private/per_window.csv',rows)
    write_json(run_dir/'summary.json',metrics)
    flat={k:v for k,v in metrics.items() if isinstance(v,(int,float,str))}
    flat.update({k:v for k,v in statuses.items()});write_csv(run_dir/'summary.csv',[flat])
    return metrics


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('run_dir',type=Path);print(evaluate(p.parse_args().run_dir))
