import copy
import math
from pathlib import Path
from atlas.v3.tentative import groups

def evidence(**values):return {k:{'weekly_change':v,'name':k,'unit':'million barrels','level_position':'usual'} for k,v in values.items()}

def test_groups_preserve_main_assessment_and_handle_conflicts():
    e=evidence(crude=1.109,cushing=-.534,production=.033,imports=.674,exports=-1.219,runs=.428,utilisation=1.8,gas_stock=1.733,gas_demand=-.076,dist_stock=.715,dist_demand=.132,total_demand=.863,spr=-2.896)
    original=copy.deepcopy(e);rows=groups(e)
    assert [r['indication'] for r in rows]==['Mixed','Bearish','Bullish','Bearish','Mixed','Context only']
    assert e==original
    assert '+1.926' in rows[1]['explanation']

def test_missing_is_not_neutral_or_invented():
    assert all(r['indication']=='Unclear' for r in groups({})[:5])
    assert groups(evidence(crude=math.nan,cushing=-1))[0]['indication']=='Unclear'
    assert groups(evidence(gas_stock=0,gas_demand=0))[3]['indication']=='Little change'
    assert groups(evidence(gas_stock=-1,gas_demand=1))[3]['indication']=='Bullish'

def test_popup_present_even_for_insufficient_evidence(monkeypatch):
    from streamlit.testing.v1 import AppTest
    root=Path(__file__).resolve().parents[1]
    monkeypatch.setenv('ATLAS_RESEARCH_SNAPSHOT','1')
    code="""from pathlib import Path
from atlas.v3.dashboard import fundamentals
fundamentals(Path(ROOT),{'label':'insufficient evidence','strength':'limited','comparisons':{},'warnings':[]},False,True)
""".replace('ROOT',repr(str(root)))
    at=AppTest.from_string(code).run()
    next(b for b in at.button if b.label=='Tentative forecast').click().run()
    assert not at.exception
    assert any('What this week' in s.value for s in at.subheader)
