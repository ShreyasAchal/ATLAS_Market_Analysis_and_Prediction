import json
from pathlib import Path

import pytest
import requests

from atlas.http import Fetcher
from atlas.storage import digest, read_json, write_json


def test_failed_download_uses_explicit_fallback_and_preserves_raw(
    tmp_path, monkeypatch
):
    raw = tmp_path / "data/raw/test/data.bin"
    raw.parent.mkdir(parents=True)
    raw.write_bytes(b"original")
    meta = {
        "url": "https://example.test/data",
        "retrieved_at": "2020-01-01T00:00:00+00:00",
        "sha256": digest(b"original"),
        "raw_path": "data/raw/test/data.bin",
    }
    write_json(tmp_path / "data/cache/test.json", meta)

    def fail(*args, **kwargs):
        raise requests.ConnectionError("synthetic test outage")

    monkeypatch.setattr(requests, "get", fail)
    monkeypatch.setattr("atlas.http.time.sleep", lambda _: None)
    body, status = Fetcher(tmp_path, force=True).get("test", meta["url"])
    assert body == b"original" and status["fetch_mode"] == "cache_after_error"
    assert "synthetic test outage" in status["error"]
    assert raw.read_bytes() == b"original"
    raw.write_bytes(b"corrupt")
    with pytest.raises(RuntimeError):
        Fetcher(tmp_path, offline=True).get("test", meta["url"])


def test_dashboard_executes_without_app_errors():
    from streamlit.testing.v1 import AppTest

    root = Path(__file__).resolve().parents[1]
    app = AppTest.from_file(str(root / "app.py"), default_timeout=30).run()
    assert not app.exception
    if (root / "data/processed/prices.parquet").exists():
        assert "Latest completed close" in [m.label for m in app.metric]
        app.multiselect[0].set_value(["Mean close"]).run()
        assert not app.exception
