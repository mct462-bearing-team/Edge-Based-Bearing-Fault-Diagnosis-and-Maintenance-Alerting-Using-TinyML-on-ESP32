"""Post-run audit of the real collector alert during a three-phase validation."""


def summarize(key,out,boundaries,phase_size=20):
    n=phase_size
    seqs=list(range(3*n))
    if boundaries or [k['seq'] for k in key]!=seqs or [k['class_index'] for k in key]!=[0]*n+[2]*n+[0]*n:
        raise ValueError('Invalid recovery sequence or unexpected alert reset boundary')
    if any(k['split']!='validation' for k in key):raise ValueError('Non-validation recovery key')
    rows={r['seq']:r for r in out['windows']}
    active={r['seq']:r['active'] for r in out['alert_history']}
    full_history=[r['seq'] for r in out['alert_history']]==seqs
    all_ok=sorted(rows)==seqs and all(r['status']=='OK' for r in rows.values())
    fault_start=n;healthy_start=2*n
    expected=[False]*(n+2)+[True]*(n+2)+[False]*(n-4)
    matches_rule=full_history and [active[s] for s in seqs]==expected
    trigger=next((s for s in range(fault_start,healthy_start) if active.get(s) is True),None)
    clear=next((s for s in range(healthy_start,3*n) if active.get(s) is False),None)
    correctly_classified=all_ok and all(rows[k['seq']]['result']['class_index']==k['class_index'] for k in key)
    return dict(passed=all_ok and matches_rule and correctly_classified,phase_windows=n,reset_boundaries=len(boundaries),
                all_windows_ok=all_ok,all_predictions_correct=correctly_classified,
                initial_false_alert_windows=sum(active.get(s,False) for s in range(n)),
                trigger_seq=trigger,trigger_after_fault_windows=trigger-fault_start+1 if trigger is not None else None,
                clear_seq=clear,clear_after_healthy_windows=clear-healthy_start+1 if clear is not None else None,
                trigger_seconds_actual=(rows[trigger]['result_received_ns']-rows[fault_start]['first_send_ns'])/1e9 if trigger is not None and all_ok else None,
                clear_seconds_actual=(rows[clear]['result_received_ns']-rows[healthy_start]['first_send_ns'])/1e9 if clear is not None and all_ok else None,
                final_alert_active=active.get(3*n-1),complete_ordered_alert_history=full_history)
