"""Approved research-primary model. No claim of a validated forecasting edge."""
import hashlib,json
import numpy as np
import pandas as pd
import joblib
from atlas.storage import read_json,write_json
from .market import FEATURES,classes
from .research_cycle3 import CORE,CURVE,enrich,split
from sklearn.pipeline import make_pipeline
from sklearn.impute import SimpleImputer
from sklearn.ensemble import HistGradientBoostingClassifier
from .evaluation import fit_temperature,temperature,make_model as logistic_model,split_for_refit
from .store import canonical,Store

PARAMETERS=dict(max_iter=150,max_leaf_nodes=7,min_samples_leaf=40,l2_regularization=10,learning_rate=.035,early_stopping=False,random_state=17)
COLUMNS=CORE+CURVE
SPEC={'id':'boost_curve','family':'boost','features':'curve','window':5}

def policy(root):
    p=read_json(root/'config/v3/market_primary.json')
    if p['features']!=COLUMNS or p['spec']!=SPEC or p.get('parameters')!=PARAMETERS:raise ValueError('Primary configuration differs from approved experiment')
    return p

def inputs(root,d):
    return enrich(d,pd.read_parquet(root/'data/v3/finz/bars.parquet'),pd.read_csv(root/'config/v3/sessions.csv'),pd.read_csv(root/'config/v3/expiries.csv'))

def fitted(root,d,refit,p):
    mature=d.dropna(subset=FEATURES+['z','target_date'])
    base,cal=split(mature,refit,5)
    signature=hashlib.sha256(pd.util.hash_pandas_object(pd.concat([base,cal])[['date','target_date','z']+list(dict.fromkeys(COLUMNS+FEATURES))],index=False).values.tobytes()+canonical(p).encode()).hexdigest()
    path=root/'artifacts/v3/primary_models'/f'{signature}.joblib'
    if path.exists():return joblib.load(path)
    m=make_pipeline(SimpleImputer(strategy='median',add_indicator=True,keep_empty_features=True),HistGradientBoostingClassifier(**PARAMETERS));m.fit(base[COLUMNS],classes(base.z,p['k']))
    t,supported=fit_temperature(m.predict_proba(cal[COLUMNS]),classes(cal.z,p['k']))
    old=read_json(root/'artifacts/v3/frozen_policy.json')
    if old['k']!=p['k']:raise ValueError('Comparison models must share the same target threshold')
    lb,lc=split_for_refit(mature,refit,old['spec']['years']);lm=logistic_model(old['spec']);lm.fit(lb[FEATURES],classes(lb.z,p['k']))
    lt,ls=fit_temperature(lm.predict_proba(lc[FEATURES]),classes(lc.z,p['k'])) if old['calibration']=='temperature' else (1.,False)
    result={'model':m,'temperature':t,'supported':supported,'logistic':lm,'logistic_temperature':lt,'logistic_supported':ls,'signature':signature,'refit_date':str(pd.Timestamp(refit).date()),'policy_id':p['policy_id'],'train_rows':len(base),'last_training_target':str(base.target_date.max().date()),'last_calibration_target':str(cal.target_date.max().date())}
    path.parent.mkdir(parents=True,exist_ok=True);joblib.dump(result,path)
    return result

def predict(bundle,row,p):
    if not np.isfinite(row[COLUMNS].astype(float)).all():raise ValueError('Current contract-spread or core inputs unavailable; no live imputation')
    names=['bearish','neutral','bullish']
    a=temperature(bundle['model'].predict_proba(row[COLUMNS].to_frame().T.astype(float)),bundle['temperature'])[0]
    b=temperature(bundle['logistic'].predict_proba(row[FEATURES].to_frame().T.astype(float)),bundle['logistic_temperature'])[0]
    def pack(v):return {'direction':names[int(v.argmax())],'probabilities':dict(zip(names,map(float,v)))}
    return a,{'logistic':pack(b),'momentum':{'direction':names[int(classes([row.momentum3],p['k'])[0])],'method':'same-contract three-session momentum rule; no probability estimate'}}

def score_outcomes(root,now):
    now=pd.Timestamp(now)
    if now.tzinfo is None:raise ValueError('Scoring time requires timezone')
    store=Store(root,'curator');b=pd.read_parquet(root/'data/v3/finz/bars.parquet');b['date']=pd.to_datetime(b.date)
    if b.duplicated(['date','contract']).any():raise ValueError('Resolve duplicate price vintages before scoring')
    count=0;prior={r['key'] for r in store.records('outcome')}
    for r in store.records('forecast'):
        f=r['payload']
        if f.get('reconstructed'):continue
        if r['id'] in prior or pd.Timestamp(f['target_close_at'])>=now or pd.Timestamp(f['issued_at'])>=pd.Timestamp(f['target_close_at']):continue
        rows=b[(b.contract==f['contract'])&(b.date==pd.Timestamp(f['target_date']))&b.status.eq('final')]
        if len(rows)!=1:continue
        v=rows.iloc[0]
        if not np.isfinite([v.open,v.high,v.low,v.close]).all() or v.low>min(v.open,v.close) or v.high<max(v.open,v.close) or v.high<v.low:continue
        close=float(v.close);actual='bullish' if close>f['neutral_upper'] else 'bearish' if close<f['neutral_lower'] else 'neutral'
        forecasts={'primary':{'direction':f['direction']},**f.get('comparison_models',{})}
        store.append('outcome',r['id'],{'forecast_id':r['id'],'policy_id':f['policy_id'],'contract':f['contract'],'reference_date':f['reference_date'],'target_date':f['target_date'],'target_close':close,'actual_direction':actual,'correct':{k:x['direction']==actual for k,x in forecasts.items()},'scored_at':now.isoformat(),'price_source':'FinzData final supplied daily close; observed at scoring time'})
        count+=1
    return {'status':'scored','new_outcomes':count,'notice':'Only forecasts recorded before their outcomes are eligible.'}
