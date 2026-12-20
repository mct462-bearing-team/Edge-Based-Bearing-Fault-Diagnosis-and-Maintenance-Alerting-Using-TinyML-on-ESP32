"""Exploratory PC experiments; only R01-R12 prepared nonfinal recordings.
Read-only model and private arrays; public outputs contain aggregate metrics only.
"""
import csv
import json
import os
import sys
from pathlib import Path
import numpy as np
from scipy.optimize import minimize
from scipy.special import softmax
from scipy.signal import welch
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from ml.feature_reference import features
from ml.prepare import load_nonfinal,prepare_recording
from pc.common import PREP,EVIDENCE,read_json,CLASSES

def normalize(x,z):
    mean=x.mean(0);sd=np.maximum(x.std(0),1e-6)
    return (x-mean)/sd,(z-mean)/sd

def score(y,p):
    return [f'{np.mean(y==p):.4f}',f'{np.mean([2*np.sum((y==c)&(p==c))/max(1,np.sum(y==c)+np.sum(p==c)) for c in range(4)]):.4f}']

def logistic(x,y,z):
    x=np.c_[x,np.ones(len(x))];z=np.c_[z,np.ones(len(z))];one=np.eye(4)[y]
    def obj(w):
        w=w.reshape(x.shape[1],4);prob=softmax(x@w,axis=1)
        return -np.mean(np.log(np.maximum(prob[np.arange(len(y)),y],1e-12)))+.001*np.sum(w[:-1]**2),((x.T@(prob-one))/len(y)+.002*np.r_[w[:-1],np.zeros((1,4))]).ravel()
    w=minimize(obj,np.zeros(x.shape[1]*4),jac=True,method='L-BFGS-B').x.reshape(x.shape[1],4)
    return np.argmax(z@w,axis=1)

def mlp(x,y,z):
    """Deterministic exploratory 17-32-16-4 ReLU, Adam, 160 epochs."""
    rng=np.random.default_rng(462);w=[rng.normal(0,np.sqrt(2/a),(a,b)) for a,b in [(17,32),(32,16),(16,4)]]
    b=[np.zeros(v.shape[1]) for v in w];params=w+b;m=[np.zeros_like(p) for p in params];v=[np.zeros_like(p) for p in params];t=0
    weights=len(y)/(4*np.bincount(y,minlength=4))
    for epoch in range(160):
        for inds in np.array_split(rng.permutation(len(x)),int(np.ceil(len(x)/32))):
            a=x[inds];q=y[inds];h1=np.maximum(0,a@w[0]+b[0]);h2=np.maximum(0,h1@w[1]+b[1]);delta=(softmax(h2@w[2]+b[2],axis=1)-np.eye(4)[q])*weights[q,None]/len(q)
            d2=(delta@w[2].T)*(h2>0);d1=(d2@w[1].T)*(h1>0)
            grads=[a.T@d1,h1.T@d2,h2.T@delta,d1.sum(0),d2.sum(0),delta.sum(0)]
            t+=1
            for i,g in enumerate(grads):
                m[i]=.9*m[i]+.1*g;v[i]=.999*v[i]+.001*g*g
                params[i]-=.001*(m[i]/(1-.9**t))/(np.sqrt(v[i]/(1-.999**t))+1e-8)
    return np.argmax(np.maximum(0,np.maximum(0,z@w[0]+b[0])@w[1]+b[1])@w[2]+b[2],axis=1)

def main():
    rows=list(csv.DictReader((EVIDENCE/'manifest_summary.csv').open(encoding='utf-8-sig')))
    meta=list(csv.DictReader((ROOT/'data/recordings.csv').open(encoding='utf-8-sig')))
    # Only public file IDs, approximate official RPM and aggregate recording metadata.
    with (EVIDENCE/'recording_manifest_revised.csv').open('w',newline='',encoding='utf-8') as f:
        out=csv.writer(f);out.writerow(['File ID','Class','HP','RPM approx','Fault in.','Location','Source Hz','Split','Windows'])
        for r,m in zip(rows,meta):
            assert r['hp']==m['hp'] and r['class_index']==m['class_index'] and r['split']==m['split']
            h=int(r['hp']);c=int(r['class_index'])
            out.writerow([m['source_url'].split('/')[-1].split('.')[0],CLASSES[c],h,[1797,1772,1750,1730][h],m['fault_diameter'].split()[0],['Healthy','Inner','Outer 6:00','Ball'][c],str(r['working_source_fs_hz'])+('*' if c==0 else ''),r['split'],r['window_count']])
    X=[];Y=[];H=[];W=[]
    for r in rows:
        h=int(r['hp'])
        if h==3:continue
        assert h in (0,1,2) and r['split']!='final'
        raw=np.load(PREP/(r['report_id']+'_prepared.npy'),allow_pickle=False)
        win=raw[:2048*int(r['window_count'])].reshape(-1,2048)
        X.extend(features(w) for w in win);W.extend(win);Y.extend([int(r['class_index'])]*len(win));H.extend([h]*len(win))
    X=np.array(X);W=np.array(W);Y=np.array(Y);H=np.array(H)
    tables={}
    loo=[['Held-out HP','Windows','Accuracy','Macro-F1']]
    for h in (0,1,2):
        x,z=normalize(X[H!=h],X[H==h]);p=mlp(x,Y[H!=h],z);loo.append([h,int(sum(H==h)),*score(Y[H==h],p)])
    tables['C1. Exploratory V1-shaped NN: leave one load out']=loo
    x,z=normalize(X[H<2],X[H==2]);pred=logistic(x,Y[H<2],z)
    tables['C2. Logistic baseline: train 0/1 HP, evaluate 2 HP']=[['Model','Accuracy','Macro-F1'],['Logistic regression',*score(Y[H==2],pred)],['Frozen V1 (reported)','1.0000','1.0000']]
    import tensorflow as tf
    norm=read_json(ROOT/'models/common/normalization_v1.json')
    print('Normalization keys',list(norm))
    mean=np.array(norm['mean'],dtype=np.float32);sd=np.array(norm['std'],dtype=np.float32)
    it=tf.lite.Interpreter(model_path=str(ROOT/'models/V1/model.tflite'));it.allocate_tensors();ii=it.get_input_details()[0]['index'];oi=it.get_output_details()[0]['index']
    rng=np.random.default_rng(462);noise=rng.standard_normal(W[H==2].shape);raw=W[H==2]
    out=[['SNR (dB)','Windows','Accuracy','Macro-F1']]
    for snr in (None,30,20,10,0):
        r=raw if snr is None else raw+noise*np.sqrt(np.mean(raw.astype(float)**2,axis=1,keepdims=True)/(10**(snr/10)))/np.maximum(np.sqrt(np.mean(noise**2,axis=1,keepdims=True)),1e-12)
        pred=[]
        for w in r:
            z=((features(w.astype('float32'))-mean)/sd).astype('float32')
            it.set_tensor(ii,z.reshape(1,17));it.invoke();pred.append(int(np.argmax(it.get_tensor(oi))))
        out.append(['Clean' if snr is None else snr,len(raw),*score(Y[H==2],np.array(pred))])
    tables['C3. Frozen V1 on 2 HP + Gaussian noise (seed 462)']=out
    p=next((ROOT/'runs/device_mqtt').glob('alert-*/outcomes.json'));run=read_json(p)
    predictions=[a['result']['class_index'] for a in run['windows'] if a['status']=='OK'];assert len(predictions)==118
    variants=[['Rule','Delay (windows)','False-alert windows','False rate']]
    for k,n in [(1,3),(2,3),(3,5),(4,5),(5,5)]:
        recent=[];healthy=0;active=False;delay=None;false=0
        for i,c in enumerate(predictions):
            recent=(recent+[c!=0])[-n:];healthy=healthy+1 if c==0 else 0;active=(active or sum(recent)>=k) and healthy<5
            if i<59 and active:false+=1
            if i>=59 and active and delay is None:delay=i-58
        variants.append([f'{k}-of-{n}',delay if delay else 'missed',false,f'{false/59:.4f}'])
    tables['C4. Stored alert predictions: healthy then outer race; not frozen']=variants
    (EVIDENCE/'extra_experiments.json').write_text(json.dumps({'source':'PC exploratory; no 3 HP waveform read; seed 462','tables':tables},indent=2),encoding='utf-8')
    # Re-render Fig 5 and actual/synthetic Fig 2; only 0 HP waveform.
    fig,ax=plt.subplots(figsize=(5.4,4.5));cm=np.diag([59]*4);im=ax.imshow(cm,cmap='Blues',vmin=0,vmax=59)
    for i in range(4):
        for j in range(4):ax.text(j,i,cm[i,j],ha='center',va='center',color='white' if i==j else '#123353')
    ax.set(xticks=range(4),yticks=range(4),xticklabels=CLASSES,yticklabels=CLASSES,xlabel='Predicted class',ylabel='True class',title='V1 FP32: 2 HP validation');plt.setp(ax.get_xticklabels(),rotation=25,ha='right');fig.tight_layout();fig.savefig(EVIDENCE/'confusion_revised.png',dpi=180);plt.close(fig)
    orig=load_nonfinal(meta[0],ROOT/'data/raw');prepared=prepare_recording(orig,48000)
    t=np.arange(48000)/48000;signal=np.sin(2*np.pi*10000*t);filtered=prepare_recording(signal,48000)
    fig,ax=plt.subplots(2,1,figsize=(9,7))
    for data,fs,label in [(orig,48000,'Original (assumed 48 kHz)'),(prepared,12000,'FIR 4:1, 12 kHz')]:
        fr,psd=welch(data,fs,nperseg=2048);ax[0].semilogy(fr,np.maximum(psd,1e-20),label=label)
    ax[0].axvline(6000,color='crimson',ls='--',label='6 kHz output Nyquist');ax[0].set(xlim=(0,24000),xlabel='Frequency (Hz)',ylabel='PSD',title='Healthy 0 HP: before and after anti-alias conversion');ax[0].legend()
    for data,fs,label in [(signal,48000,'10 kHz input'),(filtered,12000,'FIR-decimated output')]:
        fr,psd=welch(data,fs,nperseg=2048);ax[1].semilogy(fr,np.maximum(psd,1e-20),label=label)
    ax[1].axvline(2000,color='crimson',ls='--',label='Would-be alias at 2 kHz');ax[1].set(xlim=(0,12000),xlabel='Frequency (Hz)',ylabel='PSD',title='Synthetic 10 kHz rejection test');ax[1].legend();fig.tight_layout();fig.savefig(EVIDENCE/'resampling_revised.png',dpi=180);plt.close(fig)
    print(json.dumps(tables,indent=2))
if __name__=='__main__':main()
