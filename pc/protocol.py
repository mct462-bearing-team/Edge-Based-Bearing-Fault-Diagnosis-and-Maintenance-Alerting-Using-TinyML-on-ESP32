"""DRAFT v2 raw-window codec; v1 reserved bytes become explicit scale=1.

This draft is isolated from the original v1 proposal. A/B/C approval is still
required before a firmware integration contract is declared signed.
"""
import struct
import uuid
import zlib
import numpy as np

PREFIX='mct462/v2'
HEADER=struct.Struct('<4sBBH16s16sIHBBIIIf')
PACKET_BYTES=8256


def runtime_uuid(value):
    result=uuid.UUID(str(value))
    if result.version != 4 or result.variant != uuid.RFC_4122:
        raise ValueError('Expected random RFC4122 UUIDv4')
    return result


def crc(packet):
    return zlib.crc32(packet[:56]+packet[60:]) & 0xffffffff


def pack(run_id, window_id, seq, samples):
    samples=np.asarray(samples,dtype='<f4')
    if samples.shape!=(2048,) or not np.isfinite(samples).all():raise ValueError('2048 finite raw samples required')
    if not 0 <= seq < 2**32:raise ValueError('Invalid sequence')
    header=HEADER.pack(b'MCT2',2,0,64,runtime_uuid(run_id).bytes,runtime_uuid(window_id).bytes,seq,2048,1,0,12000,8192,0,1.0)
    packet=bytearray(header+samples.tobytes())
    struct.pack_into('<I',packet,56,crc(packet))
    return bytes(packet)


class PacketError(ValueError):
    def __init__(self,category,reason):
        self.category=category
        super().__init__(reason)


def unpack(packet):
    if len(packet)!=PACKET_BYTES:raise PacketError('incomplete' if len(packet)<PACKET_BYTES else 'corrupted','wrong packet length')
    magic,version,flags,hlen,run,window,seq,count,fmt,reserved,fs,length,check,scale=HEADER.unpack_from(packet)
    if (magic,version,flags,hlen,count,fmt,reserved,fs,length)!=(b'MCT2',2,0,64,2048,1,0,12000,8192) or scale!=1.0:
        raise PacketError('corrupted','header/scale mismatch')
    if check!=crc(packet):raise PacketError('corrupted','CRC mismatch')
    try:
        run=runtime_uuid(uuid.UUID(bytes=run));window=runtime_uuid(uuid.UUID(bytes=window))
    except ValueError as exc:raise PacketError('corrupted','invalid UUID') from exc
    samples=np.frombuffer(packet,dtype='<f4',offset=64).copy()
    if not np.isfinite(samples).all():raise PacketError('corrupted','NaN/Inf sample')
    return dict(run_id=str(run),window_id=str(window),seq=seq,samples=samples)
