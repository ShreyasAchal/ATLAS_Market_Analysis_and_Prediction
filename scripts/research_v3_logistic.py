"""Bounded staged logistic-only experiment; never changes the live model."""
import hashlib,json,time,itertools
from pathlib import Path
import numpy as np,pandas as pd
from atlas.v3.research_logistic import GROUPS,extend,evaluate
from atlas.v3.market import FEATURES
from atlas.v3.evaluation import metrics,block_interval
ROOT=Path(__file__).resolve().parents[1];OUT=ROOT/'artifacts/v3/logistic_cycle4';OUT.mkdir(parents=True,exist_ok=True)
def score(r,key='p'):return metrics(np.array([x['y'] for x in r]),np.array([x[key] for x in r]))
def ident(s):return hashlib.sha256(json.dumps(s,sort_keys=True).encode()).hexdigest()[:12]
def main():
    files=['artifacts/v3/cycle3/enriched.parquet','data/v3/finz/bars.parquet','config/v3/sessions.csv','src/atlas/v3/research_logistic.py','scripts/research_v3_logistic.py']
    k=json.loads((ROOT/'artifacts/v3/frozen_policy.json').read_text())['k']
    base=[dict(features=g,window=w,C=.1,balanced=True,scaler='standard') for g in GROUPS if g!='original12' for w in [3,5]]
    controls=[dict(features=g,window=5,C=.1,balanced=False,scaler='standard') for g in ['original12','core7']]
    plan={'hashes':{p:hashlib.sha256((ROOT/p).read_bytes()).hexdigest() for p in files},'k':k,'features':GROUPS,'stage1':base+controls,'stage2':'Best two distinct feature groups from stage1, retain their development-selected window; C .01/.1/1, standard/robust scaling, balanced/unweighted. Add 2/4-year recency half-lives at C=.1 standard balanced. Maximum 28 stage2 specs including duplicates.','rank':'Mean annual 2019-2023 macro-F1 minus 0.25 times annual standard deviation; lower mean log loss then fewer features break ties.','stage3':'Top three distinct feature groups across all development results; validate in 2024. Prefer candidates with >=.20 recall in every class, then macro-F1, then log loss. If none passes mark unsupported and select best F1 only for diagnostic review.','calibration':'Temperature only if improves 2024 log loss and Brier, and support available in all folds.','review':'Only selected candidate on reused 2025-01-01 to 2026-10-30, original12 and core7 controls. No new test-data claim.','adoption':'Improve original macro-F1, beat momentum with positive 20-origin block interval lower limit, beat historical-frequency log loss and Brier, pass validation class-recall gate. Otherwise research-only.','constraints':'Same existing 3-session targets and k; no external variables without verified alignment; train-only preprocessing; model family logistic regression throughout.'}
    path=OUT/'plan.json'
    if path.exists() and json.loads(path.read_text())!=plan:raise ValueError('Frozen plan changed; use a new experiment directory')
    path.write_text(json.dumps(plan,indent=2))
    path=OUT/'features.parquet'
    if path.exists():d=pd.read_parquet(path)
    else:
        d=extend(pd.read_parquet(ROOT/files[0]),pd.read_parquet(ROOT/files[1]),pd.read_csv(ROOT/files[2]));d.to_parquet(path,index=False)
    d=d.dropna(subset=FEATURES+['z','target_date']).sort_values('date')
    def run(s,start,end,phase):
        path=OUT/(ident(s)+'_'+phase+'.json')
        if path.exists():return json.loads(path.read_text())
        r=evaluate(d,s,k,start,end);path.write_text(json.dumps(r));return r
    results={}
    def develop(s,stage):
        key=ident(s)
        if key in results:return
        tic=time.time();r=run(s,'2019-01-01','2023-12-31','dev')
        annual=[score([x for x in r if x['date'].startswith(str(y))]) for y in range(2019,2024)]
        vals=np.array([x['macro_f1'] for x in annual]);result={'id':key,'spec':s,'stage':stage,'mean_f1':float(vals.mean()),'std_f1':float(vals.std(ddof=1)),'robust_score':float(vals.mean()-.25*vals.std(ddof=1)),'mean_loss':float(np.mean([x['log_loss'] for x in annual])),'annual':annual}
        results[key]=result;(OUT/'development.json').write_text(json.dumps(list(results.values()),indent=2));print(stage,s,'f1',round(result['mean_f1'],4),'score',round(result['robust_score'],4),'sec',round(time.time()-tic),flush=True)
    rank=lambda r:(-r['robust_score'],r['mean_loss'],len(GROUPS[r['spec']['features']]))
    for s in base+controls:develop(s,1)
    groups={}
    for r in sorted(results.values(),key=rank):groups.setdefault(r['spec']['features'],r)
    tops=list(groups.values())[:2];(OUT/'stage2_selection.json').write_text(json.dumps(tops,indent=2))
    for r in tops:
        seed=r['spec']
        for C,scaler,balanced in itertools.product([.01,.1,1],['standard','robust'],[False,True]):develop(dict(seed,C=C,scaler=scaler,balanced=balanced),2)
        for hl in [2,4]:develop(dict(seed,C=.1,scaler='standard',balanced=True,half_life=hl),2)
    groups={}
    for r in sorted(results.values(),key=rank):groups.setdefault(r['spec']['features'],r)
    shortlist=list(groups.values())[:3];(OUT/'shortlist.json').write_text(json.dumps(shortlist,indent=2));validation=[]
    for row in shortlist:
        s=row['spec'];r=run(s,'2024-01-01','2024-12-31','validation');raw,cal=score(r),score(r,'pc');key='pc' if cal['log_loss']<raw['log_loss'] and cal['brier']<=raw['brier'] and all(x['calibratable'] for x in r) else 'p';m=score(r,key)
        validation.append({'spec':s,'id':ident(s),'key':key,'metrics':m,'class_recall_gate':min(m['recall'])>=.2})
    passing=[x for x in validation if x['class_recall_gate']];selected=sorted(passing or validation,key=lambda x:(-x['metrics']['macro_f1'],x['metrics']['log_loss']))[0]
    (OUT/'selection.json').write_text(json.dumps({'validation':validation,'selected':selected},indent=2));print('SELECTED',selected,flush=True)
    pred=run(selected['spec'],'2025-01-01','2026-10-30','review');control_predictions=[run(s,'2025-01-01','2026-10-30','review') for s in controls];y=np.array([x['y'] for x in pred]);p=np.array([x[selected['key']] for x in pred]);mom=np.array([x['momentum'] for x in pred])
    # Control calibration is fixed to original policy, not retuned on review.
    comparisons={'selected':score(pred,selected['key']),'original12':score(control_predictions[0],'pc'),'core7':score(control_predictions[1],'pc'),'momentum':score(pred,'momentum'),'frequency':score(pred,'frequency')}
    for c in control_predictions:assert [x['date'] for x in c]==[x['date'] for x in pred]
    intervals={str(b):block_interval(y,p,mom,block=b) for b in [10,20,40]}
    m=comparisons['selected'];f=comparisons['frequency'];adopt=selected['class_recall_gate'] and m['macro_f1']>comparisons['original12']['macro_f1'] and intervals['20'][0]>0 and m['log_loss']<f['log_loss'] and m['brier']<f['brier']
    result={'selected':selected,'comparisons':comparisons,'intervals_vs_momentum':intervals,'adopt':bool(adopt),'annual':{str(year):{'model':score([x for x in pred if x['date'].startswith(str(year))],selected['key']),'momentum':score([x for x in pred if x['date'].startswith(str(year))],'momentum')} for year in [2025,2026]},'nonoverlap':{str(o):{'model':score(pred[o::3],selected['key']),'momentum':score(pred[o::3],'momentum')} for o in range(3)},'predictions':pred}
    (OUT/'review.json').write_text(json.dumps(result,indent=2));print(json.dumps({k:v for k,v in result.items() if k!='predictions'}),flush=True)
if __name__=='__main__':main()
