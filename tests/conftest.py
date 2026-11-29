"""Keep V2 interface regression tests explicitly on the preserved V2 route."""
import pytest

@pytest.fixture(autouse=True)
def dashboard_version(request,monkeypatch):
    if request.path.name in {'test_v21.py','test_v22.py','test_v2_integrity.py'}:
        monkeypatch.setenv('ATLAS_LEGACY_V22','1')
    else:
        monkeypatch.delenv('ATLAS_LEGACY_V22',raising=False)
