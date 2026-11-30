"""Resumable 2019–2023 model comparison; no implicit final-test access."""
import hashlib,json
import pandas as pd
import numpy as np
from atlas.storage import write_json,read_json
from .evaluation import select_threshold,candidate_grid,walk_forward,metrics
from .store import canonical

def develop(root):
    path=root/'data/v3/market_dataset.parquet'
    if not path.exists():raise ValueError('Build and audit the market dataset first')
    d=pd.read_parquet(path);d['date']=pd.to_datetime(d.date);d['target_date']=pd.to_datetime(d.target_date)
    d=d[d.target_date<'2024-01-01'].copy() # Explicitly never inspect final test for selection.
    k=select_threshold(d);output=root/'artifacts/v3/development';output.mkdir(parents=True,exist_ok=True)
    snapshot=hashlib.sha256(path.read_bytes()).hexdigest();rows=[]
    for spec in candidate_grid():
        ident=hashlib.sha256(canonical([spec,k,snapshot,'experiment-1']).encode()).hexdigest()[:16]
        annual=[];loss=[]
        for year in range(2019,2024):
            saved=output/f'{ident}-{year}.json'
            if saved.exists():result=read_json(saved)
            else:
                predictions=walk_forward(d,spec,k,f'{year}-01-01',f'{year}-12-31')
                if not predictions:raise ValueError('No development predictions')
                y=np.array([r['y'] for r in predictions]);p=np.array([r['p'] for r in predictions])
                result={'spec':spec,'k':k,'snapshot':snapshot,'year':year,'metrics':metrics(y,p),'baselines':{name:metrics(y,np.array([r[name] for r in predictions])) for name in ['frequency','majority','neutral','momentum']},'predictions':predictions}
                write_json(saved,result)
            annual.append(result['metrics']['macro_f1']);loss.append(result['metrics']['log_loss'])
        rows.append({'spec':spec,'id':ident,'macro_f1':float(np.mean(annual)),'se':float(np.std(annual,ddof=1)/np.sqrt(5)),'log_loss':float(np.mean(loss)),'annual_macro_f1':annual})
    leader=max(rows,key=lambda x:x['macro_f1']);shortlist=[r for r in rows if r['macro_f1']>=leader['macro_f1']-leader['se']]
    shortlist.sort(key=lambda r:(r['spec']['family']!='logistic',r['spec']['years'],r['log_loss']))
    report={'status':'development_complete_policy_validation_pending','k':k,'snapshot':snapshot,'candidates':rows,'shortlist':shortlist,'preferred_for_2024_validation':shortlist[0],'final_test_locked':True}
    write_json(root/'artifacts/v3/development_report.json',report)
    return {k:report[k] for k in ['status','k','preferred_for_2024_validation','final_test_locked']}


def validate_policy(root):
    from .evaluation import block_interval
    from atlas.storage import utc_now
    report=read_json(root/'artifacts/v3/development_report.json')
    d=pd.read_parquet(root/'data/v3/market_dataset.parquet');d['date']=pd.to_datetime(d.date);d['target_date']=pd.to_datetime(d.target_date)
    d=d[d.target_date<'2025-01-01']
    spec=report['preferred_for_2024_validation']['spec'];k=report['k']
    predictions=walk_forward(d,spec,k,'2024-01-01','2024-12-31')
    if not predictions:raise ValueError('No 2024 policy-validation rows')
    y=np.array([r['y'] for r in predictions]);raw=np.array([r['p'] for r in predictions]);cal=np.array([r['p_temperature'] for r in predictions])
    # Calibration may not degrade mean probability metrics on later validation.
    raw_metrics,cal_metrics=metrics(y,raw),metrics(y,cal)
    calibrated=cal_metrics['log_loss']<raw_metrics['log_loss'] and cal_metrics['brier']<=raw_metrics['brier'] and all(r['temperature_supported'] for r in predictions)
    p=cal if calibrated else raw
    baselines={key:np.array([r[key] for r in predictions]) for key in ['frequency','majority','neutral','momentum']}
    candidates=[];cutoff=None
    for q in [0,.1,.2,.3,.4,.5]:
        threshold=float(np.quantile(p.max(1),q));mask=p.max(1)>=threshold
        if mask.mean()<.5 or min(np.bincount(y[mask],minlength=3))<20:continue
        best=max(baselines,key=lambda name:metrics(y[mask],baselines[name][mask])['macro_f1'])
        interval=block_interval(y,p,baselines[best],accepted=mask)
        candidates.append({'quantile':q,'threshold':threshold,'coverage':float(mask.mean()),'baseline':best,'interval':interval})
        if interval[0]>0 and cutoff is None:cutoff=threshold
    policy={'status':'frozen','frozen_at':utc_now().isoformat(),'spec':spec,'k':k,'calibration':'temperature' if calibrated else 'identity','abstention_cutoff':cutoff,
      'validation_metrics':metrics(y,p),'abstention_trials':candidates,'snapshot':report['snapshot'],'test_interpretation':'retrospective benchmark; V2 exposure means independence is not established'}
    policy['policy_id']=hashlib.sha256(canonical(policy).encode()).hexdigest()
    path=root/'artifacts/v3/frozen_policy.json'
    if path.exists():raise ValueError('Policy already frozen; create a separately versioned experiment rather than overwrite')
    write_json(path,policy)
    return policy


def final_benchmark(root):
    policy=read_json(root/'artifacts/v3/frozen_policy.json');path=root/'artifacts/v3/final_benchmark.json'
    if path.exists():raise ValueError('Benchmark already run; do not retune and overwrite')
    d=pd.read_parquet(root/'data/v3/market_dataset.parquet');d['date']=pd.to_datetime(d.date);d['target_date']=pd.to_datetime(d.target_date)
    predictions=walk_forward(d,policy['spec'],policy['k'],'2025-01-01','2026-10-30')
    if not predictions:raise ValueError('No final benchmark predictions')
    key='p_temperature' if policy['calibration']=='temperature' else 'p'
    y=np.array([r['y'] for r in predictions]);p=np.array([r[key] for r in predictions])
    result={'policy_id':policy['policy_id'],'interpretation':policy['test_interpretation'],'metrics':metrics(y,p),'baselines':{name:metrics(y,np.array([r[name] for r in predictions])) for name in ['frequency','majority','neutral','momentum']},'predictions':predictions}
    write_json(path,result);return {k:v for k,v in result.items() if k!='predictions'}
