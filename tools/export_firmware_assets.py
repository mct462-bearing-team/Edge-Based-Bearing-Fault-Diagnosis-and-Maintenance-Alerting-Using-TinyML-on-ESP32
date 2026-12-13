"""Stage exact model/constants and label-free fixtures into ignored headers."""
import json
import shutil
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import numpy as np
from pc.common import ROOT,PREP,EVIDENCE,read_json,sha,write_json


def export():
    dest=ROOT/'firmware/main/generated';dest.mkdir(parents=True,exist_ok=True)
    for source,name in [(ROOT/'models/V1/v1_fp32.h','v1_fp32.h'),(ROOT/'models/common/norm_constants.h','norm_constants.h'),(PREP/'parity/raw_validation_windows.h','raw_validation_windows.h')]:
        shutil.copyfile(source,dest/name)
    model=read_json(ROOT/'models/V1/model_manifest.json')
    if model['model_sha256']!=sha(ROOT/'models/V1/model.tflite'):raise ValueError('Model hash mismatch')
    (dest/'build_identity.h').write_text('#pragma once\n#define MCT_MODEL_SHA "'+model['model_sha256']+'"\n#define MCT_NORM_SHA "'+sha(ROOT/'models/common/normalization_v1.json')+'"\n#define MCT_PROTOCOL_VERSION 2\n',encoding='utf-8')
    raw=np.frombuffer((ROOT/'fixtures/golden/windows.bin').read_bytes(),dtype='<f4').reshape(10,2048)
    def floats(row):return ','.join(f'{float(v):.9e}f' for v in row)
    (dest/'golden_windows.h').write_text('#pragma once\n// Deterministic synthetic windows, not bearing labels.\nstatic const float golden_raw[10][2048]={\n'+',\n'.join('{'+floats(row)+'}' for row in raw)+'\n};\n',encoding='utf-8')
    evidence=dict(status='GENERATED_NOT_YET_MEASURED',model_sha256=model['model_sha256'],normalization_sha256=sha(ROOT/'models/common/normalization_v1.json'),files={p.name:sha(p) for p in dest.glob('*.h')},raw_labels_in_firmware=False)
    write_json(EVIDENCE/'firmware_assets.json',evidence)
    print('Generated',len(evidence['files']),'headers; no labels or expected classes in firmware')
    return evidence


if __name__=='__main__':export()
