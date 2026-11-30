"""Independent numeric spot checks of saved inputs/targets; no model selection."""
from pathlib import Path
import json,numpy as np,pandas as pd
ROOT=Path(__file__).resolve().parents[1]
d=pd.read_parquet(ROOT/'data/v3/market_dataset.parquet');b=pd.read_parquet(ROOT/'data/v3/finz/bars.parquet');b['date']=pd.to_datetime(b.date)
c=pd.read_csv(ROOT/'config/v3/sessions.csv');sessions=pd.DatetimeIndex(pd.to_datetime(c.loc[c.eligible,'date']));q=set(pd.to_datetime(c.loc[c.reconciliation_status.eq('quarantined'),'date']))
ex=pd.read_csv(ROOT/'config/v3/expiries.csv').set_index('contract');errors=[]
for _,r in d.dropna(subset=['z','target_date']).sample(200,random_state=17).iterrows():
 g=b[b.contract==r.contract].set_index('date');pos=sessions.get_loc(r.date);hist=sessions[pos-20:pos+1];v=g.reindex(hist)
 assert v.status.eq('final').all() and not set(hist)&q
 tr=np.maximum.reduce([(v.high-v.low).iloc[1:].to_numpy(),(v.high-v.close.shift()).abs().iloc[1:].to_numpy(),(v.low-v.close.shift()).abs().iloc[1:].to_numpy()]);atr=tr.mean()
 checks={'atr20':atr,'move_1':(v.close.iloc[-1]-v.close.iloc[-2])/atr,'move_5':(v.close.iloc[-1]-v.close.iloc[-6])/atr,'move_20':(v.close.iloc[-1]-v.close.iloc[0])/atr,'z':(g.loc[r.target_date,'close']-g.loc[r.date,'close'])/atr}
 for name,value in checks.items():
  if not np.isclose(r[name],value,rtol=1e-10,atol=1e-10):errors.append({'date':str(r.date),'field':name})
 assert sessions[pos+3]==r.target_date
 assert r.target_date<pd.Timestamp(ex.loc[r.contract,'last_trade_date'])
assert not errors,errors
old=json.loads((ROOT/'artifacts/v3/final_benchmark.json').read_text());pred=pd.DataFrame(old['predictions']);pred['date']=pd.to_datetime(pred.date);joined=pred.merge(d[['date','contract','roll_reason','atr20']],on='date',validate='one_to_one')
from atlas.v3.evaluation import metrics
key='p_temperature'
slices={}
for name,mask in {'2025':joined.date.dt.year.eq(2025),'2026':joined.date.dt.year.eq(2026),'volume_crossover':joined.roll_reason.eq('volume crossover'),'expiry_safeguard':joined.roll_reason.eq('expiry safeguard'),'retained_contract':joined.roll_reason.eq('retain')}.items():
 s=joined[mask]
 if len(s):slices[name]={'model':metrics(s.y.to_numpy(),np.array(s[key].tolist())),'momentum':metrics(s.y.to_numpy(),np.array(s.momentum.tolist()))}
r={'numeric_spot_checks':200,'fields':['ATR20','1/5/20-session ATR-normalized changes','same-contract three-session target'],'errors':errors,'original_error_slices':slices,'limitations':'Spot checks plus existing leakage/gap unit tests; not independent verification of provider source prices. Reused benchmark is diagnostic only.'}
p=ROOT/'artifacts/v3/cycle2/modelling_audit.json';p.parent.mkdir(parents=True,exist_ok=True);p.write_text(json.dumps(r,indent=2));print(json.dumps({k:v for k,v in r.items() if k!='original_error_slices'}));print({k:(v['model']['n'],v['model']['macro_f1'],v['momentum']['macro_f1']) for k,v in slices.items()})
