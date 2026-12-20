from pc.alert_recovery import summarize
from pc.schedule import alert_recovery_indices
from pc.alerts import Alert
import pytest


def test_recovery_schedule_distinct_windows():
    source=[{'class_index':0,'offset':i} for i in range(12)]+[{'class_index':2,'offset':i} for i in range(6)]
    ix=alert_recovery_indices(source,phase_size=6)
    assert len(set(ix))==18
    assert [source[i]['class_index'] for i in ix]==[0]*6+[2]*6+[0]*6


def test_recovery_observed_alert_and_no_reset():
    n=6;classes=[0]*n+[2]*n+[0]*n
    key=[dict(seq=i,class_index=c,split='validation') for i,c in enumerate(classes)]
    a=Alert()
    out=dict(windows=[dict(seq=i,status='OK',result={'class_index':c},first_send_ns=i*1000000000,result_received_ns=i*1000000000+1000000) for i,c in enumerate(classes)],
             alert_history=[dict(seq=i,active=a.update(c)) for i,c in enumerate(classes)])
    report=summarize(key,out,[],n)
    assert report['passed'] and report['trigger_after_fault_windows']==3 and report['clear_after_healthy_windows']==5
    assert report['final_alert_active'] is False
    with pytest.raises(ValueError,match='reset'):summarize(key,out,[12],n)
    out['alert_history'][12]['active']=False
    assert not summarize(key,out,[],n)['passed']
