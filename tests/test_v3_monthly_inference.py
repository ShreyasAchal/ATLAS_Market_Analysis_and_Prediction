import copy
from pathlib import Path
import numpy as np
import pandas as pd
from atlas.v3.market import clean_bars, features, FEATURES
from atlas.v3.inference import replay, bundle_valid
from atlas.v3.primary import COLUMNS
from atlas.v3.monthly_market import window_figure


def sample():
    dates=pd.bdate_range('2026-11-20',periods=10)
    cal=pd.DataFrame({'date':dates,'close_utc':dates.tz_localize('UTC')+pd.Timedelta(hours=22)})
    raw=pd.DataFrame({'date':dates,'contract':'CLF27','root':'CL','open':80.,'high':82.,'low':79.,'close':81.,'volume':100.,'status':'preliminary'})
    row=pd.Series({**{c:1. for c in COLUMNS},'date':dates[0],'contract':'CLF27','close':81.,'atr20':2.})
    bundle={'refit_date':'2026-11-01','last_training_target':'2026-09-30','last_calibration_target':'2026-10-30','signature':'s','supported':False}
    return dates,cal,raw,row,bundle


def test_preliminary_is_inference_only_and_unknown_still_rejected():
    dates,cal,raw,row,b=sample();original=raw.copy(deep=True)
    assert clean_bars(raw,dates)[0].empty
    good,_=clean_bars(raw,dates,allow_preliminary=True)
    assert len(good)==len(raw) and good.status.eq('preliminary').all()
    pd.testing.assert_frame_equal(raw,original)
    raw.loc[0,'status']='unknown';raw.loc[1,'high']=70
    good,bad=clean_bars(raw,dates,allow_preliminary=True)
    assert len(bad)==2


def test_replay_cutoffs_target_and_future_price_independence(monkeypatch):
    dates,cal,raw,row,b=sample()
    from atlas.v3 import inference
    monkeypatch.setattr(inference,'predict',lambda bundle,r,p:(np.array([.2,.3,.5]),{}))
    ex=pd.DataFrame({'contract':['CLF27'],'last_trade_date':['2026-12-20']})
    p={'k':.5,'policy_id':'p'};now=pd.Timestamp('2026-12-01T00:00Z')
    f,reason=replay(row,b,p,cal,ex,raw,now)
    assert reason is None and f['uses_preliminary'] and f['reconstructed']
    assert f['target_date']==str(dates[3].date())
    raw.loc[raw.date>row.date,'close']=999
    g,_=replay(row,b,p,cal,ex,raw,now)
    assert f==g
    late=dict(b,last_calibration_target=str(row.date.date()))
    assert not bundle_valid(late,row.date)
    assert replay(row,late,p,cal,ex,raw,now)[0] is None


def test_month_chart_future_boundary_gaps_and_symbolic_arrow():
    dates,cal,raw,row,b=sample()
    raw=raw.drop(2)
    fig,target=window_figure(raw,dates,'2026-11-01',dates[0],{'direction':'bullish'})
    assert target==dates[3]
    assert len(fig.layout.shapes)==3
    assert fig.layout.annotations[0].arrowhead==3
    highlighted=next(t for t in fig.data if t.name=='Selected three-session movement')
    assert len(highlighted.y)==4 and np.isnan(highlighted.y[2])
    # End-of-month targets extend into December instead of truncating the horizon.
    fig,target=window_figure(raw,dates,'2026-11-01',dates[6],{'direction':'neutral'})
    assert target.month==12


def test_monthly_page_renders_private_data_without_training(tmp_path,monkeypatch):
    from streamlit.testing.v1 import AppTest
    dates,cal,raw,row,b=sample()
    (tmp_path/'data/v3/finz').mkdir(parents=True);(tmp_path/'config/v3').mkdir(parents=True)
    raw.to_parquet(tmp_path/'data/v3/finz/bars.parquet')
    cal.assign(eligible=True).to_csv(tmp_path/'config/v3/sessions.verified-current.csv',index=False)
    code=f"from pathlib import Path\nfrom atlas.v3.monthly_market import chart\nchart(Path({str(tmp_path)!r}),{{}})"
    at=AppTest.from_string(code).run(timeout=20)
    assert not at.exception
    assert any(x.label=='Month' for x in at.selectbox)


def test_generate_falls_back_without_advancing_dates(tmp_path,monkeypatch):
    from atlas.v3 import inference
    from atlas.storage import write_json, read_json
    dates,cal,raw,row,b=sample()
    p={'k':.5,'policy_id':'p','status':'frozen'}
    for folder in ['config/v3','artifacts/v3','data/v3/finz']:(tmp_path/folder).mkdir(parents=True,exist_ok=True)
    write_json(tmp_path/'artifacts/v3/frozen_policy.json',{})
    verified=cal.assign(eligible=True,verified=True,source='https://www.cmegroup.com/test')
    verified.to_csv(tmp_path/'config/v3/sessions.verified-current.csv',index=False)
    verified.to_csv(tmp_path/'config/v3/sessions.csv',index=False)
    ex=pd.DataFrame({'contract':['CLF27'],'last_trade_date':['2026-12-20'],'verified':[True],'source':['https://www.cmegroup.com/test']})
    for name in ['expiries.csv','expiries.verified-current.csv']:ex.to_csv(tmp_path/'config/v3'/name,index=False)
    raw.to_parquet(tmp_path/'data/v3/finz/bars.parquet')
    monkeypatch.setattr(inference,'prepare',lambda root,now:(raw,row.to_frame().T,{'excluded_origins':[]}))
    monkeypatch.setattr(inference,'policy',lambda root:p)
    monkeypatch.setattr(inference,'predict',lambda bundle,r,p:(np.array([.2,.3,.5]),{}))
    result=inference.generate_available(tmp_path,'2026-12-01T00:00Z',lambda ref:b)
    f=read_json(tmp_path/'data/v3/forecast.json')
    assert result['status']=='latest_available'
    assert f['reference_date']=='2026-11-20' and f['target_date']=='2026-11-25'
    assert f['reconstructed'] and f['uses_preliminary']
    again=inference.generate_available(tmp_path,'2026-12-01T01:00Z',lambda ref:b)
    assert again['forecast_id']==result['forecast_id']
    # If archive coverage deteriorates, the dated saved forecast survives unchanged.
    monkeypatch.setattr(inference,'prepare',lambda root,now:(raw,pd.DataFrame(),{'excluded_origins':[]}))
    result=inference.generate_available(tmp_path,'2026-12-01T02:00Z',lambda ref:b)
    assert result['last_forecast_id']==f['id']
    assert read_json(tmp_path/'data/v3/forecast.json')==f


def test_prepare_excludes_unfinished_sessions_before_feature_build(tmp_path,monkeypatch):
    from atlas.v3 import inference
    dates,cal,raw,row,b=sample()
    (tmp_path/'config/v3').mkdir(parents=True);(tmp_path/'data/v3/finz').mkdir(parents=True)
    cal.to_csv(tmp_path/'config/v3/sessions.csv',index=False)
    pd.DataFrame({'contract':['CLF27']}).to_csv(tmp_path/'config/v3/expiries.csv',index=False)
    raw.to_parquet(tmp_path/'data/v3/finz/bars.parquet')
    seen=[]
    def build(bars,*args,**kwargs):
        seen.extend(bars.date.tolist());assert kwargs['allow_preliminary']
        return pd.DataFrame(),{}
    monkeypatch.setattr(inference,'dataset',build)
    inference.prepare(tmp_path,pd.Timestamp('2026-11-23T20:00Z'))
    assert seen==[pd.Timestamp('2026-11-20')]
