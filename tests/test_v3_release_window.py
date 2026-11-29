import pandas as pd
import pytest
from atlas.v3 import fundamentals as f

@pytest.mark.parametrize('now,current',[
 ('2026-11-25T15:29:59Z',False),('2026-11-25T15:30:00Z',True),
 ('2026-11-30T00:00:00Z',True),('2026-12-02T15:30:00Z',False)])
def test_release_window(monkeypatch,now,current):
    monkeypatch.setattr(f,'comparisons',lambda *a,**k:{})
    r=f.assess(pd.DataFrame(),'2026-11-20','2026-11-25T15:30:00Z','2026-12-02T15:30:00Z',as_of=now)
    assert r['historical_only'] is (not current)

def test_naive_window_is_not_verified(monkeypatch):
    monkeypatch.setattr(f,'comparisons',lambda *a,**k:{})
    r=f.assess(pd.DataFrame(),'2026-11-20','2026-11-25','2026-12-02',as_of='2026-11-30T00:00:00Z')
    assert r['historical_only']
