"""Export figures from saved genuine device experiments; no synthetic results."""
from pathlib import Path
import os
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
os.environ.setdefault('MPLCONFIGDIR', str(Path(__file__).resolve().parents[1]/'data/processed/matplotlib_cache'))
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
from pc.common import EVIDENCE, ROOT, read_json


def main():
    runs = {}
    for mode in ('clean', 'alert'):
        summary = read_json(EVIDENCE / f'device_{mode}_summary.json')
        match = [p for p in (ROOT / 'runs/device_mqtt').glob(mode+'-*')
                 if (p/'outcomes.json').is_file() and read_json(p/'outcomes.json')['run_id'] == summary['run_id']]
        if len(match) != 1:
            raise ValueError('Expected one genuine saved run for '+mode)
        outcomes = read_json(match[0] / 'outcomes.json')
        if outcomes['execution'] != 'esp32':
            raise ValueError('Actual device output required')
        runs[mode] = (summary, outcomes)
    summary, out = runs['clean']
    ok = [w for w in out['windows'] if w['status'] == 'OK']
    fig, ax = plt.subplots(1, 3, figsize=(11, 3.1))
    for a, key, title in zip(ax, ('feature_us','inference_us','elapsed_ms'),
                             ('Feature extraction','TFLite Micro inference','PC send to result')):
        values = np.array([w['elapsed_ms'] if key=='elapsed_ms' else w['result'][key]/1000 for w in ok])
        a.hist(values, bins=18, color='#247b87', edgecolor='white')
        a.axvline(np.median(values), color='#d47d25', label='Median')
        a.set(title=title, xlabel='Milliseconds', ylabel='Windows')
        a.legend(fontsize=8)
    fig.suptitle('Actual ESP32 clean validation: 236 unique windows', fontsize=12)
    fig.tight_layout();fig.savefig(EVIDENCE/'device_timing.png', dpi=180);plt.close(fig)
    summary, out = runs['alert']
    windows = sorted(out['windows'], key=lambda w:w['seq'])
    first = windows[0]['first_send_ns']
    times = [(w['result_received_ns']-first)/1e9 for w in windows]
    predictions = [w['result']['class_index'] for w in windows]
    active = {r['seq']:r['active'] for r in out['alert_history']}
    fig, ax = plt.subplots(2, 1, figsize=(10, 4.1), sharex=True)
    ax[0].step(times, predictions, where='post', color='#247b87')
    ax[0].set(yticks=[0,1,2,3],yticklabels=['Healthy','Inner race','Outer race','Ball'],ylabel='Prediction')
    ax[1].step(times,[int(active[w['seq']]) for w in windows],where='post',color='#ce6c27')
    ax[1].set(yticks=[0,1],yticklabels=['Clear','Active'],xlabel='Observed seconds since first send',ylabel='Alert')
    transition = (windows[59]['first_send_ns']-first)/1e9
    for a in ax:
        a.axvline(transition,color='#45556b',linestyle='--',label='First fault window sent')
        a.grid(alpha=.2)
    ax[0].legend(fontsize=8,loc='upper left')
    t=summary['alert_test']
    fig.suptitle(f"Actual ESP32 alert experiment: 59 healthy + 59 fault; delay {t['delay_windows']} windows / {t['delay_seconds_actual']:.3f} s")
    fig.tight_layout();fig.savefig(EVIDENCE/'device_alert_timeline.png',dpi=180);plt.close(fig)
    print('Exported genuine device timing and alert figures.')


if __name__ == '__main__':
    main()
