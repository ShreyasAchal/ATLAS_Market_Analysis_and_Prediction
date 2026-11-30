"""Reader/developer separation and reader-facing dialog/navigation regression tests."""
from pathlib import Path
import time
import pytest
from streamlit.testing.v1 import AppTest
ROOT=Path(__file__).resolve().parents[1]

def reader(monkeypatch):
    monkeypatch.setenv('ATLAS_RESEARCH_SNAPSHOT','1')
    return AppTest.from_file(str(ROOT/'app.py'),default_timeout=30).run()

def test_reader_pages_do_not_expose_raw_records_or_evaluation_grid(monkeypatch):
    app=reader(monkeypatch)
    assert not any(b.key=='nav_Developer tools' for b in app.button)
    for page in ['Home','Overview','Fundamentals','News & context','Market data']:
        app.session_state['workspace']=page;app.run();assert not app.exception
        assert len(app.json)==0
        assert not any(b.label=='Understand these results' for b in app.button)
        if page in ['Fundamentals','News & context']:
            for view in next(r for r in app.radio if r.label=='View').options:
                next(r for r in app.radio if r.label=='View').set_value(view).run()
                assert not app.exception
                assert len(app.json)==0

def test_context_navigation_and_indicator_dialog(monkeypatch):
    app=reader(monkeypatch)
    app.session_state['workspace']='Overview';app.run()
    next(b for b in app.button if b.label=='Explore fundamentals →').click().run()
    assert app.session_state['workspace']=='Fundamentals'
    next(b for b in app.button if b.key=='indicator_crude').click().run()
    assert not app.exception and len(app.json)==0
    assert any('Commercial crude stocks' in str(x.value) for x in app.subheader)
    assert any('historical' in str(x.value).lower() for x in app.markdown)

def test_expired_developer_session_removes_diagnostics(monkeypatch):
    app=reader(monkeypatch);app.session_state['v3_expires']=time.time()+1800;app.run()
    app.session_state['workspace']='Developer tools';app.run();assert len(app.json)>0
    app.session_state['v3_expires']=0;app.run()
    assert app.session_state['workspace']=='Overview'
    assert not any(b.key=='nav_Developer tools' for b in app.button) and len(app.json)==0

def test_expired_forecast_is_labelled_in_market_view_and_dialog(tmp_path):
    from atlas.storage import write_json
    write_json(tmp_path/'data/v3/forecast.json',{'direction':'bullish','contract':'CLZ20','reference_date':'2020-01-02','reference_close_at':'2020-01-02T22:00:00+00:00','target_date':'2020-01-07','target_close_at':'2020-01-07T22:00:00+00:00','probabilities':{'bearish':.2,'neutral':.3,'bullish':.5}})
    code='from pathlib import Path\nfrom atlas.v3.dashboard import main\nmain(Path('+repr(str(tmp_path))+'))'
    app=AppTest.from_string(code,default_timeout=30).run()
    app.session_state['workspace']='Market data';app.run()
    assert not app.exception
    assert any('has expired' in w.value for w in app.warning)
    next(b for b in app.button if b.label=='View forecast details').click().run()
    assert not app.exception and len(app.json)==0
    assert any('has expired' in w.value for w in app.warning)

def test_incomplete_source_citation_has_a_readable_fallback():
    from atlas.v3.ui import source_record
    assert source_record('EIA weekly report')==('EIA weekly report','')
    assert source_record('EIA: https://www.eia.gov/')==('EIA','https://www.eia.gov/')
