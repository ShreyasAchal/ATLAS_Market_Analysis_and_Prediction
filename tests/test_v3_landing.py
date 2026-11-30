from pathlib import Path
import json
import pandas as pd
import pytest
from streamlit.testing.v1 import AppTest
from atlas.v3 import display_data as data
ROOT=Path(__file__).resolve().parents[1]

def bars():
    return pd.DataFrame({'date':['2026-11-23','2026-11-24'],'open':[80.,81.],'high':[83.,84.],'low':[79.,80.],'close':[82.,83.],'volume':[100,150],'contract':['CLF27']*2,'status':['final']*2})

def test_display_validation_and_partial_week():
    d=data.validate(bars());w=data.weekly(d)
    assert w.iloc[0]['open']==80 and w.iloc[0]['close']==83 and w.iloc[0]['volume']==250
    assert bool(w.iloc[0]['partial'])
    with pytest.raises(ValueError,match='Duplicate'):data.validate(pd.concat([bars(),bars()]))
    d=bars();d.loc[0,'high']=70
    with pytest.raises(ValueError,match='range'):data.validate(d)
    with pytest.raises(ValueError,match='Incomplete'):data.frame({'result':{'columns':[],'rows':[],'truncated':True}})

def test_local_pack_keeps_chart_basis_and_preliminary_status(tmp_path):
    d=bars();d.loc[1,'status']='preliminary'
    data.save(tmp_path,'cl_atlas',d,{'label':'ATLAS volume-roll selection','basis':'Unadjusted'})
    got,meta=data.local_roll(tmp_path)
    assert got.iloc[-1].status=='preliminary' and meta['basis']=='Unadjusted'
    assert not (tmp_path/'data/v3/market_dataset.parquet').exists()

def test_failed_refresh_retains_cache_and_does_not_touch_training(tmp_path,monkeypatch):
    data.save(tmp_path,'cl_daily',bars(),{'label':'Saved daily history'})
    old=(tmp_path/'data/v3/display/cl_daily.json').read_bytes()
    monkeypatch.setenv('FINZDATA_API_KEY','test-only')
    class Response:status_code=403
    monkeypatch.setattr(data.requests,'get',lambda *a,**kw:Response())
    out=data.refresh(tmp_path,'2026-01-01','2026-11-27')
    assert (tmp_path/'data/v3/display/cl_daily.json').read_bytes()==old
    assert all('failed' in x['status'] for x in out['results'])
    assert not (tmp_path/'data/v3/market_dataset.parquet').exists()

def test_landing_start_theme_and_all_workflow_dialogs(monkeypatch):
    monkeypatch.setenv('ATLAS_RESEARCH_SNAPSHOT','1')
    app=AppTest.from_file(str(ROOT/'app.py'),default_timeout=30).run()
    assert not app.exception and app.session_state['workspace']=='Home'
    assert len(app.sidebar)==0
    next(b for b in app.button if b.key=='about_atlas').click().run()
    assert not app.exception
    for name in ['Market data','Fundamentals','News & context']:
        next(b for b in app.button if b.key=='workflow_'+name).click().run()
        assert not app.exception
        assert any(name+' · source to assessment'==s.value for s in app.subheader)
        next(b for b in app.button if b.label=='← Back to the three components').click().run()
        assert not app.exception
    app.session_state['atlas_intro']=None;app.run()
    next(b for b in app.button if b.key=='start_analysis').click().run()
    assert app.session_state['workspace']=='Overview' and not app.exception
    next(b for b in app.button if b.key=='appearance').click().run()
    assert app.session_state['dark_appearance'] is False and not app.exception

def test_hourly_and_weekly_views_with_private_pack(tmp_path):
    data.save(tmp_path,'cl_daily',bars(),{'label':'Provider continuous','timezone':'Session date'})
    h=bars();h['date']=['2026-11-24T10:00:00','2026-11-24T11:00:00'];h['status']='unverified'
    data.save(tmp_path,'cl_hourly',h,{'label':'CLF27 hourly','timezone':'America/New_York'})
    code='from pathlib import Path\nfrom atlas.v3.dashboard import main\nmain(Path('+repr(str(tmp_path))+'))'
    app=AppTest.from_string(code,default_timeout=30).run();assert not app.exception
    next(s for s in app.radio if s.label=='Bar interval').set_value('Weekly').run();assert not app.exception
    next(s for s in app.radio if s.label=='Bar interval').set_value('Hourly').run();assert not app.exception
    # A user's previous daily exclusion preference is retained; explicitly enable unverified hourly bars.
    next(c for c in app.checkbox if c.label=='Include preliminary / unverified bars').set_value(True).run()
    assert not app.exception
    assert any('hourly' in str(s.value).lower() for s in app.markdown)
