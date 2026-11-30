"""Logistic-only feature research. Existing labels, roll policy and live model unchanged."""
import numpy as np
import pandas as pd
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.preprocessing import StandardScaler,RobustScaler
from sklearn.linear_model import LogisticRegression
from .market import FEATURES,clean_bars,validate_registers,classes
from .research_cycle3 import CORE,CURVE,split,test_slice
from .evaluation import fit_temperature,temperature

NEUTRAL=['abs_move_1','abs_move_3','abs_move_5','abs_rsi']
RISK=['relative_atr','downside_share20','range_ratio5']
CANDLE=['body_atr','close_location','gap_atr']
FLOW=['signed_volume5','volume_ratio5_20','efficiency20']
LEAN=['move_1','move_3','move_10','relative_atr','relative_volume','efficiency20']
GROUPS={
 'core7':CORE,
 'lean':LEAN,
 'core_curve':CORE+CURVE,
 'core_curve_price':CORE+CURVE[:3],
 'core_liquidity':CORE+['log_next_volume','front_share'],
 'curve_risk':CORE+CURVE+RISK,
 'curve_candle':CORE+CURVE+CANDLE,
 'curve_flow':CORE+CURVE+FLOW,
 'curve_neutral':CORE+CURVE+NEUTRAL,
 'lean_curve':LEAN+CURVE,
 'lean_curve_neutral':LEAN+CURVE+NEUTRAL,
 'curve_without_rsi':[c for c in CORE+CURVE if c!='rsi14'],
 'curve_without_long_trend':[c for c in CORE+CURVE if c not in ['move_20','range_position']],
 'curve_seasonality':CORE+CURVE+['season_sin','season_cos','days_to_expiry'],
 'original12':FEATURES,
}

def extend(d,bars,calendar):
    sessions=pd.DatetimeIndex(pd.to_datetime(calendar.loc[calendar.eligible.eq(True),'date']))
    q=pd.to_datetime(calendar.loc[calendar.reconciliation_status.eq('quarantined'),'date'])
    good,_=clean_bars(bars.loc[~pd.to_datetime(bars.date).isin(q)],sessions)
    needed=set(d.contract);pieces=[]
    for contract,g in good.groupby('contract'):
        if contract not in needed:continue
        b=g.set_index('date').sort_index().reindex(sessions)
        valid=b[['open','high','low','close','volume']].notna().all(axis=1);groups=(~valid).cumsum()
        for _,b in b.loc[valid].groupby(groups[valid]):
            c=b.close;delta=c.diff();v=b.volume;f=pd.DataFrame(index=b.index)
            f['move10_raw']=c-c.shift(10)
            f['downside_share20']=delta.clip(upper=0).pow(2).rolling(20).sum()/delta.pow(2).rolling(20).sum().replace(0,np.nan)
            f['range5_raw']=(b.high-b.low).rolling(5).mean()
            f['signed_volume5']=(np.sign(delta)*v).rolling(5).sum()/v.rolling(5).sum().replace(0,np.nan)
            f['volume_ratio5_20']=v.rolling(5).mean()/v.rolling(20).mean().replace(0,np.nan)
            f['efficiency20']=(c-c.shift(20)).abs()/delta.abs().rolling(20).sum().replace(0,np.nan)
            f['contract']=contract;f.index.name='date';pieces.append(f.reset_index())
    extra=pd.concat(pieces,ignore_index=True)
    out=d.merge(extra,on=['date','contract'],how='left',validate='one_to_one')
    out['move_3']=out.momentum3
    out['move_10']=out.move10_raw/out.atr20
    out['range_ratio5']=out.range5_raw/out.atr20
    for name in ['move_1','move_3','move_5']:out['abs_'+name]=out[name].abs()
    out['abs_rsi']=out.rsi14.abs()
    return out.drop(columns=['move10_raw','range5_raw'])

def make_model(s):
    scaler=RobustScaler() if s.get('scaler')=='robust' else StandardScaler()
    m=LogisticRegression(C=s.get('C',.1),solver='lbfgs',max_iter=3000,class_weight='balanced' if s.get('balanced',True) else None,random_state=17)
    return make_pipeline(SimpleImputer(strategy='median',add_indicator=True,keep_empty_features=True),scaler,m)

def evaluate(d,s,k,start,end):
    cols=GROUPS[s['features']];records=[]
    for origin in pd.date_range(start,end,freq='MS'):
        test=test_slice(d,origin,end)
        if test.empty:continue
        train,cal=split(d,origin,s['window']);m=make_model(s);y=classes(train.z,k);kwargs={}
        if s.get('half_life'):kwargs['logisticregression__sample_weight']=np.power(.5,(origin-train.date).dt.days/(s['half_life']*365.25))
        m.fit(train[cols],y,**kwargs)
        t,supported=fit_temperature(m.predict_proba(cal[cols]),classes(cal.z,k))
        p=m.predict_proba(test[cols]);pc=temperature(p,t);freq=(np.bincount(y,minlength=3)+1)/(len(y)+3)
        for i,(_,r) in enumerate(test.iterrows()):records.append({'date':str(r.date.date()),'target_date':str(r.target_date.date()),'contract':r.contract,'y':int(classes([r.z],k)[0]),'p':p[i].tolist(),'pc':pc[i].tolist(),'calibratable':supported,'temperature':t,'frequency':freq.tolist(),'momentum':np.eye(3)[classes([r.momentum3],k)[0]].tolist(),'train_n':len(train)})
    return records
