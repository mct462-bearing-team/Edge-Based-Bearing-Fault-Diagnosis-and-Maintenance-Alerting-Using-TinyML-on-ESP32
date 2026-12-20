import sqlite3
import threading
import urllib.request
from urllib.error import HTTPError
import pytest
from pc.dashboard import snapshot,server_for
from pc.store import Store


def test_missing_and_empty_dashboard(tmp_path):
    assert snapshot(tmp_path/'missing.sqlite')['error']
    p=tmp_path/'empty.sqlite'
    Store(p).close()
    d=snapshot(p)
    assert d['results']==[] and d['counts']==[0]*4 and d['connection']=='Offline'


def test_dashboard_static_whitelist_and_privacy(tmp_path):
    p=tmp_path/'public.sqlite';s=Store(p)
    s.state('run',{'run_id':'test','execution':'host_simulation','label':'do not show'})
    s.state('private',{'answer_key':'do not show'})
    s.close()
    server=server_for(p);t=threading.Thread(target=server.serve_forever,daemon=True);t.start()
    url=f'http://127.0.0.1:{server.server_port}'
    try:
        assert urllib.request.urlopen(url+'/?view=full').status==200
        assert urllib.request.urlopen(url+'/static/logos/uel.png').headers['Content-Type']=='image/png'
        with pytest.raises(HTTPError):urllib.request.urlopen(url+'/static/../dashboard.py')
        raw=urllib.request.urlopen(url+'/api/state').read()
        assert b'answer_key' not in raw and b'"label"' not in raw and b'do not show' not in raw
    finally:server.shutdown();server.server_close();t.join()
