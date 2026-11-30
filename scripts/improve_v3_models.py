"""Cycle 2: bounded, predeclared development experiments. No pristine holdout claim."""
import json,hashlib
from pathlib import Path
import numpy as np,pandas as pd,joblib
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler,RobustScaler
from sklearn.linear_model import LogisticRegression
from sklearn.ensemble import RandomForestClassifier,HistGradientBoostingClassifier
from atlas.v3.market import FEATURES,classes
from atlas.v3.evaluation import split_for_refit,metrics,fit_temperature,temperature,block_interval
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts/v3/cycle2';OUT.mkdir(parents=True,exist_ok=True)
SMALL=['move_1','move_5','move_20','rsi14','volatility_ratio','range_position','relative_volume']
GRID=[dict(id='original_lr',family='lr',features='all'),dict(id='lr_reduced',family='lr',features='small'),dict(id='lr_robust',family='lr',features='all',scaler='robust'),dict(id='lr_balanced',family='lr',features='small',balanced=True),dict(id='lr_recent',family='lr',features='small',recent=True),dict(id='boost_normalized',family='boost',features='all'),dict(id='boost_reduced',family='boost',features='small'),dict(id='rf_depth6',family='rf',features='small',depth=6),dict(id='rf_depth10',family='rf',features='all',depth=10),dict(id='lr_ten_year',family='lr',features='small',years=10)]
def inputs(d,s):
    cols=FEATURES if s['features']=='all' else SMALL
    x=d[cols].copy()
    if s['id']!='original_lr' and 'atr20' in x:x['atr20']=d.atr20/d.close.abs().clip(lower=20)
    return x

def model(s):
    if s['family']=='lr':return make_pipeline(RobustScaler() if s.get('scaler')=='robust' else StandardScaler(),LogisticRegression(C=.1,max_iter=2000,class_weight='balanced' if s.get('balanced') else None,random_state=17))
    if s['family']=='boost':return HistGradientBoostingClassifier(max_iter=100,max_leaf_nodes=15,min_samples_leaf=30,l2_regularization=1,learning_rate=.05,early_stopping=False,random_state=17)
    return RandomForestClassifier(n_estimators=150,max_depth=s['depth'],min_samples_leaf=20,max_features='sqrt',class_weight='balanced_subsample',n_jobs=1,random_state=17)

def fit(s,base,origin,k):
    m=model(s);kwargs={}
    if s.get('recent'):kwargs['logisticregression__sample_weight']=np.power(.5,(pd.Timestamp(origin)-base.date).dt.days/(2*365.25))
    m.fit(inputs(base,s),classes(base.z,k),**kwargs);return m

def evaluate(d,s,k,start,end):
    records=[]
    for month in pd.period_range(start,end,freq='M'):
        origin=month.start_time;test=d[(d.date>=origin)&(d.date<=min(month.end_time,pd.Timestamp(end)))&(d.target_date<=pd.Timestamp(end))]
        if test.empty:continue
        base,cal=split_for_refit(d,origin,s.get('years',5));m=fit(s,base,origin,k)
        t,supported=fit_temperature(m.predict_proba(inputs(cal,s)),classes(cal.z,k));p=m.predict_proba(inputs(test,s));pc=temperature(p,t)
        freq=(np.bincount(classes(base.z,k),minlength=3)+1)/(len(base)+3)
        for i,(_,r) in enumerate(test.iterrows()):records.append(dict(date=str(r.date.date()),target_date=str(r.target_date.date()),y=int(classes([r.z],k)[0]),p=p[i].tolist(),p_temperature=pc[i].tolist(),temperature_supported=supported,frequency=freq.tolist(),momentum=np.eye(3)[classes([r.momentum3],k)[0]].tolist()))
    return records

def score(records,key='p'):
    return metrics(np.array([r['y'] for r in records]),np.array([r[key] for r in records]))

def main():
    path=ROOT/'data/v3/market_dataset.parquet';d=pd.read_parquet(path).dropna(subset=FEATURES+['z','target_date']);k=json.loads((ROOT/'artifacts/v3/frozen_policy.json').read_text())['k']
    plan={'dataset_sha256':hashlib.sha256(path.read_bytes()).hexdigest(),'grid':GRID,'k':k,'selection':'Highest mean annual development macro-F1; break ties by log loss. Adopt only if later review supports benefit; no holdout claim.','periods':{'development':'2019-2023','validation':'2024','reused_benchmark':'2025-2026-10-30'},'warning':'All periods have previously been inspected. This cycle is exploratory.'}
    planpath=OUT/'plan.json'
    if planpath.exists() and json.loads(planpath.read_text())!=plan:raise ValueError('Plan changed; create new experiment directory')
    planpath.write_text(json.dumps(plan,indent=2));rows=[]
    for s in GRID:
        annual=[];loss=[]
        for year in range(2019,2024):
            dest=OUT/f"{s['id']}_{year}.json"
            if dest.exists():r=json.loads(dest.read_text())
            else:
                r=evaluate(d[d.target_date<'2024-01-01'],s,k,f'{year}-01-01',f'{year}-12-31');dest.write_text(json.dumps(r))
            a=score(r);annual.append(a['macro_f1']);loss.append(a['log_loss'])
        rows.append(dict(spec=s,macro_f1=float(np.mean(annual)),log_loss=float(np.mean(loss)),annual=annual));print(json.dumps(rows[-1]),flush=True)
    best=sorted(rows,key=lambda r:(-r['macro_f1'],r['log_loss']))[0]['spec']
    selection={'candidates':rows,'selected':best,'k':k,'status':'selected_before_reused_benchmark'};(OUT/'selection.json').write_text(json.dumps(selection,indent=2))
    val=evaluate(d[d.target_date<'2025-01-01'],best,k,'2024-01-01','2024-12-31');raw,cal=score(val),score(val,'p_temperature');usecal=cal['log_loss']<raw['log_loss'] and cal['brier']<=raw['brier'] and all(r['temperature_supported'] for r in val)
    key='p_temperature' if usecal else 'p'
    bench=evaluate(d,best,k,'2025-01-01','2026-10-30')
    y=np.array([r['y'] for r in bench]);p=np.array([r[key] for r in bench]);mom=np.array([r['momentum'] for r in bench])
    result={'selected':best,'calibration':key,'validation_raw':raw,'validation_calibrated':cal,'benchmark':score(bench,key),'frequency':score(bench,'frequency'),'momentum':score(bench,'momentum'),'interval_vs_momentum':block_interval(y,p,mom),'interpretation':'exploratory reused benchmark; no independent confirmation','validation_predictions':val,'benchmark_predictions':bench}
    (OUT/'results.json').write_text(json.dumps(result,indent=2));ref=d.date.max().to_period('M').start_time;base,tail=split_for_refit(d,ref,best.get('years',5));m=fit(best,base,ref,k);joblib.dump({'model':m,'spec':best,'k':k,'refit_date':str(ref.date()),'experimental':True},OUT/'experimental_model.joblib');print(json.dumps({k:v for k,v in result.items() if not k.endswith('predictions')}),flush=True)
if __name__=='__main__':main()
