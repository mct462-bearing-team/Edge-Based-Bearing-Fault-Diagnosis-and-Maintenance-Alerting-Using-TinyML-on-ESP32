"""Train/export a provisional FP32 V1, using training and validation only."""
import os
import tempfile
os.environ.setdefault('MPLCONFIGDIR',os.path.join(tempfile.gettempdir(),'mct462-mpl-cache'))
os.environ.setdefault('TF_DETERMINISTIC_OPS','1')
os.environ.setdefault('TF_NUM_INTRAOP_THREADS','2')
os.environ.setdefault('TF_NUM_INTEROP_THREADS','2')
import argparse
import gzip
import platform
import uuid
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np
import tensorflow as tf

from ml.feature_reference import FEATURE_NAMES, features
from ml.normalization import fit_normalization, normalize
from pc.common import CLASSES, EVIDENCE, PREP, PRIVATE, ROOT, classification, read_json, sha, write_csv, write_json


def c_array(path,name,blob):
    rows=[', '.join(f'0x{b:02x}' for b in blob[i:i+16]) for i in range(0,len(blob),16)]
    Path(path).write_text('#pragma once\n#include <stdint.h>\n#include <stddef.h>\n'
                         +f'alignas(16) static const unsigned char {name}[] = {{\n  '+',\n  '.join(rows)
                         +f'\n}};\nstatic const unsigned int {name}_len = {len(blob)};\n',encoding='utf-8')


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--config',type=Path,default=ROOT/'ml/config_v1.json')
    args=parser.parse_args(argv)
    cfg=read_json(args.config); prep=read_json(EVIDENCE/'preparation_summary.json')
    if prep['final_waveform_reads'] != 0: raise ValueError('Final access guard failed')
    tf.keras.utils.set_random_seed(cfg['seed'])
    tf.config.experimental.enable_op_determinism()
    a=np.load(PREP/'train_features.npy',allow_pickle=False)
    b=np.load(PREP/'validation_features.npy',allow_pickle=False)
    y=np.load(PRIVATE/'train_labels.npy',allow_pickle=False)
    vy=np.load(PRIVATE/'validation_labels.npy',allow_pickle=False)
    if a.shape != (len(y),17) or b.shape != (len(vy),17):raise ValueError('Feature/label mismatch')
    mean,std=fit_normalization(a)
    za,zb=normalize(a,mean,std),normalize(b,mean,std)
    common=ROOT/'models/common';out=ROOT/'models/V1'
    common.mkdir(parents=True,exist_ok=True);out.mkdir(parents=True,exist_ok=True)
    norm=dict(status='DRAFT',feature_names=list(FEATURE_NAMES),mean=mean.tolist(),std=std.tolist(),std_floor=1e-6,
              fit_split='train',fit_hp=[0,1],fit_windows=len(a),feature_reference_sha256=sha(ROOT/'ml/feature_reference.py'),
              training_features_sha256=sha(PREP/'train_features.npy'),preparation_id=prep['preparation_id'],
              arithmetic='float32 (feature - mean) / std; population std, no clipping',source_rate_policy=prep['policy'])
    write_json(common/'normalization_v1.json',norm)
    def floats(values):return ', '.join(f'{float(v):.9e}f' for v in values)
    (common/'norm_constants.h').write_text('#pragma once\n// DRAFT; training-only, feature order v1.\n'
        +f'static const float norm_mean[17] = {{{floats(mean)}}};\n'
        +f'static const float norm_std[17] = {{{floats(std)}}};\n',encoding='utf-8')
    model=tf.keras.Sequential([tf.keras.layers.Input((17,)),tf.keras.layers.Dense(32,activation='relu'),
                               tf.keras.layers.Dense(16,activation='relu'),tf.keras.layers.Dense(4,activation='softmax')])
    model.compile(optimizer=tf.keras.optimizers.Adam(cfg['learning_rate']),loss='sparse_categorical_crossentropy')
    weights=len(y)/(4*np.bincount(y,minlength=4))
    history=[];best=(-1.0,-float('inf'));best_weights=None;best_epoch=0
    rng=np.random.default_rng(cfg['seed'])
    def loss(prob,labels): return float(-np.log(np.maximum(prob[np.arange(len(labels)),labels],1e-7)).mean())
    for epoch in range(1,cfg['epochs']+1):
        order=rng.permutation(len(y))
        for start in range(0,len(y),cfg['batch_size']):
            ix=order[start:start+cfg['batch_size']]
            model.train_on_batch(za[ix],y[ix],sample_weight=weights[y[ix]].astype(np.float32))
        tp=model(za,training=False).numpy();vp=model(zb,training=False).numpy()
        tm,vm=classification(y,tp.argmax(1)),classification(vy,vp.argmax(1))
        vl=loss(vp,vy)
        history.append(dict(epoch=epoch,loss=loss(tp,y),accuracy=tm['accuracy'],val_loss=vl,val_accuracy=vm['accuracy'],val_macro_f1=vm['macro_f1']))
        if (vm['macro_f1'],-vl)>best:
            best=(vm['macro_f1'],-vl);best_weights=model.get_weights();best_epoch=epoch
        if epoch % 20 == 0: print('EPOCH',epoch,'val macro-F1',round(vm['macro_f1'],4),flush=True)
    model.set_weights(best_weights)
    (PREP/'v1_checkpoint').mkdir(exist_ok=True)
    model.save(PREP/'v1_checkpoint/model.keras')
    converter=tf.lite.TFLiteConverter.from_keras_model(model)
    converter.target_spec.supported_ops=[tf.lite.OpsSet.TFLITE_BUILTINS]
    blob=converter.convert()
    for name in ('model.tflite','v1_fp32.tflite'):(out/name).write_bytes(blob)
    c_array(out/'v1_fp32.h','v1_fp32',blob)
    (out/'v1_fp32.tflite.gz').write_bytes(gzip.compress(blob,mtime=0))
    interpreter=tf.lite.Interpreter(model_content=blob,num_threads=1);interpreter.allocate_tensors()
    inp=interpreter.get_input_details()[0];op=interpreter.get_output_details()[0]
    if inp['dtype']!=np.float32 or inp['shape'].tolist()!=[1,17] or op['shape'].tolist()!=[1,4]:raise ValueError('V1 tensor mismatch')
    preds=[]
    for row in zb:
        interpreter.set_tensor(inp['index'],row[None,:]);interpreter.invoke()
        preds.append(interpreter.get_tensor(op['index'])[0].copy())
    probs=np.asarray(preds);reference=model(zb,training=False).numpy()
    if not np.isfinite(probs).all() or not np.allclose(probs.sum(1),1,atol=1e-5):raise ValueError('Invalid TFLite probabilities')
    metrics=classification(vy,probs.argmax(1))
    metrics.update(split='2_HP_validation',status='PROVISIONAL_PC_ONLY',selected_epoch=best_epoch,
                   keras_tflite_max_abs_difference=float(np.max(np.abs(probs-reference))),
                   keras_tflite_class_agreement=int(np.sum(probs.argmax(1)==reference.argmax(1))),
                   final_waveform_reads=0,model_sha256=sha(out/'model.tflite'),source_rate_policy=prep['policy'],
                   normalization_sha256=sha(common/'normalization_v1.json'),preparation_id=prep['preparation_id'],
                   caveat='One validation recording per class; correlated windows are not independent trials.')
    if metrics['keras_tflite_class_agreement']!=len(vy):raise ValueError('Keras/TFLite argmax disagreement')
    write_json(EVIDENCE/'v1_validation.json',metrics)
    write_csv(EVIDENCE/'training_history.csv',history)
    manifest=dict(variant='V1',status='PROVISIONAL_PC_ONLY_A_B_C_APPROVAL_PENDING',input_shape=[1,17],output_shape=[1,4],
                  input_dtype='float32',output_dtype='float32',class_names=CLASSES,parameters=model.count_params(),layers=cfg['layers'],
                  model_sha256=metrics['model_sha256'],raw_model_bytes=len(blob),gzip_model_bytes=len(gzip.compress(blob,mtime=0)),
                  deployed_flash_bytes=None,esp32_feature_time_us=None,esp32_inference_time_us=None,
                  normalization_sha256=metrics['normalization_sha256'],feature_reference_sha256=norm['feature_reference_sha256'],
                  config=cfg,config_sha256=sha(args.config),training_code_sha256=sha(Path(__file__)),source_rate_policy=prep['policy'],
                  validation_metrics=metrics,python=platform.python_version(),tensorflow=tf.__version__,numpy=np.__version__)
    write_json(out/'model_manifest.json',manifest)
    fig,ax=plt.subplots(1,2,figsize=(10,4),constrained_layout=True)
    for name,axis in [('loss',ax[0]),('accuracy',ax[1])]:
        axis.plot([h['epoch'] for h in history],[h[name] for h in history],label='training')
        axis.plot([h['epoch'] for h in history],[h['val_'+name] for h in history],label='2 HP validation')
        axis.axvline(best_epoch,color='gray',ls='--');axis.set(xlabel='Epoch',ylabel=name);axis.legend()
    fig.savefig(EVIDENCE/'training_curves.png',dpi=180);plt.close(fig)
    fig,ax=plt.subplots(figsize=(6,5),constrained_layout=True)
    cm=np.array(metrics['confusion_matrix']);ax.imshow(cm,cmap='Blues')
    for i in range(4):
        for j in range(4):ax.text(j,i,str(cm[i,j]),ha='center',va='center')
    ax.set(xticks=range(4),yticks=range(4),xticklabels=CLASSES,yticklabels=CLASSES,xlabel='Predicted',ylabel='True',title='V1 FP32 - 2 HP validation (provisional rate policy)')
    fig.savefig(EVIDENCE/'confusion_matrix.png',dpi=180);plt.close(fig)
    np.save(PRIVATE/'validation_probabilities.npy',probs,allow_pickle=False)
    parity=PREP/'parity';parity.mkdir(exist_ok=True)
    selection=np.concatenate([np.flatnonzero(vy==c)[:5] for c in range(4)])
    selection=rng.permutation(selection)
    windows=np.load(PREP/'validation_windows.npy',allow_pickle=False)[selection]
    ids=[str(uuid.uuid4()) for _ in selection]
    (parity/'raw_validation_windows.h').write_text('#pragma once\n// RAW ONLY; shuffled, neutral IDs. No labels. 20 x 2048 floats in flash.\n'
        +'static const char * const parity_window_ids[20] = {'+', '.join('"'+s+'"' for s in ids)+'};\n'
        +'static const float parity_raw_windows[20][2048] = {\n'+',\n'.join('{'+floats(w)+'}' for w in windows)+'\n};\n',encoding='utf-8')
    write_json(PRIVATE/'parity_expected.json',[dict(window_id=wid,validation_index=int(ix),true_class=int(vy[ix]),
        features=b[ix].tolist(),normalized=zb[ix].tolist(),probabilities=probs[ix].tolist(),predicted_class=int(probs[ix].argmax())) for wid,ix in zip(ids,selection)])
    write_json(EVIDENCE/'parity_kit_summary.json',dict(windows=20,samples_per_window=2048,raw_float_bytes=20*2048*4,
        raw_header_sha256=sha(parity/'raw_validation_windows.h'),contains_labels=False,device_run='NOT_MEASURED',
        expected_outputs_location='ignored private evaluator directory',model_sha256=metrics['model_sha256']))
    print('V1',metrics['accuracy'],metrics['macro_f1'],'epoch',best_epoch,'raw/gzip',len(blob),manifest['gzip_model_bytes'],flush=True)
    return manifest


if __name__=='__main__':main()
