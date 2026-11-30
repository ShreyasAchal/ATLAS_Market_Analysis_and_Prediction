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
    app.session_state['workspace']='Market data';app.run()
    next(b for b in app.button if b.label=='Understand these results').click().run()
    assert not app.exception
