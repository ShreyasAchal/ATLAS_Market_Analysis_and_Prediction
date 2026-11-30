import copy
from pathlib import Path
import pytest
from atlas.v3.ai import validate_commentary,strict_schema,Explanation

EVIDENCE={'crude':{'name':'Commercial crude stocks','unit':'million barrels','value':417.797,'weekly_change':3.38,'seasonal_level':{'median':420.5}},'utilisation':{'name':'Refinery utilisation','unit':'percent','weekly_change':1.2}}

def packet(text='Seasonal changes may explain the inventory movement.'):
    return {'interpretation':'bullish','summary':{'text':text,'evidence_ids':['crude']},'seasonal_context':{'text':'Compare the 4-week movement with the 5-year P10–P90 band.','evidence_ids':['crude']},'supporting_points':[],'opposing_points':[],'limitations':[]}

def test_disagreement_does_not_modify_python_assessment():
    context={'label':'bearish','strength':'moderate','probabilities':{'bullish':.2}}
    before=copy.deepcopy(context)
    r=validate_commentary(packet(),EVIDENCE,context)
    assert r['status']=='accepted' and r['disagrees_with_python']
    assert r['python_label']=='bearish' and context==before


def test_bad_claim_does_not_discard_rest_of_commentary():
    p=packet();p['supporting_points']=[{'text':'Inventories rose by 999 million barrels.','evidence_ids':['crude']},{'text':'Supply and downstream demand can point in different directions.','evidence_ids':['crude']}]
    r=validate_commentary(p,EVIDENCE)
    assert r['status']=='accepted_with_warnings'
    assert len(r['output']['supporting_points'])==1
    assert '999' not in str(r['output'])
    assert '999' in str(r['withheld_claims'])


def test_unknown_source_withholds_only_affected_point():
    p=packet();p['seasonal_context']['evidence_ids']=['invented']
    r=validate_commentary(p,EVIDENCE)
    assert r['output']['summary'] and r['output']['seasonal_context'] is None
    assert r['status']=='accepted_with_warnings'


def test_exact_figures_are_rendered_by_python():
    p=packet('The verified observation is {{crude.value}}; compare {{crude.seasonal_level.median}}.')
    r=validate_commentary(p,EVIDENCE)
    assert r['status']=='accepted'
    text=r['output']['summary']['text']
    assert '417.797 million barrels' in text and '420.500 million barrels' in text


def test_percentage_point_units():
    p=packet();p['summary']={'text':'The reported difference is {{utilisation.weekly_change}}.','evidence_ids':['utilisation']}
    r=validate_commentary(p,EVIDENCE)
    assert '1.200 percentage points' in r['output']['summary']['text']


@pytest.mark.parametrize('claim',['Unknown field {{crude.invented}}.','Missing citation for {{utilisation.weekly_change}}.','Invented price target is 100 dollars.'])
def test_unverifiable_summary_does_not_get_interpretation_label(claim):
    r=validate_commentary(packet(claim),EVIDENCE,{'label':'bearish'})
    assert r['status']=='accepted_with_warnings'
    assert r['output']['summary'] is None and r['output']['interpretation']=='not_assessed'
    assert not r['disagrees_with_python']


def test_short_format_kept_and_all_bad_unavailable():
    r=validate_commentary(packet('Mixed.'),EVIDENCE)
    assert r['output']['summary']['text']=='Mixed.' and r['status']=='accepted_with_warnings'
    p=packet('Price rises 90%.');p['seasonal_context']['evidence_ids']=[]
    r=validate_commentary(p,EVIDENCE)
    assert r['status']=='unavailable'


def test_provider_schema_requires_interpretation():
    schema=strict_schema(Explanation)
    assert 'interpretation' in schema['required']
    assert 'default' not in schema['properties']['interpretation']


def test_ai_error_keeps_deterministic_assessment(tmp_path,monkeypatch):
    import pandas as pd
    from atlas.v3 import pipeline
    from atlas.storage import read_json
    data=pd.DataFrame({'crude':[410.,411.]},index=pd.to_datetime(['2026-11-13','2026-11-20']))
    monkeypatch.setattr(pipeline,'retrieve',lambda *a:(data,{},{}))
    monkeypatch.setattr(pipeline,'explain',lambda *a:{'status':'rejected','reason':'Groq HTTP 429'})
    pipeline.refresh_fundamentals(tmp_path,use_ai=False)
    old=read_json(tmp_path/'data/v3/fundamentals.json')
    pipeline.refresh_fundamentals(tmp_path,use_ai=True)
    new=read_json(tmp_path/'data/v3/fundamentals.json')
    assert new['label']==old['label'] and new['strength']==old['strength']
    assert new['ai_status']=='rejected'


def test_dashboard_partial_commentary_and_disagreement(tmp_path):
    from streamlit.testing.v1 import AppTest
    from atlas.storage import write_json
    r=validate_commentary(packet('Invented numerical fact 999.'),EVIDENCE,{'label':'bearish'})
    f={'label':'bearish','strength':'limited','observed_week':'2026-11-20','release_at':None,'source_url':'https://www.eia.gov/petroleum/supply/weekly/','summary':'Python assessment remains bearish.','warnings':[],'comparisons':{},'ai':r}
    write_json(tmp_path/'data/v3/fundamentals.json',f)
    code='from pathlib import Path\nfrom atlas.v3.dashboard import main\nmain(Path('+repr(str(tmp_path))+'))'
    app=AppTest.from_string(code,default_timeout=30).run()
    app.session_state['workspace']='Fundamentals';app.run()
    assert not app.exception
    next(b for b in app.button if b.label=='Read AI commentary').click().run()
    assert not app.exception
    assert any('commentary checks' in w.value for w in app.warning)
    assert not any('Invented numerical fact 999.' in str(x.value) for x in app.markdown)
    f['ai']=validate_commentary(packet(),EVIDENCE,{'label':'bearish'})
    write_json(tmp_path/'data/v3/fundamentals.json',f)
    app.run()
    assert not app.exception
    next(b for b in app.button if b.label=='Read AI commentary').click().run()
    assert not app.exception
    assert any('Alternative AI interpretation' in w.value for w in app.warning)


def test_rate_limit_returns_unavailable_without_erasing_assessment(tmp_path,monkeypatch):
    from atlas.v3 import ai
    monkeypatch.setenv('GROQ_API_KEY','test-only-placeholder')
    monkeypatch.setattr(ai,'settings',lambda root:{'groq_model':'test-model'})
    def limited(*args):raise ValueError('Local rate limit; retry later')
    monkeypatch.setattr(ai,'pace_request',limited)
    assert ai.explain(tmp_path,'fundamentals',EVIDENCE)['status']=='unavailable'


def test_unicode_method_notation_and_percentiles():
    for text in ['The 4‑week increase is within the seasonal range.', 'Stocks remain above the 10th percentile.', 'Movements are within historical 10‑90% bands.']:
        r=validate_commentary(packet(text),EVIDENCE)
        assert r['output']['summary'] is not None


def test_mislabeled_median_and_unproven_record_are_withheld():
    for text in ['Crude stocks median {{crude.value}} million barrels is normal.', 'SPR has the largest 4‑week drop observed.']:
        r=validate_commentary(packet(text),EVIDENCE)
        assert r['output']['summary'] is None


def test_only_approved_uncited_methodology_caveats_pass():
    p=packet();p['limitations']=[{'text':'Seasonal benchmarks are based on a limited five‑year sample, which may not capture longer‑term shifts.','evidence_ids':[]}, {'text':'A refinery exploded yesterday.','evidence_ids':[]}]
    r=validate_commentary(p,EVIDENCE)
    assert len(r['output']['limitations'])==1
    assert r['output']['limitations'][0]['evidence_type']=='methodology'
