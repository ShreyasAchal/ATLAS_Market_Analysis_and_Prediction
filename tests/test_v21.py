import json, copy
from pathlib import Path
import pandas as pd
import pytest
import requests
from atlas.reasoner import validate, numbers, assess
from atlas.hybrid21 import aggregate, rule_assessment, generate
from atlas.settings import DEFAULTS
from atlas.storage import write_json
from atlas.v2store import records


def document():
    return {
        "id": "src1",
        "title": "Weekly oil report",
        "url": "https://www.eia.gov/test",
        "published_at": "2026-11-18T15:30:00Z",
        "available_at": "2026-11-20T15:30:00Z",
        "kind": "eia_summary",
        "text": "Commercial stocks declined by 1,000.00 barrels in the reporting period.",
    }


def output():
    return {
        "direction": "upward",
        "evidence_sufficient": True,
        "explanation": "Lower inventories may support prices, but the change may already be reflected in the market.",
        "facts": [
            {
                "source_id": "src1",
                "claim": "Stocks declined by 1000 barrels.",
                "quote": document()["text"],
            }
        ],
        "counterarguments": ["Production or demand may offset the inventory effect."],
        "invalidation": "A production increase or weaker demand would weaken this interpretation.",
    }


def test_numeric_normalization_preserves_magnitude_and_sign():
    assert numbers("1,000.00") == numbers("1000")
    assert numbers("-1000") != numbers("1000")
    assert validate(output(), [document()])["direction"] == "upward"
    r = output()
    r["facts"][0]["claim"] = "Stocks declined by 10000 barrels."
    with pytest.raises(ValueError, match="Unsupported numerical"):
        validate(r, [document()])


def test_empty_and_unsupported_judgments_are_not_successful_directional_predictions():
    r = output()
    r["facts"] = []
    with pytest.raises(ValueError):
        validate(r, [document()])
    r["evidence_sufficient"] = False
    with pytest.raises(ValueError):
        validate(r, [document()])
    r["direction"] = "no_clear_direction"
    assert not validate(r, [document()])["evidence_sufficient"]
    r = output()
    r["facts"][0]["source_id"] = "invented"
    with pytest.raises(ValueError):
        validate(r, [document()])


def test_equal_votes_are_not_probabilities_and_missing_is_not_neutral():
    components = {
        k: {"direction": v, "evidence_sufficient": True}
        for k, v in [
            ("market", "upward"),
            ("fundamentals", "downward"),
            ("macro_news", "no_clear_direction"),
        ]
    }
    r = aggregate(components)
    assert r["score"] == 0 and r["coverage"] == 3
    assert "probability" not in r
    components["macro_news"]["evidence_sufficient"] = False
    r = aggregate(components)
    assert r["coverage"] == 2 and r["weights"] == {"market": 0.5, "fundamentals": 0.5}


def test_ai_rejections_retain_diagnostics_without_credentials(tmp_path, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-secret-key")
    bad = output()
    bad["facts"][0]["claim"] = "Inventories changed by 4000 barrels."

    class R:
        status_code = 200

        def json(self):
            return {
                "choices": [
                    {"finish_reason": "stop", "message": {"content": json.dumps(bad)}}
                ]
            }

    monkeypatch.setattr(requests, "post", lambda *a, **k: R())
    with pytest.raises(ValueError):
        assess(tmp_path, "fundamentals", [document()], {}, DEFAULTS)
    failures = records(tmp_path, "ai_failures21")
    assert len(failures) == 1
    assert "4000" in failures[0][
        "response_text"
    ] and "test-secret-key" not in json.dumps(failures)
    assert not records(tmp_path, "judgments21")


def test_ai_budget_cache_and_role_separation(tmp_path, monkeypatch):
    monkeypatch.setenv("GROQ_API_KEY", "test-key")
    calls = []

    class R:
        status_code = 200

        def json(self):
            return {
                "model": "openai/gpt-oss-120b",
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"content": json.dumps(output())},
                    }
                ],
            }

    def post(*a, **k):
        calls.append(k)
        return R()

    monkeypatch.setattr(requests, "post", post)
    config = {**DEFAULTS, "max_ai_calls_per_day": 1}
    first = assess(tmp_path, "fundamentals", [document()], {}, config)
    assert (
        assess(tmp_path, "fundamentals", [document()], {}, config) == first
        and len(calls) == 1
    )
    with pytest.raises(ValueError, match="budget"):
        assess(tmp_path, "macro_news", [document()], {}, config)


def test_rules_are_explicit_and_never_claim_ai_use():
    d = {
        **document(),
        "rows": [
            {"value": 410, "previous_value": 415},
            {"value": 14, "previous_value": 14},
        ],
    }
    r = rule_assessment("fundamentals", [d], "No key")
    assert (
        r["method"] == "Rule-based fallback"
        and r["direction"] == "upward"
        and r["ai_issue"] == "No key"
    )
    assert not rule_assessment("fundamentals", [], "No data")["evidence_sufficient"]


def test_new_fetches_not_discarded_as_future(tmp_path, monkeypatch):
    # Regression: collection cutoff must be taken after network responses arrive.
    import atlas.evidence21 as e
    from datetime import datetime, timezone, timedelta

    start = datetime(2026, 11, 22, 12, tzinfo=timezone.utc)
    times = iter([start, start + timedelta(minutes=1)])
    monkeypatch.setattr(e, "utc_now", lambda: next(times))

    class Fetch:
        def __init__(self, *a, **k):
            pass

        def get(self, key, url):
            if key == "eia_weekly_index":
                return (
                    b'<a href="/petroleum/supply/weekly/archive/2026/2026_11_18/x.php">November 18, 2026</a>',
                    {"retrieved_at": start.isoformat(), "fetch_mode": "network"},
                )
            if key.startswith("eia_issue"):
                return b'<a href="download/summary.txt">Summary</a>', {
                    "retrieved_at": start.isoformat(),
                    "fetch_mode": "network",
                }
            if key.startswith("eia_archive"):
                return (
                    b"Official petroleum report: commercial crude stocks declined.",
                    {
                        "retrieved_at": (start + timedelta(seconds=10)).isoformat(),
                        "fetch_mode": "network",
                    },
                )
            raise RuntimeError("Test unavailable source")

    monkeypatch.setattr(e, "Fetcher", Fetch)
    result = e.collect_evidence(tmp_path)
    assert len(result["fundamentals"]) == 1


def test_all_three_outputs_and_dialogs_use_same_saved_run(tmp_path, monkeypatch):
    import shutil
    import atlas.hybrid21 as h
    from atlas.storage import read_json
    from streamlit.testing.v1 import AppTest

    root = Path(__file__).resolve().parents[1]
    shutil.copy(root / "config.json", tmp_path / "config.json")
    shutil.copy(root / "app.py", tmp_path / "app.py")
    path = tmp_path / "data/processed/prices.parquet"
    path.parent.mkdir(parents=True)
    idx = pd.to_datetime(["2026-11-19", "2026-11-20"])
    pd.DataFrame(
        {
            "close": [80.0, 81.0],
            "open": [79.0, 80.0],
            "high": [82.0, 82.0],
            "low": [78.0, 79.0],
            "volume": [10.0, 20.0],
        },
        index=idx,
    ).to_parquet(path)
    monkeypatch.setattr(
        h, "utc_now", lambda: pd.Timestamp("2026-11-22T20:00:00Z").to_pydatetime()
    )
    monkeypatch.setattr(
        h,
        "market_assessment",
        lambda *a: (
            idx[-1],
            {
                "model_id": "test",
                "direction": "upward",
                "evidence_sufficient": True,
                "method": "Statistical market model",
                "status": "assessed",
                "probability_higher": 0.6,
                "explanation": "Synthetic test forecast only.",
            },
        ),
    )
    d = {**document(), "rows": [{"value": 410, "previous_value": 415}]}
    macro = {
        **document(),
        "id": "macro1",
        "kind": "macro_table",
        "series": "fred_dollar",
        "change": -1,
    }
    evidence = {"fundamentals": [d], "macro_news": [macro]}
    first = generate(tmp_path, evidence, use_ai=False)
    second = generate(tmp_path, evidence, use_ai=False)
    assert first == second and len(records(tmp_path, "outlooks21")) == 1
    assert first["combined"]["coverage"] == 3
    assert "probability_higher" not in first["combined"]
    # Current UI can render the retained legacy snapshot through its current pointer.
    write_json(tmp_path / "reports/latest22.json", first)
    app = AppTest.from_file(str(tmp_path / "app.py"), default_timeout=30).run()
    app.radio[0].set_value("Three-component outlook").run()
    assert not app.exception
    next(b for b in app.button if b.key == "detail_fundamentals").click().run()
    assert not app.exception
    assert len(app.expander) == 0
    assert "Developer workspace" not in app.radio[0].options
