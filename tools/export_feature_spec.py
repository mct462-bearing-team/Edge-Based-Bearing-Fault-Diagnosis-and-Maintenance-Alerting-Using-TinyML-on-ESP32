"""Export machine-readable settings without changing v1 mathematics."""
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from ml.feature_reference import FEATURE_NAMES
from pc.common import ROOT,sha,write_json
from tools.progress2_acceptance import acceptance


def export():
    approved=acceptance() is not None
    formulas=['mean(x)','sqrt(mean((x-mean(x))^2))','sqrt(mean(x^2))','max(abs(x))','max(x)-min(x)',
              'm3/m2^1.5 if m2>1e-12 else 0','m4/m2^2-3 if m2>1e-12 else 0',
              'peak/max(rms,1e-12)','rms/max(mean(abs(x)),1e-12)','peak/max(mean(abs(x)),1e-12)',
              'sum(f*P)/sum(P) if sum(P)>1e-12 else 0','sqrt(sum((f-centroid)^2*P)/sum(P)) if sum(P)>1e-12 else 0',
              '-sum(p*ln(p))/ln(1024), zero probabilities contribute 0','frequency at first maximum P; zero when total<=1e-12',
              'sum(P where 0<f<1000)','sum(P where 1000<=f<3000)','sum(P where 3000<=f<=6000)']
    units=['source acceleration unit']*5+['dimensionless']*5+['Hz','Hz','dimensionless','Hz']+['source acceleration unit squared; unnormalized FFT power sum']*3
    spec=dict(version='features_v1',status='REQUESTER_ACCEPTED_FOR_PROGRESS2' if approved else 'DRAFT_A_B_C_APPROVAL_PENDING',reference_sha256=sha(ROOT/'ml/feature_reference.py'),
              input_samples=2048,sampling_hz=12000,input_dtype='float32 little-endian',output_dtype='float32',
              python_accumulation='float64 after float32 input conversion',population_moments=True,
              fft_length=2048,window='symmetric Hann: 0.5*(1-cos(2*pi*n/(2048-1)))',fft_scaling='unnormalized',
              power='real^2+imag^2',positive_bins='1..1024; DC excluded, Nyquist included',frequency='k*12000/2048 Hz',
              p='P/sum(P), all zero when total<=1e-12',epsilon=1e-12,
              bands_hz=[[0,1000],[1000,3000],[3000,6000]],
              golden_tolerance='abs(B-A)<=max(1e-5,1e-3*abs(A)); proposed, not measured',
              progress2_tolerance='abs(device-PC)<=max(1e-5,0.01*abs(PC)); measured on 20 physical-device windows; requester accepted' if approved else '1% relative; near-zero absolute handling explicitly reported; not measured on device',
              features=[dict(index=i+1,name=n,formula=f,unit=u) for i,(n,f,u) in enumerate(zip(FEATURE_NAMES,formulas,units))])
    write_json(ROOT/'contracts/features_v1.json',spec)
    schema={'$schema':'https://json-schema.org/draft/2020-12/schema','$id':'mct462-result-v2-draft',
            'title':'Draft v2 result; not approved firmware contract','type':'object','additionalProperties':False,
            'required':['schema_version','execution','run_id','window_id','seq','variant','model_sha','class_index','confidence','feature_us','normalize_us','inference_us'],
            'properties':{'schema_version':{'const':2},'execution':{'enum':['host_simulation','esp32']},
                'run_id':{'type':'string','format':'uuid'},'window_id':{'type':'string','format':'uuid'},
                'seq':{'type':'integer','minimum':0},'variant':{'const':'V1'},'model_sha':{'type':'string','pattern':'^[0-9a-f]{64}$'},
                'class_index':{'type':'integer','minimum':0,'maximum':3},'confidence':{'type':'number','minimum':0,'maximum':1}},
            'allOf':[{'if':{'properties':{'execution':{'const':'host_simulation'}}},'then':{'properties':{k:{'type':'null'} for k in ['feature_us','normalize_us','inference_us']}},
                      'else':{'properties':{k:{'type':'number','minimum':0} for k in ['feature_us','normalize_us','inference_us']}}}]}
    if approved:schema['title']='Requester-accepted v2 Progress 2 result contract; legacy schema identifier retained'
    for n in ['feature_us','normalize_us','inference_us']:schema['properties'][n]={'type':['number','null'],'minimum':0}
    for n in ['host_feature_us','host_normalize_us','host_inference_us']:schema['properties'][n]={'type':'number','minimum':0}
    write_json(ROOT/'contracts/schemas_v2_draft/result.json',schema)
    return spec


if __name__=='__main__':export()
