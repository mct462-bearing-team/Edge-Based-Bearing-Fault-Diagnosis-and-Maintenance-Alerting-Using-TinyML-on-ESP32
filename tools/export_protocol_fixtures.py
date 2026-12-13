"""Versioned synthetic packet fixtures; no CWRU samples or diagnosis labels."""
import hashlib
import struct
import sys
import uuid
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from pc.common import ROOT,read_json,sha,write_json
from pc.protocol import pack,unpack


def export():
    out=ROOT/'fixtures/protocol_v2';out.mkdir(parents=True,exist_ok=True)
    samples=(ROOT/'fixtures/golden/windows.bin').read_bytes()
    run='46200000-0000-4000-8000-000000000001';items=[];packets=[]
    for i in range(10):
        wid=f'46200000-0000-4000-8000-{i+2:012d}'
        raw=np.frombuffer(samples[i*8192:(i+1)*8192],dtype='<f4')
        packet=pack(run,wid,i,raw);unpack(packet);packets.append(packet)
        items.append(dict(fixture_id=f'synthetic-{i+1:02d}',run_id=run,window_id=wid,seq=i,offset_bytes=i*8256,
                          packet_sha256=hashlib.sha256(packet).hexdigest(),packet_crc32=f'{struct.unpack_from("<I",packet,56)[0]:08X}'))
    (out/'packets.bin').write_bytes(b''.join(packets))
    write_json(out/'expected.json',dict(status='DRAFT_V2_SYNTHETIC_TEST_ONLY',packet_bytes=8256,scale=1.0,
        crc_check_123456789='CBF43926',fixed_ids_for_fixtures_only=True,runtime_uses_fresh_uuid4=True,
        packets_sha256=sha(out/'packets.bin'),payload_feature_reference='fixtures/golden/expected.json',fixtures=items))
    (out/'README.md').write_text('# Draft v2 synthetic packets\n\nTen fixed-ID synthetic packets for reproducible parser/CRC tests. Not CWRU data.\nFixed UUIDv4s are test fixtures only; runtime IDs are fresh random UUIDv4s.\nEach packet is 8256 bytes. Payload order matches fixtures/golden/windows.bin.\nThe original golden files are unchanged. This does not certify a real board.\n',encoding='utf-8')
    return out


if __name__=='__main__':export()
