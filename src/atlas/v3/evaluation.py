"""Predeclared development utilities. Holdout remains locked until policy freeze."""
import numpy as np
import pandas as pd
from scipy.optimize import minimize_scalar
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import f1_score,balanced_accuracy_score,log_loss,confusion_matrix,precision_recall_fscore_support
from .market import FEATURES,classes


def candidate_grid():
    for years in [5,10]:
        for c in [.01,.1,1,10]:yield {'family':'logistic','years':years,'C':c}
        for leaves in [7,15]:
            for iters in [100,200]:
                for l2 in [1,10]:yield {'family':'boosting','years':years,'max_leaf_nodes':leaves,'max_iter':iters,'l2_regularization':l2}

def make_model(spec):
    if spec['family']=='logistic':return make_pipeline(StandardScaler(),LogisticRegression(C=spec['C'],solver='lbfgs',max_iter=2000,random_state=17))
    return HistGradientBoostingClassifier(loss='log_loss',learning_rate=.05,max_leaf_nodes=spec['max_leaf_nodes'],max_iter=spec['max_iter'],l2_regularization=spec['l2_regularization'],min_samples_leaf=30,early_stopping=False,random_state=17)

def split_for_refit(d,origin,years):
    origin=pd.Timestamp(origin);mature=d[d.target_date<origin].sort_values('date')
    tail=mature.date.drop_duplicates().tail(126)
    if len(tail)<126:raise ValueError('Calibration tail too short')
    cal=mature[mature.date.isin(tail)]
    start=cal.date.min();base=mature[(mature.target_date<start)&(mature.date>=start-pd.DateOffset(years=years))]
    window_start=start-pd.DateOffset(years=years)
    # A quarantined first month is not evidence that the archive starts too late.
    # Preserve the exact time window and require substantial usable coverage.
    if d.date.min()>window_start or len(base)<200*years:
        raise ValueError('Training archive/window coverage insufficient')
    return base,cal

def temperature(p,t):
    a=np.log(np.clip(p,1e-12,1))/t;a-=a.max(axis=1,keepdims=True);q=np.exp(a);return q/q.sum(axis=1,keepdims=True)

def fit_temperature(p,y):
    if min(np.bincount(y,minlength=3))<30:return 1.,False
    result=minimize_scalar(lambda t:log_loss(y,temperature(p,t),labels=[0,1,2]),bounds=(.25,4),method='bounded')
    return float(result.x),True

def metrics(y,p):
    pred=p.argmax(axis=1);pr,rc,f,s=precision_recall_fscore_support(y,pred,labels=[0,1,2],zero_division=0)
    return {'n':len(y),'macro_f1':float(f1_score(y,pred,labels=[0,1,2],average='macro',zero_division=0)),
      'balanced_accuracy':float(balanced_accuracy_score(y,pred)),'log_loss':float(log_loss(y,p,labels=[0,1,2])),
      'brier':float(np.mean(np.sum((p-np.eye(3)[y])**2,axis=1))),
      'confusion_matrix':confusion_matrix(y,pred,labels=[0,1,2]).tolist(),'class_order':['bearish','neutral','bullish'],'precision':pr.tolist(),'recall':rc.tolist(),'counts':s.tolist()}

def threshold_candidates(d):
    old=d[(d.date>='2013-01-01')&(d.target_date<'2019-01-01')].dropna(subset=['z'])
    if old.empty:raise ValueError('2013–2018 threshold history missing')
    return {str(q):float(old.z.abs().quantile(q)) for q in [.25,1/3,.4]}

def select_threshold(d):
    choices=[]
    for quantile,k in threshold_candidates(d).items():
        shares=[]
        for year in range(2019,2024):
            g=d[(d.date.dt.year==year)&(d.target_date<pd.Timestamp(year+1,1,1))].dropna(subset=['z'])
            if g.empty:break
            p=np.bincount(classes(g.z,k),minlength=3)/len(g)
            if min(p)<.15 or not .20<=p[1]<=.45:break
            shares.append(p[1])
        if len(shares)==5:choices.append((abs(float(quantile)-1/3),float(np.std(shares)),k))
    if not choices:raise ValueError('No threshold passes predeclared class-balance gates; review target before test')
    return sorted(choices)[0][2]

def walk_forward(d,spec,k,start,end):
    d=d.dropna(subset=FEATURES+['z','target_date']).copy();records=[]
    for month in pd.period_range(start,end,freq='M'):
        origin=month.start_time
        test=d[(d.date>=origin)&(d.date<=min(month.end_time,pd.Timestamp(end)))&(d.target_date<=pd.Timestamp(end))]
        if test.empty:continue
        base,cal=split_for_refit(d,origin,spec['years'])
        y=classes(base.z,k)
        if len(set(y))!=3:raise ValueError('Base training lacks a class')
        model=make_model(spec);model.fit(base[FEATURES],y)
        t,calibratable=fit_temperature(model.predict_proba(cal[FEATURES]),classes(cal.z,k))
        p=model.predict_proba(test[FEATURES]);pc=temperature(p,t)
        freq=(np.bincount(y,minlength=3)+1)/(len(y)+3);major=np.eye(3)[int(np.bincount(y,minlength=3).argmax())]
        for i,(_,r) in enumerate(test.iterrows()):
            records.append({'date':str(r.date.date()),'target_date':str(r.target_date.date()),'y':int(classes([r.z],k)[0]),'p':p[i].tolist(),'p_temperature':pc[i].tolist(),'temperature_supported':calibratable,'frequency':freq.tolist(),'majority':major.tolist(),'neutral':[0,1,0],'momentum':np.eye(3)[classes([r.momentum3],k)[0]].tolist()})
    return records

def block_interval(y,p,baseline,block=20,repeats=1000,accepted=None):
    if len(y)<block:raise ValueError('Not enough origins for block bootstrap')
    rng=np.random.default_rng(17);scores=[];n=len(y)
    for _ in range(repeats):
        starts=rng.integers(0,n-block+1,size=int(np.ceil(n/block)))
        idx=np.concatenate([np.arange(s,s+block) for s in starts])[:n]
        if accepted is not None:
            idx=idx[np.asarray(accepted)[idx]]
            if len(idx)==0:continue
        scores.append(f1_score(y[idx],p[idx].argmax(1),average='macro',labels=[0,1,2],zero_division=0)-f1_score(y[idx],baseline[idx].argmax(1),average='macro',labels=[0,1,2],zero_division=0))
    return np.quantile(scores,[.025,.975]).tolist()
