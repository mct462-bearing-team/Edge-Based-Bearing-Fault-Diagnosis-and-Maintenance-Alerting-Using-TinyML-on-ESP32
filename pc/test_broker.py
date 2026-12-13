"""Loopback-only MQTT broker for host integration tests, not a LAN service.

No auth, TLS, persistence or production resilience is claimed. The PC client
also works with a separately installed local Mosquitto broker.
"""
import socketserver
import socket
import struct
import threading
from pc.mqtt import extract, frame, string, take_string


class Broker:
    def __init__(self,port=0):
        self.lock=threading.RLock();self.peers=set();self.retained={}
        broker=self
        class Handler(socketserver.BaseRequestHandler):
            def handle(self):
                self.subs=set();self.sendlock=threading.Lock();self.will=None;self.graceful=False;buf=bytearray()
                self.request.settimeout(45)
                self.request.setsockopt(socket.IPPROTO_TCP,socket.TCP_NODELAY,1)
                try:
                    while True:
                        parsed=extract(buf)
                        if parsed is None:
                            data=self.request.recv(65536)
                            if not data:break
                            buf.extend(data);continue
                        kind,body=parsed;typ=kind>>4
                        if typ==1:
                            proto,pos=take_string(body)
                            if proto!=b'MQTT' or body[pos]!=4:break
                            flags=body[pos+1];pos+=4
                            _,pos=take_string(body,pos)
                            if flags&4:
                                topic,pos=take_string(body,pos);payload,pos=take_string(body,pos)
                                self.will=(topic.decode(),payload,bool(flags&32))
                            if flags&192:
                                self.send(0x20,b'\x00\x05');break
                            with broker.lock:broker.peers.add(self)
                            self.send(0x20,b'\x00\x00')
                        elif typ==8:
                            pid=body[:2];pos=2;topics=[]
                            while pos<len(body):
                                topic,pos=take_string(body,pos);qos=body[pos];pos+=1
                                self.subs.add(topic.decode());topics.append(topic.decode())
                            self.send(0x90,pid+bytes([1]*len(topics)))
                            with broker.lock:retained=list(broker.retained.items())
                            for topic,payload in retained:
                                if any(broker.matches(s,topic) for s in topics):self.send(0x31,string(topic)+payload)
                        elif typ==3:
                            topic,pos=take_string(body);qos=(kind>>1)&3
                            if qos not in (0,1):break
                            if qos:self.send(0x40,body[pos:pos+2]);pos+=2
                            broker.publish(topic.decode(),body[pos:],bool(kind&1))
                        elif typ==12:self.send(0xd0)
                        elif typ==14:self.graceful=True;break
                        elif typ!=4:break
                except (OSError,ValueError,IndexError):pass
                finally:
                    with broker.lock:broker.peers.discard(self)
                    if self.will and not self.graceful:broker.publish(*self.will)
            def send(self,kind,body=b''):
                with self.sendlock:self.request.sendall(frame(kind,body))
        class Server(socketserver.ThreadingTCPServer):
            allow_reuse_address=True
            daemon_threads=True
        self.server=Server(('127.0.0.1',port),Handler)
        self.port=self.server.server_address[1]
        self.thread=threading.Thread(target=self.server.serve_forever,daemon=True)

    @staticmethod
    def matches(sub,topic):
        return sub==topic or (sub.endswith('/#') and topic.startswith(sub[:-1]))

    def publish(self,topic,payload,retain=False):
        with self.lock:
            if retain:
                if payload:self.retained[topic]=payload
                else:self.retained.pop(topic,None)
            peers=list(self.peers)
        for peer in peers:
            if any(self.matches(s,topic) for s in peer.subs):
                try:peer.send(0x30,string(topic)+payload)
                except OSError:pass

    def start(self):self.thread.start();return self

    def close(self):
        with self.lock:peers=list(self.peers)
        for p in peers:
            try:p.request.shutdown(2);p.request.close()
            except OSError:pass
        self.server.shutdown();self.server.server_close();self.thread.join(timeout=2)

    def __enter__(self):return self.start()
    def __exit__(self,*args):self.close()
