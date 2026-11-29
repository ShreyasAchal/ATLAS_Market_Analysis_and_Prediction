"""Append-only content-addressed cache and optional Postgres sync.

Weekly processes must use their own restricted database login, granted only
atlas_v3_worker. Never share the curator's DSN with the weekly process.
"""
import hashlib
import json
import os
import sqlite3
from datetime import datetime, timezone

KINDS = {'observation','source','baseline','fundamentals','news_weekly','news_article','context','forecast','outcome','configuration','model','diagnostic'}
WORKER = {'news_weekly','news_article','diagnostic'}

def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False, ensure_ascii=False)

class Store:
    def __init__(self, root, role='reader'):
        if role not in ('reader','worker','curator'): raise ValueError('Unknown role')
        self.role = role
        path = root/'data/v3/cache.sqlite'; path.parent.mkdir(parents=True,exist_ok=True)
        self.db = sqlite3.connect(path)
        self.db.execute('CREATE TABLE IF NOT EXISTS records(id TEXT PRIMARY KEY,kind TEXT,logical_key TEXT,payload TEXT,created_at TEXT,synced INTEGER DEFAULT 0)')
        self.db.commit()

    def append(self, kind, key, payload):
        if kind not in KINDS: raise ValueError('Unknown record kind')
        if self.role == 'reader' or (self.role == 'worker' and kind not in WORKER): raise PermissionError('Role cannot write this record')
        raw=canonical(payload)
        rid=hashlib.sha256(canonical([kind,key,payload]).encode()).hexdigest()
        with self.db:
            self.db.execute('INSERT OR IGNORE INTO records(id,kind,logical_key,payload,created_at) VALUES(?,?,?,?,?)',(rid,kind,key,raw,datetime.now(timezone.utc).isoformat()))
        return rid

    def records(self, kind):
        return [dict(id=r[0],key=r[1],payload=json.loads(r[2]),created_at=r[3]) for r in self.db.execute('SELECT id,logical_key,payload,created_at FROM records WHERE kind=? ORDER BY created_at,id',(kind,))]

    def sync(self):
        import psycopg
        dsn=os.getenv('ATLAS_V3_'+self.role.upper()+'_DATABASE_URL')
        if not dsn: return {'status':'local_only','reason':'Restricted database connection not configured'}
        count=0; sent=[]
        # Database permissions, not an LLM or client flag, enforce write scope.
        with psycopg.connect(dsn, connect_timeout=10) as con:
            con.execute('SET ROLE atlas_v3_'+self.role)
            for rid,kind,key,raw,created in self.db.execute('SELECT id,kind,logical_key,payload,created_at FROM records WHERE synced=0').fetchall():
                if self.role=='reader' or (self.role=='worker' and kind not in WORKER): continue
                con.execute('INSERT INTO atlas_v3.records(id,kind,logical_key,payload,created_at) VALUES(%s,%s,%s,%s::jsonb,%s) ON CONFLICT(id) DO NOTHING',(rid,kind,key,raw,created))
                count+=1; sent.append((rid,))
            con.commit()
            # Mark only after successful commit; retry is idempotent.
            with self.db:
                self.db.executemany('UPDATE records SET synced=1 WHERE id=?',sent)
        return {'status':'synced','records':count}

    def restore(self):
        import psycopg
        dsn=os.getenv('ATLAS_V3_'+self.role.upper()+'_DATABASE_URL')
        if not dsn: raise ValueError('Database connection not configured')
        with psycopg.connect(dsn,connect_timeout=10) as con:
            con.execute('SET ROLE atlas_v3_'+self.role)
            rows=con.execute('SELECT id,kind,logical_key,payload,created_at FROM atlas_v3.records').fetchall()
        with self.db:
            for rid,kind,key,payload,created in rows:
                if hashlib.sha256(canonical([kind,key,payload]).encode()).hexdigest()!=rid: raise ValueError('Record checksum mismatch')
                self.db.execute('INSERT OR IGNORE INTO records VALUES(?,?,?,?,?,1)',(rid,kind,key,canonical(payload),created.isoformat()))
        return len(rows)
