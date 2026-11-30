from pathlib import Path
import time
import pytest
from streamlit.testing.v1 import AppTest
ROOT=Path(__file__).resolve().parents[1]
@pytest.mark.parametrize('snapshot',[False,True])
def test_all_research_views(monkeypatch,snapshot):
    if snapshot:monkeypatch.setenv('ATLAS_RESEARCH_SNAPSHOT','1')
    else:monkeypatch.delenv('ATLAS_RESEARCH_SNAPSHOT',raising=False)
    app=AppTest.from_file(str(ROOT/'app.py'),default_timeout=30).run()
    assert not app.exception
    app.session_state['v3_expires']=time.time()+1800;app.run()
    for page in ['Overview','Fundamentals','News & context','Market data','Developer tools']:
        app.session_state['workspace']=page;app.run();assert not app.exception,page
        if page in ['Fundamentals','News & context']:
            view=next(r for r in app.radio if r.label=='View')
            for option in view.options:
                next(r for r in app.radio if r.label=='View').set_value(option).run()
                assert not app.exception,(page,option)


@pytest.mark.parametrize('has_evaluation',[False,True])
def test_evaluation_dialog_uses_explicit_fixture(monkeypatch,tmp_path,has_evaluation):
    """Exercise both fresh installations and saved results without private artifacts."""
    from atlas.storage import write_json
    monkeypatch.delenv('ATLAS_RESEARCH_SNAPSHOT',raising=False)
    if has_evaluation:
        write_json(tmp_path/'artifacts/v3/research_summary.json',{
            'period_note':'Synthetic UI test fixture; not a measured model result.',
            'comparison':[{'model':'fixture_model','balanced_accuracy':0.5}],
            'experiments':[],
        })
    code='from pathlib import Path\nfrom atlas.v3.dashboard import main\nmain(Path('+repr(str(tmp_path))+'))'
    app=AppTest.from_string(code,default_timeout=30).run()
    app.session_state['workspace']='Market data'
    app.session_state['v3_expires']=time.time()+1800
    app.run()
    assert not app.exception
    buttons=[b for b in app.button if b.label=='Understand these results']
    assert bool(buttons)==has_evaluation
    if has_evaluation:
        assert app.dataframe[0].value.iloc[0]['model']=='fixture_model'
        buttons[0].click().run()
        assert not app.exception
        assert any(s.value=='Model evaluation' for s in app.subheader)
        assert any('Balanced accuracy' in str(m.value) for m in app.markdown)
    else:
        assert not app.dataframe
