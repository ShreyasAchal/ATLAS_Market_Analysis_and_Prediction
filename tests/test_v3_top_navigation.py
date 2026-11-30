from pathlib import Path
from streamlit.testing.v1 import AppTest
from atlas.v3.market_view import price_change
ROOT=Path(__file__).resolve().parents[1]

def app(monkeypatch):
    monkeypatch.setenv('ATLAS_RESEARCH_SNAPSHOT','1')
    return AppTest.from_file(str(ROOT/'app.py'),default_timeout=30).run()

def click(a,key):
    next(b for b in a.button if b.key==key).click().run()
    assert not a.exception

def test_landing_has_no_navigation_and_workspace_home_round_trip(monkeypatch):
    a=app(monkeypatch)
    assert len(a.sidebar)==0 and not any(str(b.key).startswith('nav_') for b in a.button)
    assert not any(b.key=='developer_login' for b in a.button)
    click(a,'start_analysis')
    assert a.session_state['workspace']=='Overview'
    for page in ['Fundamentals','News & context','Market data','Overview']:
        click(a,'nav_'+page)
        assert a.session_state['workspace']==page and len(a.sidebar)==0
    assert any(b.key=='developer_login' for b in a.button)
    click(a,'nav_Home')
    assert a.session_state['workspace']=='Home' and not any(str(b.key).startswith('nav_') for b in a.button)

def test_wider_table_is_in_dialog_and_reference_combines_history(monkeypatch):
    a=app(monkeypatch);click(a,'start_analysis');click(a,'nav_Fundamentals')
    assert len(a.dataframe)==0
    next(b for b in a.button if b.label=='Open petroleum indicator table').click().run()
    assert not a.exception and len(a.dataframe)==1 and len(a.json)==0
    next(r for r in a.radio if r.label=='View').set_value('Reference & history').run()
    assert not a.exception and not a.selectbox
    assert len(a.dataframe)==1 and len(a.get('plotly_chart'))==1
    assert any(s.value=='Commercial crude stocks' for s in a.subheader)
    next(r for r in a.radio if r.label=='Choose an indicator').set_value('gas_demand').run()
    assert not a.exception and len(a.dataframe)==1
    assert any(s.value=='Gasoline products supplied' for s in a.subheader)

def test_chart_controls_use_button_style_choices(monkeypatch):
    import pandas as pd
    from atlas.v3 import display_data
    d=pd.DataFrame({'date':pd.to_datetime(['2026-11-23','2026-11-24']),'open':[80.,81.],'high':[83.,84.],'low':[79.,80.],'close':[82.,83.],'volume':[100,150],'contract':['CLF27']*2,'status':['final']*2})
    monkeypatch.setattr(display_data,'local_roll',lambda root:(d.copy(),{'label':'Synthetic test contract selection'}))
    monkeypatch.setattr(display_data,'read',lambda root,name:(d.copy(),{'label':'Synthetic test display only'}))
    a=app(monkeypatch)
    assert not a.selectbox
    assert {'Bar interval','Date window','Chart style'}<=set(r.label for r in a.radio)
    for interval in ['Weekly','Hourly','Daily']:
        next(r for r in a.radio if r.label=='Bar interval').set_value(interval).run()
        assert not a.exception
    next(r for r in a.radio if r.label=='Date window').set_value('Current month').run()
    assert not a.exception

def test_price_arrows_handle_up_down_flat_missing_and_zero():
    assert price_change(102,100)==('green','↑','+2.000 (+2.00%)')
    assert price_change(99,100)==('red','↓','-1.000 (-1.00%)')
    assert price_change(100,100)[0:2]==('gray','↔')
    assert price_change(100,None)[2]=='No prior close'
    assert price_change(1,0)[2]=='+1.000'
