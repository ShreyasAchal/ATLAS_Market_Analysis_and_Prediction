import json
from pathlib import Path
import numpy as np,pandas as pd,pytest
from atlas.v3.primary import policy,predict,score_outcomes,COLUMNS
from atlas.v3.store import Store
ROOT=Path(__file__).resolve().parents[1]
def test_frozen_choice():
 p=policy(ROOT);assert len(p['features'])==11 and p['parameters']['max_leaf_nodes']==7
 assert p['experimental'] and p['abstention_cutoff'] is None

def test_missing_live_features_are_not_imputed():
 row=pd.Series({x:1. for x in COLUMNS});row['spread_atr']=np.nan
 with pytest.raises(ValueError,match='no live imputation'):predict({},row,policy(ROOT))

def test_outcomes_require_final_bars_and_are_idempotent(tmp_path):
 store=Store(tmp_path,'curator');f={'issued_at':'2026-11-16T14:00:00Z','target_close_at':'2026-11-19T22:00:00Z','target_date':'2026-11-19','reference_date':'2026-11-16','contract':'CLF27','policy_id':'research','neutral_lower':79.,'neutral_upper':81.,'direction':'bullish','comparison_models':{'logistic':{'direction':'neutral'},'momentum':{'direction':'bullish'}}}
 store.append('forecast','a',f);bad=dict(f,issued_at='2026-11-20T12:00:00Z');store.append('forecast','late',bad)
 p=tmp_path/'data/v3/finz';p.mkdir(parents=True)
 b=pd.DataFrame([{'date':'2026-11-19','contract':'CLF27','status':'preliminary','open':80.,'high':83.,'low':79.,'close':82.}]);b.to_parquet(p/'bars.parquet')
 assert score_outcomes(tmp_path,'2026-11-20T14:00:00Z')['new_outcomes']==0
 b['status']='final';b.to_parquet(p/'bars.parquet')
 assert score_outcomes(tmp_path,'2026-11-20T14:00:00Z')['new_outcomes']==1
 assert score_outcomes(tmp_path,'2026-11-20T14:00:00Z')['new_outcomes']==0
 assert store.records('outcome')[0]['payload']['correct']=={'primary':True,'logistic':False,'momentum':True}
