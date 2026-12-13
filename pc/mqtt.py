"""Small dependency-free MQTT 3.1.1 QoS 0/1 client for local PC tools.

Supports exact subscriptions, retained messages, auth, will, PUBACK and PING.
No persistent session or durable outgoing queue is claimed. Application replay
uses explicit UUID matching/retries. Use a local Mosquitto broker for hardware.
"""
import collections
import socket
import struct
import threading
import time

MAX_FRAME=1024*1024


def string(value):
    data=value.encode() if isinstance(value,str) else value
    return struct.pack('!H',len(data))+data


def take_string(data,offset=0):
    if offset+2>len(data):raise ValueError('Truncated MQTT string')
    n=struct.unpack_from('!H',data,offset)[0]
    if offset+2+n>len(data):raise ValueError('Truncated MQTT string body')
    return data[offset+2:offset+2+n],offset+2+n


def frame(kind,payload=b''):
    n=len(payload);size=bytearray()
    if n>MAX_FRAME:raise ValueError('MQTT frame too large')
    while True:
        digit=n%128;n//=128
        size.append(digit | (128 if n else 0))
        if not n:break
    return bytes([kind])+bytes(size)+payload


def extract(buffer):
    if len(buffer)<2:return None
    n=0;mult=1
    for i in range(1,min(len(buffer),5)):
        b=buffer[i];n+=(b&127)*mult;mult*=128
        if n>MAX_FRAME:raise ValueError('MQTT frame exceeds bound')
        if not b&128:
            if len(buffer)<i+1+n:return None
            result=(buffer[0],bytes(buffer[i+1:i+1+n]));del buffer[:i+1+n]
            return result
    if len(buffer)>=5:raise ValueError('Malformed MQTT remaining length')
    return None


class Client:
    def __init__(self,client_id,host='127.0.0.1',port=1883,username='',password='',will=None):
        self.client_id=client_id;self.host=host;self.port=port;self.username=username;self.password=password;self.will=will
        self.messages=collections.deque();self.condition=threading.Condition();self.lock=threading.Lock()
        self.acks={};self.packet_id=0;self.running=False;self.error=None;self.sock=None

    def connect(self):
        self.sock=socket.create_connection((self.host,self.port),timeout=5)
        self.sock.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
        flags=2;payload=string(self.client_id)
        if self.will:
            topic,data,retain=self.will
            flags|=4|8|(32 if retain else 0);payload+=string(topic)+string(data)
        if self.username:flags|=128;payload+=string(self.username)
        if self.password:flags|=64;payload+=string(self.password)
        self.sock.sendall(frame(0x10,string('MQTT')+bytes([4,flags])+struct.pack('!H',20)+payload))
        buf=bytearray()
        while True:
            block=self.sock.recv(4096)
            if not block:raise ConnectionError('Broker disconnected during CONNECT')
            buf.extend(block);parsed=extract(buf)
            if parsed:
                if parsed!=(0x20,b'\x00\x00'):raise ConnectionError('MQTT CONNECT rejected')
                break
        self.sock.settimeout(1);self.running=True
        self.thread=threading.Thread(target=self._receive,args=(buf,),daemon=True);self.thread.start()
        return self

    def _id(self):
        with self.lock:self.packet_id=self.packet_id%65535+1;return self.packet_id

    def send(self,kind,payload=b''):
        with self.lock:
            if not self.running:raise ConnectionError('MQTT client offline')
            self.sock.sendall(frame(kind,payload))

    def _receive(self,buf):
        last_ping=time.monotonic()
        try:
            while self.running:
                parsed=extract(buf)
                if parsed is None:
                    try:
                        block=self.sock.recv(65536)
                        if not block:raise ConnectionError('Broker connection closed')
                        buf.extend(block)
                    except socket.timeout:
                        if time.monotonic()-last_ping>8:self.send(0xc0);last_ping=time.monotonic()
                    continue
                kind,body=parsed;typ=kind>>4
                if typ==3:
                    topic,pos=take_string(body);qos=(kind>>1)&3
                    if qos not in (0,1):raise ValueError('QoS2 unsupported')
                    if qos:
                        pid=body[pos:pos+2];pos+=2
                        if len(pid)!=2:raise ValueError('Truncated packet ID')
                        self.send(0x40,pid)
                    with self.condition:
                        if len(self.messages)>=4096:raise ValueError('MQTT receive queue full')
                        self.messages.append((topic.decode(),body[pos:]));self.condition.notify_all()
                elif typ in (4,9):
                    pid=struct.unpack_from('!H',body)[0]
                    with self.condition:
                        event=self.acks.get(pid)
                        if event:event.set()
        except (OSError,ValueError,ConnectionError) as exc:
            if self.running:self.error=str(exc)
        finally:
            self.running=False
            with self.condition:self.condition.notify_all()

    def subscribe(self,topic):
        pid=self._id();event=threading.Event();self.acks[pid]=event
        try:
            self.send(0x82,struct.pack('!H',pid)+string(topic)+b'\x01')
            if not event.wait(5):raise TimeoutError('MQTT SUBACK timeout')
        finally:self.acks.pop(pid,None)

    def publish(self,topic,payload,retain=False,qos=1):
        if isinstance(payload,str):payload=payload.encode()
        body=string(topic)
        if qos:
            pid=self._id();body+=struct.pack('!H',pid)
        self.send(0x30|(qos<<1)|int(retain),body+payload)

    def get(self,timeout=1):
        end=time.monotonic()+timeout
        with self.condition:
            while not self.messages:
                if not self.running:raise ConnectionError(self.error or 'MQTT offline')
                left=end-time.monotonic()
                if left<=0:return None
                self.condition.wait(left)
            return self.messages.popleft()

    def close(self,graceful=True):
        if self.running and graceful:
            try:self.send(0xe0)
            except OSError:pass
        self.running=False
        if self.sock:
            try:self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:pass
            self.sock.close()
        if hasattr(self,'thread') and self.thread is not threading.current_thread():self.thread.join(timeout=2)
