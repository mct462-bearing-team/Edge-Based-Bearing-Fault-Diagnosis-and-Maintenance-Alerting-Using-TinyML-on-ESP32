"""Small authenticated MQTT 3.1.1 local broker for the offline lab.

Supports clean-session QoS 0/1, retained status, LWT, subscriptions, PING,
bounded in-flight retransmission and client reconnect. No TLS, QoS2 or durable
sessions are claimed. Bind LAN only explicitly and require local credentials.
"""
import argparse
import hmac
import socket
import socketserver
import struct
import threading
import time
from pc.mqtt import extract,frame,string,take_string
from pc.settings import mqtt_settings


class LocalBroker:
    def __init__(self,host='127.0.0.1',port=1883,username='',password=''):
        if host not in ('127.0.0.1','localhost') and (not username or not password):raise ValueError('LAN broker requires local username/password')
        self.username=username;self.password=password;self.lock=threading.RLock();self.peers={};self.retained={};self.stopping=False
        broker=self
        class Handler(socketserver.BaseRequestHandler):
            def handle(self):
                self.connected=False;self.client_id=None;self.will=None;self.graceful=False;self.subs={};self.pending={};self.packet_id=0
                self.lock=threading.RLock();self.request.settimeout(.5);self.request.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
                buffer=bytearray();last=time.monotonic();keepalive=10
                try:
                    while not broker.stopping:
                        parsed=extract(buffer)
                        if parsed is None:
                            try:
                                block=self.request.recv(65536)
                                if not block:break
                                buffer.extend(block);last=time.monotonic()
                            except socket.timeout:
                                now=time.monotonic()
                                if now-last>(keepalive*1.5 if self.connected else 10):break
                                with self.lock:
                                    for pid,(body,sent,attempt) in list(self.pending.items()):
                                        if now-sent>2:
                                            if attempt>=3:raise ConnectionError('Unacknowledged QoS1 delivery')
                                            self.send(0x3a,body);self.pending[pid]=(body,now,attempt+1)
                            continue
                        kind,body=parsed;typ=kind>>4
                        if typ==1:
                            if self.connected:break
                            proto,pos=take_string(body)
                            if proto!=b'MQTT' or len(body)<pos+4 or body[pos]!=4:break
                            flags=body[pos+1];keepalive=struct.unpack_from('!H',body,pos+2)[0] or 120;pos+=4
                            if flags&1 or not flags&2 or ((flags>>3)&3)>1:break
                            cid,pos=take_string(body,pos);self.client_id=cid.decode()
                            if not self.client_id or len(self.client_id)>128:break
                            if flags&4:
                                wt,pos=take_string(body,pos);wp,pos=take_string(body,pos)
                                self.will=(wt.decode(),wp,bool(flags&32),(flags>>3)&3)
                            user=b'';password=b''
                            if flags&128:user,pos=take_string(body,pos)
                            if flags&64:password,pos=take_string(body,pos)
                            if pos!=len(body):break
                            if not hmac.compare_digest(user,broker.username.encode()) or not hmac.compare_digest(password,broker.password.encode()):self.send(0x20,b'\x00\x05');break
                            with broker.lock:
                                old=broker.peers.get(self.client_id)
                                if old:
                                    old.graceful=True
                                    try:old.request.shutdown(socket.SHUT_RDWR)
                                    except OSError:pass
                                broker.peers[self.client_id]=self
                            self.connected=True;self.send(0x20,b'\x00\x00')
                        elif not self.connected:break
                        elif typ==3:
                            topic,pos=take_string(body);qos=(kind>>1)&3
                            if qos not in (0,1):break
                            if qos:
                                if pos+2>len(body):break
                                pid=body[pos:pos+2];pos+=2;self.send(0x40,pid)
                            topic=topic.decode()
                            if not topic or '+' in topic or '#' in topic:break
                            broker.publish(topic,body[pos:],bool(kind&1),qos)
                        elif typ==8:
                            if kind!=0x82 or len(body)<5:break
                            pid=body[:2];pos=2;grants=[];added=[]
                            while pos<len(body):
                                topic,pos=take_string(body,pos);qos=body[pos];pos+=1;topic=topic.decode()
                                if qos not in (0,1) or '+' in topic or ('#' in topic and not topic.endswith('/#')):grants.append(0x80);continue
                                with self.lock:self.subs[topic]=qos
                                added.append(topic);grants.append(qos)
                            self.send(0x90,pid+bytes(grants))
                            with broker.lock:retained=list(broker.retained.items())
                            for topic,(payload,qos) in retained:
                                if any(broker.matches(t,topic) for t in added):self.deliver(topic,payload,qos,True)
                        elif typ==4:
                            if len(body)!=2:break
                            with self.lock:self.pending.pop(struct.unpack('!H',body)[0],None)
                        elif typ==10:
                            pid=body[:2];pos=2
                            while pos<len(body):
                                topic,pos=take_string(body,pos)
                                with self.lock:self.subs.pop(topic.decode(),None)
                            self.send(0xb0,pid)
                        elif typ==12:self.send(0xd0)
                        elif typ==14:self.graceful=True;break
                        else:break
                except (OSError,ConnectionError,ValueError,IndexError,struct.error,UnicodeError):pass
                finally:
                    if self.connected:
                        with broker.lock:
                            if broker.peers.get(self.client_id) is self:broker.peers.pop(self.client_id,None)
                        if self.will and not self.graceful and not broker.stopping:broker.publish(*self.will)
            def send(self,kind,body=b''):
                with self.lock:self.request.sendall(frame(kind,body))
            def deliver(self,topic,payload,qos,retain=False):
                with self.lock:matching=[v for k,v in self.subs.items() if broker.matches(k,topic)]
                if not matching:return
                qos=min(qos,max(matching));body=string(topic)
                with self.lock:
                    if qos:
                        if len(self.pending)>=256:raise ConnectionError('In-flight bound exceeded')
                        self.packet_id=self.packet_id%65535+1
                        while self.packet_id in self.pending:self.packet_id=self.packet_id%65535+1
                        body+=struct.pack('!H',self.packet_id)
                    body+=payload
                    if qos:self.pending[self.packet_id]=(body,time.monotonic(),0)
                    self.send(0x30|(qos<<1)|int(retain),body)
        class Server(socketserver.ThreadingTCPServer):
            daemon_threads=True
            allow_reuse_address=True
        self.server=Server((host,port),Handler);self.port=self.server.server_address[1]
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)
    @staticmethod
    def matches(sub,topic):return sub==topic or (sub.endswith('/#') and topic.startswith(sub[:-1]))
    def publish(self,topic,payload,retain=False,qos=1):
        with self.lock:
            if retain:
                if payload:self.retained[topic]=(payload,qos)
                else:self.retained.pop(topic,None)
            peers=list(self.peers.values())
        for peer in peers:
            try:peer.deliver(topic,payload,qos)
            except OSError:pass
    def start(self):self.thread.start();return self
    def close(self):
        self.stopping=True
        with self.lock:peers=list(self.peers.values())
        for p in peers:
            try:p.request.shutdown(socket.SHUT_RDWR);p.request.close()
            except OSError:pass
        self.server.shutdown();self.server.server_close();self.thread.join(timeout=2)
    def __enter__(self):return self.start()
    def __exit__(self,*args):self.close()


if __name__=='__main__':
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--listen',default='127.0.0.1');p.add_argument('--port',type=int,default=1883);p.add_argument('--config');a=p.parse_args()
    s=mqtt_settings(a.config)
    with LocalBroker(a.listen,a.port,s['username'],s['password']):
        print(f'Local MQTT broker on {a.listen}:{a.port}; credentials loaded privately',flush=True)
        try:
            while True:time.sleep(1)
        except KeyboardInterrupt:pass
