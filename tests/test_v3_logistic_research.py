import numpy as np
import pandas as pd
from atlas.v3.research_logistic import extend,make_model,GROUPS
from sklearn.linear_model import LogisticRegression

def fixture():
    dates=pd.bdate_range('2025-01-02',periods=80)
    calendar=pd.DataFrame({'date':dates,'eligible':True,'reconciliation_status':'official'})
    close=np.arange(80)*.5-10 # Negative prices are deliberately retained.
    bars=pd.DataFrame({'date':dates,'contract':'CLM25','root':'CL','open':close-.2,'high':close+1,'low':close-1,'close':close,'volume':1000.,'status':'final'})
    d=pd.DataFrame({'date':dates[25:],'contract':'CLM25','atr20':2.,'momentum3':.75,'move_1':.25,'move_5':1.25,'rsi14':.8})
    return d,bars,calendar

def test_feature_values_and_future_invariance():
    d,b,c=fixture();r=extend(d,b,c);cut=d.date.iloc[0]
    assert np.isclose(r.move_10.iloc[0],2.5)
    assert np.isclose(r.efficiency20.iloc[0],1)
    assert np.isclose(r.downside_share20.iloc[0],0)
    assert np.isclose(r.signed_volume5.iloc[0],1)
    assert np.isclose(r.volume_ratio5_20.iloc[0],1)
    past=extend(d[d.date<=cut],b[b.date<=cut],c)
    pd.testing.assert_frame_equal(r.iloc[:1].reset_index(drop=True),past.reset_index(drop=True))
    b.loc[b.date>cut,['high','low','close']]=999
    future_changed=extend(d[d.date<=cut],b,c)
    pd.testing.assert_frame_equal(past,future_changed)

def test_missing_session_restarts_long_windows():
    d,b,c=fixture();gap=b.date.iloc[30];b=b[b.date!=gap]
    r=extend(d,b,c).set_index('date')
    assert pd.isna(r.loc[c.date.iloc[40],'efficiency20'])
    assert np.isfinite(r.loc[c.date.iloc[60],'efficiency20'])

def test_all_candidate_models_remain_logistic_and_features_are_unique():
    for v in GROUPS.values():assert len(v)==len(set(v))
    for scaler in ['standard','robust']:
        m=make_model({'C':.1,'balanced':True,'scaler':scaler})
        assert isinstance(m.steps[-1][1],LogisticRegression)
