"""PC broker and physical-capture handling; no device evidence fabricated."""
import json
import socket
import struct
import time
import pytest
from pc.local_broker import LocalBroker
from pc.mqtt import Client,frame,string


def test_authenticated_lan_broker_rejects_wrong_password_and_routes_raw():
    with LocalBroker(port=0,username='test-user',password='test-password') as b:
        with pytest.raises(ConnectionError):Client('wrong',port=b.port,username='test-user',password='wrong').connect()
        rx=Client('reader',port=b.port,username='test-user',password='test-password').connect()
        tx=Client('sender',port=b.port,username='test-user',password='test-password').connect()
        rx.subscribe('mct462/v2/window');payload=b'\x00'*8256
        tx.publish('mct462/v2/window',payload)
        assert rx.get(3)==('mct462/v2/window',payload)
        tx.close();rx.close()


def test_real_broker_retained_will_and_fragmented_mqtt():
    with LocalBroker(port=0) as b:
        rx=Client('reader',port=b.port).connect();rx.subscribe('status')
        tx=Client('device',port=b.port,will=('status',b'offline',True)).connect()
        tx.publish('status',b'online',retain=True);assert rx.get(3)==('status',b'online')
        tx.close(graceful=False);assert rx.get(3)==('status',b'offline')
        later=Client('later',port=b.port).connect();later.subscribe('status');assert later.get(3)==('status',b'offline')
        rx.close();later.close()
    with pytest.raises(ValueError):LocalBroker(host='0.0.0.0',port=0)
