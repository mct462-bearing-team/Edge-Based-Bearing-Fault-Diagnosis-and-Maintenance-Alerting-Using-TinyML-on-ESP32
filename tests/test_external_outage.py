"""External outage evidence must be ordered, fresh, and device-specific."""
from pc.replay import observed_presence


def test_external_outage_requires_fresh_matching_presence():
    board='esp32-target';model='a'*64
    events=[
        {'execution':'esp32','device_id':board,'online':False},
        {'execution':'esp32','device_id':board,'online':True,'model_sha':model},
        {'execution':'esp32','device_id':'esp32-other','online':False},
        {'execution':'esp32','device_id':board,'online':False},
        {'execution':'esp32','device_id':board,'online':True,'model_sha':'wrong'},
        {'execution':'esp32','device_id':board,'online':True,'model_sha':model},
    ]
    assert observed_presence(events,2,board,False)==3
    assert observed_presence(events,4,board,True,model)==5
    assert observed_presence(events[:3],2,board,False) is None
    assert observed_presence(events[:5],4,board,True,model) is None
