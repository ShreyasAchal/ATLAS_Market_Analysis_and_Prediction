"""Feature/long-history comparison with explicit month-boundary evaluation checks."""
import hashlib,json,time
from pathlib import Path
import numpy as np,pandas as pd
from atlas.v3.research_cycle3 import enrich,evaluate,SETS
from atlas.v3.market import FEATURES
from atlas.v3.evaluation import metrics,block_interval
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts/v3/cycle3';OUT.mkdir(parents=True,exist_ok=True)
GRID=[]
def add(name,family,features,window=5,**kw):GRID.append(dict(id=name,family=family,features=features,window=window,**kw))
add('original_lr','lr','original')
for w in (3,5,10,'expanding'):
 add(f'lr_curve_{w}','lr','curve',w,balanced=True)
 add(f'boost_full_{w}','boost','full',w)
add('lr_core','lr','core',balanced=True)
add('lr_full','lr','full',balanced=True)
add('lr_full_robust','lr','full',robust=True,balanced=True)
add('lr_full_recent','lr','full','expanding',balanced=True,recent=True)
add('lr_curve_strong','lr','curve',C=.01,balanced=True)
add('boost_core','boost','core')
add('boost_curve','boost','curve')
add('boost_full15','boost','full',leaves=15)
add('rf_curve','rf','curve')
add('rf_full','rf','full')
add('rf_full_expanding','rf','full','expanding')
add('extra_full','extra','full')
add('extra_full_expanding','extra','full','expanding')
add('svm_curve','svm','curve')
add('svm_full','svm','full')
def score(r,key='p'):return metrics(np.array([x['y'] for x in r]),np.array([x[key] for x in r]))
def main():
    paths=['data/v3/market_dataset.parquet','data/v3/finz/bars.parquet','config/v3/sessions.csv','config/v3/expiries.csv','src/atlas/v3/research_cycle3.py']
    hashes={p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in paths}
    k=json.loads((ROOT/'artifacts/v3/frozen_policy.json').read_text())['k']
    plan=dict(inputs=hashes,k=k,grid=GRID,features=SETS,development='2019-2023',validation='2024',reused_review='2025-01-01 to 2026-10-30',selection='Top development candidate per family; compare at most top three families and equal soft-vote ensemble on validation. Select highest validation macro-F1; log loss tiebreak. Review only that selection plus original control on reused later period.',calibration='Use temperature only if 2024 log loss and Brier both improve. No probabilistic confidence claim.',evaluation='Monthly chronological refits with 126-origin calibration tail and purged labels; retain targets crossing month-end; fixed 3-session task and movement threshold; all later data previously inspected.',adoption='Only recommend replacing default if beats momentum and original directional scores, probability loss beats frequency, and macro-F1 paired block interval vs momentum excludes zero. Otherwise keep experimental.')
    path=OUT/'plan.json'
    if path.exists() and json.loads(path.read_text())!=plan:raise ValueError('Frozen experiment plan changed')
    path.write_text(json.dumps(plan,indent=2))
    data_path=OUT/'enriched.parquet'
    if data_path.exists():d=pd.read_parquet(data_path)
    else:
        d=enrich(pd.read_parquet(ROOT/paths[0]),pd.read_parquet(ROOT/paths[1]),pd.read_csv(ROOT/paths[2]),pd.read_csv(ROOT/paths[3]));d.to_parquet(data_path,index=False)
    d=d.dropna(subset=FEATURES+['z','target_date']).sort_values('date')
    (OUT/'coverage.json').write_text(json.dumps({'rows':len(d),'first':str(d.date.min()),'last':str(d.date.max()),'missing':d[SETS['full']].isna().sum().to_dict()},indent=2))
    results=[]
    def run(s,start,end,phase):
        path=OUT/f"{s['id']}_{phase}.json"
        if path.exists():return json.loads(path.read_text())
        r=evaluate(d,s,k,start,end);path.write_text(json.dumps(r));return r
    for s in GRID:
        t=time.time();r=run(s,'2019-01-01','2023-12-31','dev');annual=[score([x for x in r if x['date'].startswith(str(y))]) for y in range(2019,2024)]
        item=dict(spec=s,mean_f1=float(np.mean([a['macro_f1'] for a in annual])),mean_loss=float(np.mean([a['log_loss'] for a in annual])),annual=annual)
        results.append(item);print(s['id'],round(item['mean_f1'],4),round(item['mean_loss'],4),'seconds',round(time.time()-t),flush=True)
        (OUT/'development.json').write_text(json.dumps(results,indent=2))
    families={}
    for r in sorted(results,key=lambda x:(-x['mean_f1'],x['mean_loss'])):families.setdefault(r['spec']['family'],r)
    shortlist=sorted(families.values(),key=lambda x:(-x['mean_f1'],x['mean_loss']))[:3]
    (OUT/'shortlist.json').write_text(json.dumps(shortlist,indent=2))
    validations=[];member_predictions=[]
    for row in shortlist:
        s=row['spec'];r=run(s,'2024-01-01','2024-12-31','validation');raw,cal=score(r),score(r,'pc');key='pc' if cal['log_loss']<raw['log_loss'] and cal['brier']<=raw['brier'] and all(x['calibratable'] for x in r) else 'p'
        validations.append(dict(spec=s,key=key,metrics=score(r,key)));member_predictions.append((r,key))
    ensemble=[]
    for i in range(len(member_predictions[0][0])):
        members=[(r[i],key) for r,key in member_predictions];assert len({r['date'] for r,key in members})==1
        x=dict(members[0][0]);x['p']=np.mean([r[key] for r,key in members],axis=0).tolist();ensemble.append(x)
    validations.append(dict(spec={'id':'ensemble','members':[v['spec'] for v in validations]},keys=[v['key'] for v in validations],key='p',metrics=score(ensemble)))
    selected=sorted(validations,key=lambda x:(-x['metrics']['macro_f1'],x['metrics']['log_loss']))[0]
    (OUT/'selection.json').write_text(json.dumps({'validations':validations,'selected':selected},indent=2));print('SELECTED',selected,flush=True)
    if selected['spec']['id']=='ensemble':
        members=[run(s,'2025-01-01','2026-10-30','review') for s in selected['spec']['members']];r=[]
        for i in range(len(members[0])):
            assert len({m[i]['date'] for m in members})==1
            x=dict(members[0][i]);x['p']=np.mean([m[i][key] for m,key in zip(members,selected['keys'])],axis=0).tolist();r.append(x)
    else:r=run(selected['spec'],'2025-01-01','2026-10-30','review')
    key=selected['key'];control=run(GRID[0],'2025-01-01','2026-10-30','review');assert [x['date'] for x in r]==[x['date'] for x in control]
    y=np.array([x['y'] for x in r]);p=np.array([x[key] for x in r]);mom=np.array([x['momentum'] for x in r]);orig=np.array([x['pc'] for x in control])
    slices={str(year):score([x for x in r if x['date'].startswith(str(year))],key) for year in [2025,2026]}
    review=dict(selected=selected,model=score(r,key),original=score(control,'pc'),momentum=score(r,'momentum'),frequency=score(r,'frequency'),annual=slices,nonoverlap_offsets={str(o):score(r[o::3],key) for o in range(3)},interval_momentum=block_interval(y,p,mom),interval_original=block_interval(y,p,orig),predictions=r)
    review['adopt']=bool(review['model']['macro_f1']>max(review['original']['macro_f1'],review['momentum']['macro_f1']) and review['model']['log_loss']<review['frequency']['log_loss'] and review['interval_momentum'][0]>0)
    (OUT/'review.json').write_text(json.dumps(review,indent=2));print(json.dumps({k:v for k,v in review.items() if k!='predictions'}),flush=True)
if __name__=='__main__':main()
