"""Train-only normalization shared by training and the PC checker."""
import numpy as np


def fit_normalization(training_features):
    a=np.asarray(training_features,dtype=np.float64)
    if a.ndim!=2 or a.shape[1]!=17 or not len(a) or not np.isfinite(a).all():raise ValueError('Expected finite training features [n,17]')
    return a.mean(0).astype(np.float32),np.maximum(a.std(0),1e-6).astype(np.float32)


def normalize(a,mean,std):
    a=np.asarray(a,dtype=np.float32);mean=np.asarray(mean,dtype=np.float32);std=np.asarray(std,dtype=np.float32)
    if a.shape[-1]!=17 or mean.shape!=(17,) or std.shape!=(17,) or not np.isfinite(mean).all() or not np.isfinite(std).all() or np.any(std<1e-6):raise ValueError('Normalization shape/std mismatch')
    z=((a-mean)/std).astype(np.float32)
    if not np.isfinite(z).all():raise ValueError('Nonfinite normalized values')
    return z
