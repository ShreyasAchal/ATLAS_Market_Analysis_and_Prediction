import numpy as np
import pandas as pd
from atlas.v3.research_cycle3 import enrich,split,test_slice as evaluation_slice,make_model

def test_month_end_targets_are_preserved_without_training_leakage():
    dates=pd.bdate_range('2018-01-01','2024-03-01')
    d=pd.DataFrame({'date':dates,'target_date':pd.Series(dates).shift(-3)})
    rows=evaluation_slice(d,'2024-01-01','2024-02-29')
    assert pd.Timestamp('2024-01-31') in set(rows.date)
    assert rows.target_date.max()>pd.Timestamp('2024-01-31')
    train,cal=split(d,'2024-02-01',5)
    assert train.target_date.max()<cal.date.min()
    assert cal.target_date.max()<pd.Timestamp('2024-02-01')
    assert not set(train.date)&set(cal.date)

def fixtures():
    dates=pd.bdate_range('2026-01-05',periods=9)
    calendar=pd.DataFrame({'date':dates,'eligible':True,'verified':True,'source':'https://www.cmegroup.com/calendar','close_utc':dates.tz_localize('UTC'),'reconciliation_status':'official'})
    expiries=pd.DataFrame({'contract':['CLG26','CLH26','CLJ26'],'last_trade_date':['2026-01-20','2026-02-20','2026-03-20'],'verified':True,'source':'https://www.cmegroup.com/calendar','reconciliation_status':'official'})
    rows=[]
    for i,date in enumerate(dates):
        for j,c in enumerate(expiries.contract):
            close=70+i-j*(1+i*.1)
            rows.append(dict(date=date,contract=c,root='CL',open=close-.2,high=close+1,low=close-1,close=close,volume=1000/(j+1),status='final'))
    d=pd.DataFrame({'date':dates[5:],'contract':'CLG26','atr20':2.})
    return d,pd.DataFrame(rows),calendar,expiries

def test_curve_inputs_use_same_contract_pair_and_only_past_data():
    d,b,c,e=fixtures();all_rows=enrich(d,b,c,e);cut=d.date.iloc[0]
    truncated=enrich(d[d.date<=cut],b[b.date<=cut],c,e)
    pd.testing.assert_frame_equal(all_rows.iloc[:1].reset_index(drop=True),truncated.reset_index(drop=True))
    assert np.isclose(all_rows.spread_atr.iloc[0],.75)
    assert np.isclose(all_rows.spread_change5.iloc[0],.25)
    assert np.isclose(all_rows.curvature_atr.iloc[0],0)
    b.loc[b.date>cut,'close']=999
    modified=enrich(d[d.date<=cut],b,c,e)
    pd.testing.assert_frame_equal(truncated,modified)

def test_preliminary_companion_bar_is_missing_not_filled():
    d,b,c,e=fixtures();b.loc[(b.date==d.date.iloc[0])&(b.contract=='CLH26'),'status']='preliminary'
    r=enrich(d,b,c,e)
    assert pd.isna(r.spread_atr.iloc[0])
    assert pd.isna(r.spread_change5.iloc[0])
    assert np.isfinite(r.spread_atr.iloc[1])

def test_prediction_data_cannot_change_fitted_imputation():
    x=pd.DataFrame({'a':[1.,2.,3.,np.nan,5.,6.],'b':[2.,3.,4.,5.,6.,7.]})
    m=make_model({'family':'lr'});m.fit(x,[0,1,2,0,1,2])
    before=m.named_steps['simpleimputer'].statistics_.copy()
    m.predict_proba(pd.DataFrame({'a':[999.,np.nan],'b':[2000.,1000.]}))
    np.testing.assert_array_equal(before,m.named_steps['simpleimputer'].statistics_)
