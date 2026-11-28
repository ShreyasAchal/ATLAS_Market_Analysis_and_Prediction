import json
from pathlib import Path

import numpy as np
import pandas as pd
import pytest

from atlas.calendar import cutoffs, sessions
from atlas.context import asof_join, parse_eia_table, parse_feed
from atlas.forecast import combine
from atlas.market import FEATURES, features, parse_yahoo
from atlas.model import make_model, nonoverlapping, split_chronologically
from atlas.storage import config

ROOT = Path(__file__).resolve().parents[1]


def sample_prices(n=600):
    idx = sessions("2020-01-01", "2024-01-01")[:n]
    rng = np.random.default_rng(41)
    p = 60 + np.cumsum(rng.normal(0, 1, len(idx)))
    return pd.DataFrame(
        {
            "open": p,
            "high": p + 1,
            "low": p - 1,
            "close": p,
            "volume": 1000 + np.arange(len(idx)),
        },
        index=idx,
    )


def test_five_session_target_includes_unchanged_and_keeps_unknown_labels():
    p = sample_prices(40)
    p.iloc[15, p.columns.get_loc("close")] = p.iloc[10].close
    f = features(p)
    assert f.iloc[10].target == 0
    assert f.iloc[10].target_session == p.index[15]
    assert f.tail(5).target.isna().all()
    p.iloc[12, p.columns.get_loc("close")] = np.nan
    f = features(p)
    assert pd.isna(
        f.iloc[10].target
    )  # Do not skip missing sessions and shift to another date.
    assert f.iloc[10].target_session == p.index[15]


def test_future_changes_do_not_change_past_features():
    p = sample_prices(100)
    original = features(p)
    p.loc[p.index[70] :, ["open", "high", "low", "close", "volume"]] *= 10
    changed = features(p)
    pd.testing.assert_frame_equal(
        original.loc[: p.index[69], FEATURES], changed.loc[: p.index[69], FEATURES]
    )


def test_zero_and_negative_prices_do_not_create_invalid_log_returns():
    p = sample_prices(60)
    p.loc[p.index[30], "close"] = 0
    p.loc[p.index[31], "close"] = -37.63
    f = features(p)
    assert f.iloc[31].change_1 == -37.63
    assert np.isfinite(f.loc[p.index[31], FEATURES[:-1]].astype(float)).all()


def test_purging_and_nonoverlap_are_date_based():
    train, val, test = split_chronologically(features(sample_prices()), config(ROOT))
    assert train.target_session.max() < val.index.min()
    assert val.target_session.max() < test.index.min()
    non = nonoverlapping(test)
    assert all(
        non.index[i] >= non.iloc[i - 1].target_session for i in range(1, len(non))
    )


def test_preprocessing_fits_only_training_values():
    X = pd.DataFrame({"x": [1.0, 2.0, 3.0, 4.0], "volume": [1.0, np.nan, 3.0, 4.0]})
    m = make_model(1, 42).fit(X, [0, 1, 0, 1])
    median_before = m.named_steps["imputer"].statistics_.copy()
    mean_before = m.named_steps["scale"].mean_.copy()
    m.predict_proba(pd.DataFrame({"x": [1e9], "volume": [np.nan]}))
    np.testing.assert_array_equal(median_before, m.named_steps["imputer"].statistics_)
    np.testing.assert_array_equal(mean_before, m.named_steps["scale"].mean_)


def test_release_join_excludes_future_information():
    forecasts = pd.DataFrame(
        {"cutoff_utc": ["2026-10-28T14:29:00Z", "2026-10-28T14:31:00Z"]}
    )
    releases = pd.DataFrame(
        {
            "available_at": ["2026-10-21T14:30:00Z", "2026-10-28T14:30:00Z"],
            "value": [400, 410],
        }
    )
    assert asof_join(forecasts, releases).value.tolist() == [400, 410]
    with pytest.raises(ValueError):
        asof_join(
            forecasts,
            pd.DataFrame({"observation_date": ["2026-10-23"], "value": [410]}),
        )


def test_cutoff_handles_daylight_saving_without_one_hour_drift():
    c = cutoffs(pd.to_datetime(["2026-03-06", "2026-03-09"]))
    assert c[0].hour == 4 and c[1].hour == 3
    assert c[0].minute == c[1].minute == 59


def test_yahoo_filters_current_date_and_quarantines_bad_bars():
    idx = pd.to_datetime(["2026-10-26", "2026-10-27", "2026-10-28"]).tz_localize(
        "America/New_York"
    )
    payload = {
        "chart": {
            "result": [
                {
                    "meta": {"symbol": "CL=F"},
                    "timestamp": [int(x.timestamp()) for x in idx],
                    "indicators": {
                        "quote": [
                            {
                                "open": [60, 61, 62],
                                "high": [61, 60, 63],
                                "low": [59, 60, 61],
                                "close": [60, 61, 62],
                                "volume": [100, 100, 100],
                            }
                        ]
                    },
                }
            ],
            "error": None,
        }
    }
    p, report = parse_yahoo(
        json.dumps(payload).encode(), pd.Timestamp("2026-10-28T20:00:00Z"), config(ROOT)
    )
    assert report["excluded_incomplete_dates"] == ["2026-10-28"]
    assert report["quarantined_ohlcv_dates"] == ["2026-10-27"]
    assert pd.isna(p.loc["2026-10-27", "close"])


def test_aggregation_refuses_mismatched_horizons_and_invalid_weights():
    shared = dict(
        reference_session="2026-10-01",
        outcome_session="2026-10-08",
        cutoff_utc="2026-10-02T03:59:59Z",
        horizon_sessions=5,
        price_definition="test",
    )
    a, b = dict(shared, probability_higher=0.8), dict(shared, probability_higher=0.2)
    probability, contributions = combine({"a": a, "b": b}, {"a": 0.25, "b": 0.75})
    assert probability == pytest.approx(0.35)
    assert contributions["a"] == pytest.approx(0.2)
    with pytest.raises(ValueError):
        combine({"a": a, "b": b}, {"a": 0.5, "b": 0.6})
    b["horizon_sessions"] = 1
    with pytest.raises(ValueError):
        combine({"a": a, "b": b}, {"a": 0.5, "b": 0.5})


def test_eia_windows_encoded_footnotes_and_feed_deduplication():
    csv = '"STUB_1","10/23/26","10/16/26"\n"Commercial (Excluding SPR)","410.625","412.517"\n"Crude Oil Supply ","(1)     Domestic Production","13,992","13,269"\n"Notes – revised",0,0'
    table = parse_eia_table(csv.encode("cp1252"))
    assert table[0]["unit"] == "million barrels"
    assert table[1]["unit"] == "thousand barrels/day"
    assert table[1]["value"] == 13992
    item = "<item><title>Release</title><link>https://www.eia.gov/x</link><pubDate>Thu, 22 Oct 2026 09:00:00 EST</pubDate></item>"
    rows = parse_feed(
        ("<rss><channel>" + item + item + "</channel></rss>").encode(),
        "eia_rss",
        "2026-10-29T00:00:00Z",
    )
    assert len(rows) == 1
    assert rows[0]["timestamp_status"] == "needs_timezone_review"
