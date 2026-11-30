"""Isolated exploratory research; never overwrites the production policy."""
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler, RobustScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier, ExtraTreesClassifier
from sklearn.svm import SVC
from .market import FEATURES, clean_bars, validate_registers, classes
from .evaluation import fit_temperature, temperature

CORE=['move_1','move_5','move_20','rsi14','volatility_ratio','range_position','relative_volume']
CURVE=['spread_atr','curvature_atr','spread_change5','log_next_volume']
EXTRA=['front_share','days_to_expiry','season_sin','season_cos','body_atr','close_location','gap_atr','relative_atr']
SETS={'original':FEATURES,'core':CORE,'curve':CORE+CURVE,'full':CORE+CURVE+EXTRA}

def enrich(dataset,bars,calendar,expiries,allow_preliminary=False):
    sessions=validate_registers(calendar,expiries,allow_reconciled=True)
    q=pd.to_datetime(calendar.loc[calendar.reconciliation_status.eq('quarantined'),'date'])
    good,rejected=clean_bars(bars.loc[~pd.to_datetime(bars.date).isin(q)],sessions,allow_preliminary=allow_preliminary)
    b=good.set_index(['date','contract']).sort_index()
    ex=expiries.copy();ex['last_trade_date']=pd.to_datetime(ex.last_trade_date)
    ex=ex.sort_values('last_trade_date').set_index('contract');ids=ex.index.tolist()
    def get(date,contract):
        if (date,contract) not in b.index:return None
        r=b.loc[(date,contract)]
        return r if r.volume>0 else None
    out=[]
    for _,r in dataset.iterrows():
        date=r.date;c=r.contract;atr=r.atr20;pos=sessions.get_loc(date)
        x={k:np.nan for k in CURVE+EXTRA};x.update(date=date,contract=c)
        row=get(date,c)
        next_ids=ids[ids.index(c)+1:ids.index(c)+3]
        usable=[n for n in next_ids if ex.loc[n,'reconciliation_status']!='quarantined']
        n=next_ids[0] if next_ids and next_ids[0] in usable else None
        n2=next_ids[1] if len(next_ids)>1 and next_ids[1] in usable else None
        nxt=get(date,n) if n else None;far=get(date,n2) if n2 else None
        if row is not None:
            x['body_atr']=(row.close-row.open)/atr
            x['close_location']=(row.close-row.low)/(row.high-row.low) if row.high>row.low else .5
            prev=get(sessions[pos-1],c) if pos else None
            if prev is not None:x['gap_atr']=(row.open-prev.close)/atr
            x['relative_atr']=atr/max(abs(row.close),20.)
            if nxt is not None:
                x['spread_atr']=(row.close-nxt.close)/atr
                x['log_next_volume']=np.log1p(nxt.volume)-np.log1p(row.volume)
                if far is not None:
                    x['curvature_atr']=(row.close-2*nxt.close+far.close)/atr
                    x['front_share']=row.volume/(row.volume+nxt.volume+far.volume)
                if pos>=5:
                    then=sessions[pos-5];a=get(then,c);z=get(then,n)
                    if a is not None and z is not None:x['spread_change5']=((row.close-nxt.close)-(a.close-z.close))/atr
        expiry=ex.loc[c,'last_trade_date']
        x['days_to_expiry']=int(((sessions>date)&(sessions<=expiry)).sum())
        angle=2*np.pi*(date.dayofyear-1)/365.25
        x['season_sin']=np.sin(angle);x['season_cos']=np.cos(angle)
        out.append(x)
    return dataset.merge(pd.DataFrame(out),on=['date','contract'],validate='one_to_one')

def split(d,origin,window):
    mature=d[d.target_date<pd.Timestamp(origin)].sort_values('date')
    cal_dates=mature.date.drop_duplicates().tail(126)
    if len(cal_dates)<126:raise ValueError('Calibration tail too short')
    cal=mature[mature.date.isin(cal_dates)];start=cal.date.min()
    train=mature[mature.target_date<start]
    if window!='expanding':train=train[train.date>=start-pd.DateOffset(years=int(window))]
    if len(train)<500:raise ValueError('Insufficient training observations')
    return train,cal

def test_slice(d,origin,end):
    origin=pd.Timestamp(origin);month_end=origin+pd.offsets.MonthEnd(0)
    # Labels can cross the refit boundary. Only the overall evaluation end gates them.
    return d[(d.date>=origin)&(d.date<=min(month_end,pd.Timestamp(end)))&(d.target_date<=pd.Timestamp(end))]

def make_model(spec):
    family=spec['family']
    if family=='lr':
        estimator=LogisticRegression(C=spec.get('C',.1),max_iter=2500,class_weight='balanced' if spec.get('balanced') else None,random_state=17)
    elif family=='boost':estimator=HistGradientBoostingClassifier(max_iter=spec.get('iters',150),max_leaf_nodes=spec.get('leaves',7),min_samples_leaf=40,l2_regularization=10,learning_rate=.035,early_stopping=False,random_state=17)
    elif family in ('rf','extra'):
        cls=RandomForestClassifier if family=='rf' else ExtraTreesClassifier
        estimator=cls(n_estimators=200,max_depth=8,min_samples_leaf=spec.get('leaf',20),max_features=.7,class_weight='balanced',n_jobs=1,random_state=17)
    elif family=='svm':estimator=SVC(C=spec.get('C',.5),kernel='rbf',gamma='scale',class_weight='balanced',probability=False,decision_function_shape='ovr',random_state=17)
    else:raise ValueError(family)
    steps=[SimpleImputer(strategy='median',add_indicator=True,keep_empty_features=True)]
    if family in ('lr','svm'):steps.append(RobustScaler() if spec.get('robust') else StandardScaler())
    return make_pipeline(*steps,estimator)

def probabilities(model,x,family):
    if family!='svm':return model.predict_proba(x)
    # Explicit exploratory score-to-probability transform, followed by chronological temperature calibration.
    a=model.decision_function(x);a-=a.max(axis=1,keepdims=True);p=np.exp(a);return p/p.sum(axis=1,keepdims=True)

def evaluate(d,spec,k,start,end):
    columns=SETS[spec['features']];records=[]
    for origin in pd.date_range(start,end,freq='MS'):
        test=test_slice(d,origin,end)
        if test.empty:continue
        train,cal=split(d,origin,spec['window']);m=make_model(spec);y=classes(train.z,k)
        kwargs={}
        if spec.get('recent'):
            kwargs[next(reversed(m.named_steps))+'__sample_weight']=np.power(.5,(origin-train.date).dt.days/(3*365.25))
        m.fit(train[columns],y,**kwargs)
        pt=probabilities(m,cal[columns],spec['family']);t,supported=fit_temperature(pt,classes(cal.z,k))
        p=probabilities(m,test[columns],spec['family']);pc=temperature(p,t)
        frequency=(np.bincount(y,minlength=3)+1)/(len(y)+3)
        for i,(_,r) in enumerate(test.iterrows()):
            records.append(dict(date=str(r.date.date()),target_date=str(r.target_date.date()),contract=r.contract,y=int(classes([r.z],k)[0]),p=p[i].tolist(),pc=pc[i].tolist(),calibratable=supported,temperature=t,frequency=frequency.tolist(),momentum=np.eye(3)[classes([r.momentum3],k)[0]].tolist(),train_n=len(train),train_last_target=str(train.target_date.max().date()),cal_last_target=str(cal.target_date.max().date())))
    return records
