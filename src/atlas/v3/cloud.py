"""Private, versioned cloud releases. No service-role key or model training.

Supabase Auth verifies identity; database/storage RLS decides access. A separate
reader account can retrieve releases but cannot publish. Admin tokens exist only
in their Streamlit session. Requests never echo remote bodies or credentials.
"""
import hashlib
import io
import json
import os
from pathlib import Path
import re
import shutil
import tempfile
import time
import uuid
import zipfile

import requests

from .store import Store, KINDS, canonical

BUCKET = 'atlas-v3-private'
LIMIT = 48 * 1024 * 1024
EXPANDED_LIMIT = 120 * 1024 * 1024
MODEL = 'artifacts/v3/cloud_primary.joblib'
POLICY = 'artifacts/v3/frozen_policy.json'
FILES = {
    'config/v3/sessions.csv', 'config/v3/expiries.csv',
    MODEL, POLICY, 'data/v3/finz/bars.parquet', 'data/v3/market_dataset.parquet',
    'data/v3/fundamentals.json', 'data/v3/fundamentals_monthly.json',
    'data/v3/eia_history.csv', 'data/v3/news.json', 'data/v3/forecast.json',
    'data/v3/market_status.json', 'data/v3/market_quality.json',
    'data/v3/cloud_records.json', 'data/v3/cloud_operation.json',
    'data/v3/cloud_ai_usage.json', 'data/v3/monthly_forecasts.json',
    'data/v3/display/health.json',
    *{'data/v3/display/'+n+'.json' for n in
      ['cl_atlas','cl_daily','cl_hourly','quote_DXY','quote_CL','quote_BZ','quote_NG','quote_GC']},
}


class CloudError(ValueError):
    """A diagnostic safe to display without credential-bearing HTTP details."""


def enabled():
    return os.getenv('ATLAS_CLOUD_ENABLED') == '1'


def digest(data):
    return hashlib.sha256(data).hexdigest()


class Client:
    def __init__(self, token=None):
        self.url = os.getenv('ATLAS_SUPABASE_URL', '').rstrip('/')
        self.key = os.getenv('ATLAS_SUPABASE_PUBLISHABLE_KEY', '')
        if not re.fullmatch(r'https://[a-z0-9-]+\.supabase\.co', self.url) or not self.key:
            raise CloudError('Configure the Supabase project URL and publishable key in Streamlit Secrets.')
        self.token = token

    def request(self, method, path, **kwargs):
        headers = {'apikey': self.key}
        if self.token:
            headers['Authorization'] = 'Bearer ' + self.token
        headers.update(kwargs.pop('headers', {}))
        try:
            r = requests.request(method, self.url + path, headers=headers,
                                 timeout=(10, 90), allow_redirects=False, **kwargs)
        except requests.RequestException:
            raise CloudError('Supabase connection failed; the previous release is retained.') from None
        if not 200 <= r.status_code < 300:
            raise CloudError(f'Supabase request failed (HTTP {r.status_code}). Check account access and configuration.')
        return r

    def sign_in(self, email, password):
        obj = self.request('POST', '/auth/v1/token?grant_type=password',
                           json={'email': email, 'password': password}).json()
        self.token = obj['access_token']
        return {'token': self.token, 'until': time.time() + min(1800, int(obj.get('expires_in', 1800)) - 30)}

    def authorize(self, admin=False):
        if not self.token:
            raise CloudError('Sign in to continue.')
        user = self.request('GET', '/auth/v1/user').json()
        uid = str(uuid.UUID(user['id']))
        rows = self.request('GET', '/rest/v1/atlas_cloud_access',
                            params={'user_id': 'eq.'+uid, 'select': 'access_role'}).json()
        role = rows[0]['access_role'] if len(rows) == 1 else None
        if role not in ('reader', 'admin') or (admin and role != 'admin'):
            raise CloudError('This account is not authorised for this operation.')
        self.role = role
        return uid

    def head(self):
        rows = self.request('GET', '/rest/v1/atlas_cloud_head',
                            params={'channel': 'eq.primary', 'select': 'revision'}).json()
        return rows[0]['revision'] if rows else None

    def release(self, revision):
        revision = str(uuid.UUID(revision))
        rows = self.request('GET', '/rest/v1/atlas_cloud_releases',
                            params={'revision': 'eq.'+revision, 'select': '*'}).json()
        if len(rows) != 1:
            raise CloudError('Saved release is unavailable.')
        return rows[0]

    def download(self, release):
        path = release['object_path']
        if path != f"v3/releases/{release['revision']}.zip" or not 0 < release['byte_size'] <= LIMIT:
            raise CloudError('Invalid release descriptor.')
        # Bound the response even if server metadata is inconsistent.
        r = self.request('GET', '/storage/v1/object/authenticated/'+BUCKET+'/'+path, stream=True)
        chunks, size = [], 0
        try:
            for chunk in r.iter_content(1024*1024):
                size += len(chunk)
                if size > LIMIT:
                    raise CloudError('Private release exceeds the supported size.')
                chunks.append(chunk)
        finally:
            r.close()
        data = b''.join(chunks)
        if size != release['byte_size'] or digest(data) != release['sha256']:
            raise CloudError('Private release checksum mismatch; previous files retained.')
        return data

    def publish(self, data, expected, operation):
        uid = self.authorize(admin=True)
        if self.head() != expected:
            raise CloudError('Another update was published. Reload before retrying.')
        if len(data) > LIMIT:
            raise CloudError('Release is too large; previous release retained.')
        revision = str(uuid.uuid4())
        path = f'v3/releases/{revision}.zip'
        self.request('POST', '/storage/v1/object/'+BUCKET+'/'+path, data=data,
                     headers={'Content-Type': 'application/zip', 'x-upsert': 'false'})
        descriptor = dict(revision=revision, object_path=path, sha256=digest(data),
                          byte_size=len(data), created_by=uid, operation=operation)
        # Read back before making this version visible to the reader account.
        self.download(descriptor)
        self.request('POST', '/rest/v1/atlas_cloud_releases', json=descriptor)
        if expected is None:
            self.request('POST', '/rest/v1/atlas_cloud_head', json={'channel': 'primary', 'revision': revision})
        else:
            rows = self.request('PATCH', '/rest/v1/atlas_cloud_head',
                                params={'channel': 'eq.primary', 'revision': 'eq.'+expected},
                                headers={'Prefer': 'return=representation'}, json={'revision': revision}).json()
            if len(rows) != 1:
                raise CloudError('Concurrent update detected; reload. The published release was not replaced.')
        return revision


def verify_files(repo, files):
    approved = json.loads((repo/'config/v3/cloud_model.json').read_text())
    if set(files) - FILES:
        raise CloudError('Bundle contains an unapproved file. Code, credentials and curated context cannot be uploaded.')
    for name, key in [(MODEL, 'model_sha256'), (POLICY, 'policy_sha256')]:
        if name in files and digest(files[name]) != approved[key]:
            raise CloudError('Model or policy does not match the approved artifact. No model was loaded.')
    for name, checksum in approved.get('reference_sha256',{}).items():
        if name in files and digest(files[name]) != checksum:
            raise CloudError('Historical session/expiry reference does not match its reviewed version.')


def unpack(repo, data, target):
    if len(data) > LIMIT:
        raise CloudError('Bundle exceeds the upload limit.')
    try:
        with zipfile.ZipFile(io.BytesIO(data)) as z:
            entries = z.infolist()
            if len(entries) > len(FILES)+1 or len({e.filename for e in entries}) != len(entries):
                raise CloudError('Duplicate or excessive archive entries.')
            if sum(e.file_size for e in entries) > EXPANDED_LIMIT:
                raise CloudError('Expanded bundle is too large.')
            if set(z.namelist()) - (FILES | {'manifest.json'}):
                raise CloudError('Unapproved archive path.')
            manifest = json.loads(z.read('manifest.json'))
            files = {n: z.read(n) for n in z.namelist() if n != 'manifest.json'}
    except (zipfile.BadZipFile, KeyError, json.JSONDecodeError):
        raise CloudError('Use an ATLAS private setup bundle with its manifest.') from None
    if manifest.get('format') != 1 or manifest.get('files') != {n: digest(b) for n,b in files.items()}:
        raise CloudError('Bundle manifest verification failed.')
    verify_files(repo, files)
    # All validation precedes writes; never extract paths supplied by a ZIP API.
    for name, data in files.items():
        p = target/name; p.parent.mkdir(parents=True, exist_ok=True); p.write_bytes(data)
    restore_records(target)


def export_records(root):
    from atlas.v2store import db
    if (root/'data/atlas_v2.sqlite').exists():
        with db(root) as con:
            usage=con.execute("SELECT kind,id,created,payload FROM records WHERE kind IN ('ai_attempt','ai_rate22')").fetchall()
        (root/'data/v3/cloud_ai_usage.json').write_text(canonical(usage),encoding='utf-8')
    if not (root/'data/v3/cache.sqlite').exists():
        return
    store = Store(root)
    try:
        rows = [dict(r, kind=k) for k in sorted(KINDS) for r in store.records(k)]
    finally:
        store.db.close()
    (root/'data/v3/cloud_records.json').write_text(canonical(rows), encoding='utf-8')


def restore_records(root):
    from atlas.v2store import db
    usage=root/'data/v3/cloud_ai_usage.json'
    if usage.exists():
        rows=json.loads(usage.read_text(encoding='utf-8'))
        if any(len(r)!=4 or r[0] not in ('ai_attempt','ai_rate22') for r in rows):
            raise CloudError('Unexpected AI usage record.')
        with db(root) as con:con.executemany('INSERT OR IGNORE INTO records VALUES(?,?,?,?)',rows)
    path = root/'data/v3/cloud_records.json'
    if not path.exists():
        return
    rows = json.loads(path.read_text(encoding='utf-8'))
    for r in rows:
        if r['kind'] not in KINDS or digest(canonical([r['kind'],r['key'],r['payload']]).encode()) != r['id']:
            raise CloudError('Historical record checksum mismatch.')
    store = Store(root, 'curator')
    try:
        with store.db:
            store.db.executemany('INSERT OR IGNORE INTO records VALUES(?,?,?,?,?,0)',
                [(r['id'],r['kind'],r['key'],canonical(r['payload']),r['created_at']) for r in rows])
    finally:
        store.db.close()


def pack(repo, root):
    export_records(root)
    files = {n:(root/n).read_bytes() for n in sorted(FILES) if (root/n).is_file()}
    verify_files(repo, files)
    memory = io.BytesIO()
    with zipfile.ZipFile(memory, 'w', zipfile.ZIP_DEFLATED) as z:
        z.writestr('manifest.json', canonical({'format':1, 'files':{n:digest(b) for n,b in files.items()}}))
        for n,b in files.items():z.writestr(n,b)
    data = memory.getvalue()
    if len(data) > LIMIT:raise CloudError('Release is too large to publish.')
    return data


def scaffold(repo, target):
    # Reference rules and curated context always come from reviewed GitHub code.
    for name in ['config','docs','demo']:
        if (repo/name).exists():shutil.copytree(repo/name,target/name,dirs_exist_ok=True)
    if (repo/'v2_config.json').exists():shutil.copyfile(repo/'v2_config.json',target/'v2_config.json')


def materialize(repo, client, revision):
    release = client.release(revision)
    # Cache is private to the server. Code/reference changes invalidate it.
    reference = digest(b''.join(p.read_bytes() for folder in ['config','docs']
                               for p in sorted((repo/folder).rglob('*')) if p.is_file()))[:16]
    cache = Path(tempfile.gettempdir())/'atlas-v3-cloud'/digest(client.url.encode())[:16]/reference
    cache.mkdir(parents=True,exist_ok=True)
    target = cache/revision
    if (target/'.cloud_ready').exists():return target
    stage = Path(tempfile.mkdtemp(prefix='restore-',dir=cache))
    try:
        scaffold(repo,stage);unpack(repo,client.download(release),stage)
        (stage/'.cloud_ready').write_text(revision)
        try:stage.rename(target)
        except FileExistsError:pass  # Another reader restored this immutable revision.
        return target
    finally:
        if stage.exists():shutil.rmtree(stage)


def frozen_bundle(repo, root, reference):
    """Only this reviewed byte hash may reach joblib.load; never call fit()."""
    import joblib
    import pandas as pd
    import sklearn
    from .primary import policy
    p = root/MODEL
    if not p.exists():raise CloudError('Upload the approved private model bundle before forecasting.')
    approved = json.loads((repo/'config/v3/cloud_model.json').read_text())
    verify_files(repo, {MODEL:p.read_bytes()})
    if sklearn.__version__ != approved['sklearn_version']:
        raise CloudError('Model runtime version differs from the approved environment.')
    model = joblib.load(p)
    if model['policy_id'] != policy(repo)['policy_id']:
        raise CloudError('Model and approved feature policy differ.')
    if pd.Timestamp(model['refit_date']) > pd.Timestamp(reference) or pd.Timestamp(model['last_calibration_target']) >= pd.Timestamp(reference):
        raise CloudError('Model training cutoff is not earlier than the forecast reference.')
    return model
