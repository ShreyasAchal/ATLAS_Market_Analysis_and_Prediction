import json
from pathlib import Path
import numpy as np
import pandas as pd
import pytest
from atlas.v3 import fundamentals as f
from atlas.v3.market import features,FEATURES,classes,clean_bars,select_contract,validate_registers
from atlas.v3.evaluation import split_for_refit,temperature,metrics,fit_temperature
from atlas.v3.news import reporting_week,parse_rss,context_check
from atlas.v3.store import Store
from atlas.v3.ai import validate,Explanation


def test_context_immutable_and_idempotent(tmp_path):
    s=Store(tmp_path,'curator');rid=s.append('context','2026',{'x':1})
    assert s.append('context','2026',{'x':1})==rid
    assert len(s.records('context'))==1
    assert s.append('context','2026',{'x':2})!=rid
    with pytest.raises(PermissionError):Store(tmp_path,'worker').append('context','2026',{})
    assert len(s.records('context'))==2
    with pytest.raises(ValueError):s.append('baseline','bad',{'x':float('nan')})


def test_seasonal_pool_excludes_current_and_wraps_year():
    idx=pd.date_range('2010-01-01','2026-12-31',freq='W-FRI');s=pd.Series(np.arange(len(idx)),index=idx)
    p=f.pool(s,'2026-01-02')
    assert set(p.index.year)==set(range(2021,2026))
    assert set(p.index.month)=={1,12}
    a=f.stats(s,'2026-01-02');assert a['available'] and a['p10']<a['median']<a['p90']


def test_missing_eia_week_breaks_four_week_mean():
    idx=pd.date_range('2010-01-01','2026-01-30',freq='W-FRI');d=pd.DataFrame({'runs':10.},index=idx)
    d=d.drop(pd.Timestamp('2026-01-23'))
    c=f.comparisons(d,'2026-01-30')['runs']
    assert c['comparison_value'] is None and c['movement_4w'] is None


def test_seasonal_direction_not_just_outliers():
    idx=pd.date_range('2010-01-01','2026-11-20',freq='W-FRI')
    d=pd.DataFrame({'crude':400+30*np.sin(idx.dayofyear*2*np.pi/366)},index=idx)
    c=f.comparisons(d,'2026-11-20')['crude']
    assert c['seasonal_movement']['median']>0
    assert c['level_position']=='usual'
    assert abs(c['movement_4w'])>0


def test_insufficient_does_not_become_neutral():
    assert f.mechanisms({})[0]=='insufficient evidence'
    assert context_check('bullish','unavailable',None,None,None,None)=='Insufficient coverage'


def bars(n=100):
    dates=pd.bdate_range('2020-01-01',periods=n);c=np.linspace(-40,40,n)+np.sin(np.arange(n))
    return pd.DataFrame({'date':dates,'root':'CL','contract':'CLK20','open':c-.2,'close':c,'high':c+1,'low':c-1,'volume':np.arange(n)+100.,'status':'final'}),dates


def test_negative_prices_and_finality():
    b,s=bars();b.loc[99,'status']='preliminary'
    good,bad=clean_bars(b,s)
    assert good.close.min()<0 and len(bad)==1 and bad.iloc[0].reasons=='not_final'


def test_feature_count_and_no_future_leakage():
    b,s=bars();a=features(b,s);b.loc[b.index>=80,'close']+=10
    changed=features(b,s)
    assert len(FEATURES)==12
    pd.testing.assert_frame_equal(a.loc[:s[79],FEATURES],changed.loc[:s[79],FEATURES])
    assert a.iloc[:59][FEATURES].isna().all().all()
    assert a.iloc[59:][FEATURES].notna().all().all()


def test_missing_bar_restarts_warmup_and_label():
    b,s=bars(160);b=b.drop(80);d=features(b,s)
    assert d.loc[s[79],'z']!=d.loc[s[79],'z'] # no bridging missing target session
    assert d.loc[s[81:140],FEATURES].isna().all().all()
    assert d.loc[s[140],FEATURES].notna().all()


def test_roll_forward_ties_and_expiry_buffer():
    sessions=pd.bdate_range('2026-01-01','2026-03-01')
    ex=pd.DataFrame({'contract':['CLG26','CLH26'],'last_trade_date':['2026-01-20','2026-02-20']})
    day=pd.DataFrame({'volume':[100,100]},index=['CLG26','CLH26'])
    assert select_contract(day,'CLG26',ex,sessions,'2026-01-05')[0]=='CLG26'
    day.loc['CLH26','volume']=101
    assert select_contract(day,'CLG26',ex,sessions,'2026-01-05')==('CLH26','volume crossover')
    day.loc['CLH26','volume']=1
    assert select_contract(day,'CLG26',ex,sessions,'2026-01-19')[1]=='expiry safeguard'


def test_target_boundaries():assert classes(np.array([-.5,-.51,0,.5,.51]),.5).tolist()==[1,0,1,1,2]


def test_purge_uses_target_date():
    dates=pd.bdate_range('2010-01-01','2023-01-01')
    d=pd.DataFrame({'date':dates,'target_date':pd.Series(dates).shift(-3)})
    base,cal=split_for_refit(d,'2023-01-01',5)
    assert base.target_date.max()<cal.date.min()
    assert cal.target_date.max()<pd.Timestamp('2023-01-01')
    assert cal.date.nunique()==126


def test_calibration_small_class_support():
    p=np.array([[.2,.3,.5]]*40);y=np.array([0,1,2,2]*10)
    assert fit_temperature(p,y)==(1.,False)
    np.testing.assert_allclose(temperature(p,1),p)
    assert metrics(y,p)['brier']==pytest.approx(np.mean(((p-np.eye(3)[y])**2).sum(1)))


def test_week_and_feed_allowlist_dedupe():
    start,end=reporting_week('2026-11-29T23:00:00Z');assert str(start.date())=='2026-11-23'
    item='<item><title>Crude oil disruption</title><link>https://www.eia.gov/todayinenergy/detail.php?id=1</link><pubDate>Tue, 24 Nov 2026 12:00:00 GMT</pubDate><description>Oil supply update</description></item>'
    parsed=parse_rss(('<rss><channel>'+item*2+'</channel></rss>').encode(),'eia','2026-11-29T23:00:00Z')
    assert len(parsed)==1 and parsed[0]['tag'] is None
    assert parse_rss(('<rss><channel>'+item.replace('www.eia.gov','evil.example')+'</channel></rss>').encode(),'eia','2026-11-29T23:00:00Z')==[]


def test_horizon_check_never_blends():
    args=['2026-11-23T22:00Z','2026-11-27T22:00Z','2026-11-23T00:00Z','2026-11-30T00:00Z']
    assert context_check('bullish','bearish',*args)=='Opposing'
    args[-1]='2026-11-25T15:30Z'
    assert context_check('bullish','bullish',*args)=='Not directly comparable'


def test_ai_unknown_evidence_rejected():
    point={'text':'Seasonal inventories remain relevant','evidence_ids':['unknown']}
    payload={'summary':point,'seasonal_context':point,'supporting_points':[],'opposing_points':[],'limitations':[]}
    with pytest.raises(ValueError,match='Unknown evidence'):validate(payload,Explanation,{'crude':{}})


def test_news_context_pack_consistency(tmp_path):
    from atlas.v3.pipeline import import_context
    import shutil
    root=Path(__file__).resolve().parents[1]
    shutil.copytree(root/'docs/v3/news',tmp_path/'docs/v3/news')
    result=import_context(tmp_path)
    assert result['months']==11 and result['price_cutoff']=='2026-11-24'


def test_dashboard_views():
    from streamlit.testing.v1 import AppTest
    root=Path(__file__).resolve().parents[1]
    a=AppTest.from_file(str(root/'app.py'),default_timeout=30).run()
    assert not a.exception
    for page in ['Fundamentals','News & context','Market data','Overview']:
        a.session_state['workspace']=page;a.run();assert not a.exception


def test_rss_est_timezone_preserved():
    body=b'<rss><channel><item><title>Crude oil inventory</title><link>https://www.eia.gov/todayinenergy/detail.php?id=2</link><pubDate>Tue, 24 Nov 2026 09:00:00 EST</pubDate></item></channel></rss>'
    rows=parse_rss(body,'eia','2026-11-29T23:00:00Z')
    assert rows[0]['published_at']=='2026-11-24T14:00:00+00:00'


def test_both_models_produce_three_class_probabilities():
    from atlas.v3.evaluation import make_model
    rng=np.random.default_rng(17);x=pd.DataFrame(rng.normal(size=(180,12)),columns=FEATURES);y=np.tile([0,1,2],60)
    for spec in [{'family':'logistic','C':.1},{'family':'boosting','max_leaf_nodes':7,'max_iter':100,'l2_regularization':1}]:
        model=make_model(spec);model.fit(x,y);p=model.predict_proba(x.iloc[:5])
        assert p.shape==(5,3)
        np.testing.assert_allclose(p.sum(1),1)


def test_waiting_keeps_original_forecast_dates(tmp_path):
    from atlas.v3.forecast import generate
    from atlas.storage import write_json,read_json
    old={'id':'saved','reference_date':'2026-11-20','target_close_at':'2026-11-25T22:00:00Z'}
    path=tmp_path/'data/v3/forecast.json';write_json(path,old)
    status=generate(tmp_path,'2026-11-29T22:00:00Z')
    assert status['status']=='historical_forecast_outcome_pending'
    assert read_json(path)==old


def test_fundamentals_method_notation_is_normalised():
    point={'text':'The 4-week change is compared with the 5-year P10–P90 band.', 'evidence_ids':['crude']}
    payload={'summary':point,'seasonal_context':point,'supporting_points':[],'opposing_points':[],'limitations':[]}
    result=validate(payload,Explanation,{'crude':{}})
    assert 'four-week' in result['summary']['text']
    assert 'historical percentile band' in result['summary']['text']
    assert payload['summary']['text']==point['text']


@pytest.mark.parametrize('text',['Stocks rose by 999 million barrels.','Price has a 90% chance of increasing.','The current 4-week mean is 412.5 million barrels.'])
def test_numeric_claims_remain_blocked(text):
    point={'text':text,'evidence_ids':['crude']}
    payload={'summary':point,'seasonal_context':point,'supporting_points':[],'opposing_points':[],'limitations':[]}
    with pytest.raises(ValueError,match='numerical claim'):
        validate(payload,Explanation,{'crude':{}})
