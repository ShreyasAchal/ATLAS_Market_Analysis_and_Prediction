import pandas as pd
import pytest
from atlas.v3.market import validate_registers,select_contract,features
from atlas.v3.reconcile import expiry_from_rule

def test_historical_register_cannot_pass_live_gate():
    c=pd.DataFrame([dict(date='2020-01-02',eligible=True,verified=False,source='https://github.com/rsheftel/pandas_market_calendars',close_utc='2020-01-02T22:00:00Z',reconciliation_status='rule_reconciled')])
    e=pd.DataFrame([dict(contract='CLG20',last_trade_date='2020-01-21',verified=False,source='https://www.cmegroup.com/rulebook/NYMEX/2/200.pdf',reconciliation_status='rule_reconciled')])
    with pytest.raises(ValueError):validate_registers(c,e)
    assert len(validate_registers(c,e,allow_reconciled=True))==1
    e.loc[0,'reconciliation_status']='invented'
    with pytest.raises(ValueError):validate_registers(c,e,allow_reconciled=True)

def test_conflicting_next_expiry_is_not_silently_skipped():
    dates=pd.bdate_range('2020-01-01','2020-04-01')
    ex=pd.DataFrame({'contract':['CLG20','CLH20'],'last_trade_date':['2020-01-21','2020-02-20'],'reconciliation_status':['rule_reconciled','quarantined']})
    day=pd.DataFrame({'contract':['CLG20','CLH20'],'volume':[100,200]}).set_index('contract')
    with pytest.raises(ValueError,match='Unresolved expiry'):select_contract(day,None,ex,dates,dates[0])

def test_expiry_safeguard_ignores_unneeded_far_future():
    dates=pd.bdate_range('2020-01-01','2020-04-01')
    ex=pd.DataFrame({'contract':['CLG20','CLH20','CLZ30'],'last_trade_date':['2020-01-21','2020-02-20','2030-11-20']})
    day=pd.DataFrame({'contract':['CLG20','CLH20'],'volume':[200,100]}).set_index('contract')
    assert select_contract(day,'CLG20',ex,dates,'2020-01-20')[0]=='CLH20'

def test_expiry_formula_weekend_anchor():
    days=pd.bdate_range('2026-01-01','2026-04-30')
    # 25 April is Saturday: anchor Friday 24th, then three business days back.
    assert expiry_from_rule('CLK26',days)==pd.Timestamp('2026-04-21')


def test_classification_accepts_single_prediction_lists():
    from atlas.v3.market import classes
    assert classes([-1,0,1],.5).tolist()==[0,1,2]


def test_refit_accepts_documented_gaps_without_shortening_window():
    import numpy as np
    from atlas.v3.evaluation import split_for_refit
    dates=pd.bdate_range('2007-01-01','2020-01-01')
    d=pd.DataFrame({'date':dates,'target_date':dates+pd.offsets.BDay(3)})
    # A gap near the window edge must not be mistaken for unavailable archive.
    base,cal=split_for_refit(d,pd.Timestamp('2019-01-01'),5)
    edge=base.date.min();g=d[~d.date.between(edge,edge+pd.Timedelta(days=50))]
    b,c=split_for_refit(g,pd.Timestamp('2019-01-01'),5)
    assert len(b)>=1000 and b.date.min()>edge+pd.Timedelta(days=31)
    with pytest.raises(ValueError):split_for_refit(d[d.date>'2018-01-01'],pd.Timestamp('2019-01-01'),5)
