import io
import json
from pathlib import Path
import zipfile

import pandas as pd
import pytest

from atlas.v3 import cloud
from atlas.v3.cloud_operations import merge_bars, execute
from atlas.v3.store import Store

ROOT=Path(__file__).resolve().parents[1]


def test_private_bundle_roundtrip_and_history(tmp_path):
    source=tmp_path/'source';source.mkdir()
    (source/'data/v3').mkdir(parents=True)
    (source/'data/v3/news.json').write_text('{"direction":"unclear"}')
    store=Store(source,'worker');rid=store.append('news_weekly','week',{'summary':'verified'});store.db.close()
    payload=cloud.pack(ROOT,source)
    restored=tmp_path/'restored';cloud.unpack(ROOT,payload,restored)
    cloud.restore_records(restored)
    check=Store(restored)
    assert [r['id'] for r in check.records('news_weekly')]==[rid]
    check.db.close()
    assert json.loads((restored/'data/v3/news.json').read_text())['direction']=='unclear'
    assert not (restored/'.env').exists()


def archive(files,manifest=None):
    out=io.BytesIO()
    with zipfile.ZipFile(out,'w') as z:
        for n,b in files.items():z.writestr(n,b)
        z.writestr('manifest.json',json.dumps(manifest or {'format':1,'files':{n:cloud.digest(b) for n,b in files.items()}}))
    return out.getvalue()


@pytest.mark.parametrize('name',['../outside','.env','config/v3/market_primary.json','docs/v3/news/context_2026.json','app.py'])
def test_bundle_rejects_unapproved_paths_before_writing(tmp_path,name):
    with pytest.raises(cloud.CloudError,match='path'):
        cloud.unpack(ROOT,archive({name:b'injected'}),tmp_path)
    assert not list(tmp_path.iterdir())


def test_checksum_and_unapproved_model_rejected(tmp_path,monkeypatch):
    import joblib
    monkeypatch.setattr(joblib,'load',lambda *_:pytest.fail('Untrusted model was deserialized'))
    with pytest.raises(cloud.CloudError,match='manifest'):
        cloud.unpack(ROOT,archive({'data/v3/news.json':b'{}'},{'format':1,'files':{}}),tmp_path)
    with pytest.raises(cloud.CloudError,match='approved artifact'):
        cloud.unpack(ROOT,archive({cloud.MODEL:b'untrusted pickle'}),tmp_path)
    with pytest.raises(cloud.CloudError,match='Upload'):
        cloud.frozen_bundle(ROOT,tmp_path,'2026-11-30')


def test_record_tampering_detected(tmp_path):
    p=tmp_path/'data/v3';p.mkdir(parents=True)
    (p/'cloud_records.json').write_text(json.dumps([{'id':'fake','kind':'forecast','key':'x','payload':{},'created_at':'now'}]))
    with pytest.raises(cloud.CloudError,match='record checksum'):cloud.restore_records(tmp_path)


def bars():
    return pd.DataFrame([dict(contract='CLF27',date=f'2026-11-{d}',root='CL',open=80.,high=81.,low=79.,close=80.,volume=10,status='final') for d in ['19','20']])


def test_incremental_update_retains_history_and_revisions():
    old=bars();new=bars().tail(1).copy();new['close']=80.5;new['status']='preliminary'
    merged=merge_bars(old,new)
    assert len(merged)==2
    assert merged.iloc[0]['status']=='final'
    assert merged.iloc[1]['status']=='preliminary' and merged.iloc[1].close==80.5
    assert old.iloc[1]['status']=='final' and old.iloc[1].close==80
    assert len(merge_bars(merged,new))==2


def test_duplicate_update_rejected():
    with pytest.raises(cloud.CloudError):merge_bars(bars(),pd.concat([bars(),bars()]))


def test_failed_operation_never_publishes(tmp_path,monkeypatch):
    class Fake:
        def authorize(self,admin=False):assert admin
        def head(self):return None
        def publish(self,*args):pytest.fail('Failed operation was published')
    from atlas.v3 import cloud_operations as ops
    def fail(*args):raise ValueError('source failed')
    monkeypatch.setattr(ops,'run',fail)
    with pytest.raises(ValueError,match='source failed'):execute(ROOT,Fake(),'Refresh fundamentals')


def test_initial_upload_cannot_replace_history():
    class Fake:
        def authorize(self,admin=False):pass
        def head(self):return 'existing'
    # Reject before fetching or mutating the existing archive.
    with pytest.raises(cloud.CloudError,match='Initial upload'):
        execute(ROOT,Fake(),'upload',upload=b'anything')


def test_online_forecast_passes_frozen_loader_and_never_trains(tmp_path,monkeypatch):
    from atlas.v3 import cloud_operations,forecast
    def generate(root,**kwargs):
        assert root==tmp_path
        with pytest.raises(cloud.CloudError,match='Upload'):kwargs['bundle_loader']('2026-11-30')
        return {'status':'waiting'}
    monkeypatch.setattr(forecast,'generate',generate)
    assert cloud_operations.run(ROOT,tmp_path,'Generate forecast')=={'status':'waiting'}


def configured(monkeypatch):
    monkeypatch.setenv('ATLAS_SUPABASE_URL','https://example.supabase.co')
    monkeypatch.setenv('ATLAS_SUPABASE_PUBLISHABLE_KEY','public-test-key')


def test_api_errors_never_include_credentials(monkeypatch):
    configured(monkeypatch)
    class Response:status_code=403;text='SECRET TOKEN response body'
    monkeypatch.setattr(cloud.requests,'request',lambda *a,**k:Response())
    with pytest.raises(cloud.CloudError) as error:cloud.Client('SECRET TOKEN').head()
    assert 'SECRET' not in str(error.value)


def test_reader_cannot_authorize_as_admin(monkeypatch):
    configured(monkeypatch);client=cloud.Client('reader-token')
    class Response:
        def __init__(self,value):self.value=value
        def json(self):return self.value
    def response(method,path,**kwargs):
        return Response({'id':'00000000-0000-0000-0000-000000000001'} if path=='/auth/v1/user' else [{'access_role':'reader'}])
    monkeypatch.setattr(client,'request',response)
    with pytest.raises(cloud.CloudError,match='authorised'):client.authorize(admin=True)


def test_publish_readback_and_compare_and_swap(monkeypatch):
    configured(monkeypatch);client=cloud.Client('admin-token');events=[]
    monkeypatch.setattr(client,'authorize',lambda admin:'00000000-0000-0000-0000-000000000001')
    monkeypatch.setattr(client,'head',lambda:'previous')
    monkeypatch.setattr(client,'download',lambda d:events.append('readback'))
    class Response:
        def json(self):return []  # Head changed during upload.
    def request(method,path,**kwargs):events.append(method+' '+path);return Response()
    monkeypatch.setattr(client,'request',request)
    with pytest.raises(cloud.CloudError,match='Concurrent'):client.publish(b'zip','previous','test')
    assert events[1]=='readback'
    assert events[-1]=='PATCH /rest/v1/atlas_cloud_head'


def test_cloud_mode_does_not_accept_local_developer_password(monkeypatch):
    from streamlit.testing.v1 import AppTest
    monkeypatch.setenv('ATLAS_CLOUD_ENABLED','1');monkeypatch.setenv('ATLAS_RESEARCH_SNAPSHOT','1')
    at=AppTest.from_file(str(ROOT/'app.py'),default_timeout=20)
    at.session_state['workspace']='Developer tools';at.session_state['v3_expires']=99999999999
    at.run()
    assert not at.exception
    assert at.session_state['workspace']=='Overview'
    assert not any(b.label=='Generate forecast' for b in at.button)


def test_cloud_fallback_uses_dated_demo(monkeypatch):
    from atlas.v3.dashboard import load,snapshot_mode
    monkeypatch.setenv('ATLAS_CLOUD_ENABLED','1');monkeypatch.setenv('ATLAS_RESEARCH_SNAPSHOT','0')
    assert snapshot_mode(ROOT)
    assert load(ROOT,'data/v3/fundamentals.json',{})==json.loads((ROOT/'demo/v3/data/v3/fundamentals.json').read_text())
