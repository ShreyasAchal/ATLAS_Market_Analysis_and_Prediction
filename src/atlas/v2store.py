"""Local, immutable research records. Credentials never enter snapshots."""

import json
import sqlite3
from contextlib import contextmanager
from .storage import digest, utc_now


@contextmanager
def db(root):
    path = root / "data" / "atlas_v2.sqlite"
    path.parent.mkdir(parents=True, exist_ok=True)
    con = sqlite3.connect(path, timeout=20)
    con.execute("PRAGMA journal_mode=WAL")
    con.execute(
        "CREATE TABLE IF NOT EXISTS records (kind TEXT, id TEXT, created TEXT, payload TEXT, PRIMARY KEY(kind,id))"
    )
    try:
        yield con
        con.commit()
    finally:
        con.close()


def save(root, kind, payload, key=None):
    raw = json.dumps(payload, sort_keys=True, allow_nan=False, default=str)
    key = key or digest(raw.encode())
    with db(root) as con:
        con.execute(
            "INSERT OR IGNORE INTO records VALUES (?,?,?,?)",
            (kind, key, utc_now().isoformat(), raw),
        )
        return json.loads(
            con.execute(
                "SELECT payload FROM records WHERE kind=? AND id=?", (kind, key)
            ).fetchone()[0]
        )


def records(root, kind):
    with db(root) as con:
        return [
            json.loads(x[0])
            for x in con.execute(
                "SELECT payload FROM records WHERE kind=? ORDER BY created,id", (kind,)
            )
        ]
