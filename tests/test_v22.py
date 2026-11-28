"""V2.2 integration tests use synthetic AI responses, never claim a live AI run."""

import json
import math
import shutil
from pathlib import Path

import pandas as pd
import pytest
import requests

from atlas import reasoner22 as ai, hybrid22 as h
from atlas.settings import DEFAULTS
from atlas.storage import write_json, read_json
from atlas.v2store import records
from atlas.evidence22 import deduplicate

REFERENCE = {"information_cutoff": "2026-11-22T20:00:00Z", "horizon_sessions": 5}


def document(ident="eia", kind="eia_summary", component=None):
    return {
        "id": ident,
        "title": "Weekly crude evidence " + ident,
        "url": "https://www.eia.gov/" + ident,
        "kind": kind,
        "text": "Commercial inventories increased during the reporting week. Refinery activity also increased during the same period.",
        "published_at": "2026-11-18T15:30:00Z",
        "available_at": "2026-11-20T16:00:00Z",
        "component": component,
    }


def output(ids=None):
    return {
        "evidence_sufficient": True,
        "probability_higher_pct": 35,
        "explanation": "Higher stocks may weigh on prices, while stronger refinery activity could offset this effect.",
        "signals": [
            {"passage_id": i, "impact": "downward", "channel": "inventories"}
            for i in (ids or ["eia:0"])
        ],
        "counterarguments": ["The change may already be reflected in the market."],
        "invalidation": "Unexpected supply disruptions could reverse this interpretation.",
    }


def mock_transport(monkeypatch, respond):
    monkeypatch.setenv("GROQ_API_KEY", "synthetic-test-key-not-real")
    calls = []

    class Response:
        status_code = 200

        def __init__(self, result):
            self.result = result

        def json(self):
            return {
                "model": "test-model",
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"content": json.dumps(self.result)},
                    }
                ],
            }

    def post(*a, **kwargs):
        packet = json.loads(kwargs["json"]["messages"][1]["content"])
        calls.append(packet)
        return Response(respond(packet, len(calls)))

    monkeypatch.setattr(requests, "post", post)
    return calls


def test_source_text_is_attached_by_python_and_estimate_shrinks(tmp_path, monkeypatch):
    calls = mock_transport(monkeypatch, lambda *a: output())
    r = ai.assess(tmp_path, "fundamentals", [document()], REFERENCE, DEFAULTS)
    assert r["facts"][0]["quote"] in document()["text"]
    assert 0.35 < r["probability_higher"] < 0.5
    assert r["raw_probability_higher"] == 0.35
    assert r["method"] == "AI judgment"
    assert ai.assess(tmp_path, "fundamentals", [document()], REFERENCE, DEFAULTS) == r
    assert len(calls) == 1
    assert "synthetic-test-key-not-real" not in json.dumps(
        records(tmp_path, "ai_responses22")
    )


def test_one_repair_uses_only_surviving_evidence_and_discards_bad_probability(
    tmp_path, monkeypatch
):
    def respond(packet, count):
        return output(["eia:0", "invented:0"]) if count == 1 else output()

    calls = mock_transport(monkeypatch, respond)
    r = ai.assess(tmp_path, "fundamentals", [document()], REFERENCE, DEFAULTS)
    assert len(calls) == 2 and r["repair_used"]
    assert [x["passage_id"] for x in calls[1]["passages"]] == ["eia:0"]
    assert "probability_higher_pct" not in calls[1]
    assert len(r["facts"]) == 1 and r["validation_issues"]


def test_failed_repair_retains_supported_signals_but_not_overall_estimate(
    tmp_path, monkeypatch
):
    def respond(*a):
        result = output(["eia:0", "invented:0"])
        result["probability_higher_pct"] = 80
        result["explanation"] = (
            "An unsupported claim about 9999 barrels should not survive."
        )
        return result

    calls = mock_transport(monkeypatch, respond)
    r = ai.assess(tmp_path, "fundamentals", [document()], REFERENCE, DEFAULTS)
    assert len(calls) == 2 and r["method"] == "AI partial signals"
    assert r["probability_higher"] <= 0.5
    assert "9999" not in r["explanation"]
    assert len(r["facts"]) == 1


def test_all_invalid_never_becomes_neutral_or_forecast(tmp_path, monkeypatch):
    calls = mock_transport(monkeypatch, lambda *a: output(["invented:0"]))
    with pytest.raises(ValueError, match="validation/repair"):
        ai.assess(tmp_path, "macro_news", [document()], REFERENCE, DEFAULTS)
    assert len(calls) == 2
    r = h.rule_assessment("macro_news", [document()], "No supported signals")
    assert r["direction"] == "unavailable" and r["probability_higher"] is None


def test_one_call_budget_still_preserves_valid_partial_signals(tmp_path, monkeypatch):
    calls = mock_transport(monkeypatch, lambda *a: output(["eia:0", "invented:0"]))
    r = ai.assess(
        tmp_path,
        "fundamentals",
        [document()],
        REFERENCE,
        {**DEFAULTS, "max_ai_calls_per_day": 1},
    )
    assert len(calls) == 1 and r["method"] == "AI partial signals"
    assert "budget" in " ".join(r["validation_issues"])


def test_synthesis_cannot_silently_omit_a_usable_component(tmp_path, monkeypatch):
    calls = mock_transport(monkeypatch, lambda *a: output())
    components = {
        k: {"evidence_sufficient": True, "quality": {"weight": 0.5}}
        for k in ["market", "fundamentals"]
    }
    with pytest.raises(ValueError, match="omitted"):
        ai.assess(
            tmp_path,
            "synthesis",
            [
                document(component="fundamentals"),
                document("market", component="market"),
            ],
            REFERENCE,
            DEFAULTS,
            components,
        )
    assert len(calls) == 2


def test_dedup_removes_repeated_story_and_eia_news_overlap():
    first = document("news", "news_summary")
    second = {**first, "id": "duplicate", "url": first["url"] + "?track=1"}
    overlap = {
        **first,
        "id": "eia_news",
        "url": "https://oilprice.com/eia",
        "text": "EIA weekly petroleum inventory report says inventories increased.",
    }
    fund, news, checks = deduplicate([document()], [first, second, overlap])
    assert len(news) == 1 and len(checks) == 2
    assert fund[0]["event_group"].startswith("eia_")


def test_limited_publisher_summary_is_downweighted():
    d = {**document(), "kind": "news_summary", "url": "https://oilprice.com/story"}
    supplied = ai.passages([d])
    q = ai.quality(
        supplied, output()["signals"], REFERENCE["information_cutoff"], "macro_news"
    )
    assert q["weight"] < 0.5 and q["label"] == "Limited"


def test_binary_scoring_includes_unchanged_and_excludes_unavailable():
    assert h.direction_correct({"direction": "downward"}, 0) is True
    assert h.direction_correct({"direction": "upward"}, 0) is False
    assert h.direction_correct({"direction": "unavailable"}, 1) is None
    assert h.direction_correct({"direction": "no_clear_direction"}, -1) is None


def test_three_component_ai_synthesis_saved_baseline_and_popup_ui(
    tmp_path, monkeypatch
):
    from streamlit.testing.v1 import AppTest

    root = Path(__file__).resolve().parents[1]
    for file in ["app.py", "config.json"]:
        shutil.copy(root / file, tmp_path / file)
    path = tmp_path / "data/processed/prices.parquet"
    path.parent.mkdir(parents=True)
    idx = pd.to_datetime(["2026-11-19", "2026-11-20"])
    pd.DataFrame(
        {
            "open": [80.0, 81.0],
            "high": [82.0, 82.0],
            "low": [79.0, 80.0],
            "close": [81.0, 81.0],
            "volume": [10.0, 20.0],
        },
        index=idx,
    ).to_parquet(path)
    monkeypatch.setattr(
        h,
        "utc_now",
        lambda: pd.Timestamp(REFERENCE["information_cutoff"]).to_pydatetime(),
    )
    monkeypatch.setattr(
        h,
        "market_assessment",
        lambda *a: (
            idx[-1],
            {
                "model_id": "synthetic",
                "method": "Statistical market model",
                "status": "assessed",
                "direction": "upward",
                "evidence_sufficient": True,
                "probability_higher": 0.6,
                "quality": {
                    "label": "Limited",
                    "weight": 0.5,
                    "reasons": ["Test only"],
                },
                "explanation": "Synthetic test model output, not measured performance.",
                "inputs": {"change_1": 1.0},
            },
        ),
    )

    def respond(packet, count):
        selected, seen = [], set()
        for p in packet["passages"]:
            role = p.get("component") or "component"
            if role not in seen:
                selected.append(p["passage_id"])
                seen.add(role)
        return output(selected)

    calls = mock_transport(monkeypatch, respond)
    evidence = {
        "fundamentals": [document()],
        "macro_news": [document("news", "news_summary")],
        "checks": [],
    }
    first = h.generate(tmp_path, evidence)
    assert (
        first["combined"]["method"] == "AI synthesis"
        and first["combined"]["coverage"] == 3
    )
    assert {f["component"] for f in first["combined"]["facts"]} == {
        "market",
        "fundamentals",
        "macro_news",
    }
    assert "baseline_combined" in first and "weighted_combined" in first
    assert h.generate(tmp_path, evidence) == first and len(calls) == 3
    assert len(records(tmp_path, "outlooks22")) == 1
    app = AppTest.from_file(str(tmp_path / "app.py"), default_timeout=30).run()
    assert not app.exception
    app.radio[0].set_value("Three-component outlook").run()
    assert not app.exception
    assert "Developer workspace" not in app.radio[0].options
    next(
        b for b in app.button if b.label == "Explain the combined outlook"
    ).click().run()
    assert not app.exception and len(app.expander) == 0
    # New page render closes the modal; component explanation remains available.
    app.run()
    next(b for b in app.button if b.key == "detail_market").click().run()
    assert not app.exception


def test_actual_market_contributions_reconstruct_probability():
    root = Path(__file__).resolve().parents[1]
    if not (root / "artifacts/active_model.json").exists():
        pytest.skip(
            "Local fitted model required; package deliberately excludes binary model files"
        )
    prices = pd.read_parquet(root / "data/processed/prices.parquet")
    _, result = h.market_assessment(root, prices)
    logit = result["intercept"] + sum(
        x["log_odds_contribution"] for x in result["contributions"]
    )
    assert abs(1 / (1 + math.exp(-logit)) - result["probability_higher"]) < 1e-12


def test_outcome_scoring_records_both_baselines_and_probability_errors(tmp_path):
    from atlas.v2store import save

    shutil.copy(
        Path(__file__).resolve().parents[1] / "config.json", tmp_path / "config.json"
    )
    path = tmp_path / "data/processed/prices.parquet"
    path.parent.mkdir(parents=True)
    idx = pd.bdate_range("2026-11-16", periods=6)
    pd.DataFrame({"close": [80.0] * 6}, index=idx).to_parquet(path)
    c = {
        "direction": "downward",
        "probability_higher": 0.45,
        "evidence_sufficient": True,
    }
    save(
        tmp_path,
        "outlooks22",
        {
            "forecast_id": "test",
            "reference_session": str(idx[0].date()),
            "outcome_session": str(idx[-1].date()),
            "reference_price": 80.0,
            "components": {"fundamentals": c},
            "combined": c,
            "baseline_combined": c,
            "weighted_combined": c,
        },
    )
    outcomes = h.score(tmp_path)
    assert outcomes[0]["baseline_correct"] and outcomes[0]["combined_correct"]
    assert outcomes[0]["actual_higher"] == 0
    assert outcomes[0]["probability_brier"]["combined"] == pytest.approx(0.45**2)


def test_source_pack_is_bounded_and_keeps_each_source():
    docs = [
        {
            **document(str(i)),
            "text": ("An oil market observation about supply and demand. " * 150),
        }
        for i in range(10)
    ]
    packed = ai.passages(docs)
    assert {p["source_id"] for p in packed} == {d["id"] for d in docs}
    assert sum(len(p["text"]) for p in packed) <= 12000


def test_different_fred_query_series_are_not_duplicates():
    a = {
        **document("dollar", "macro_table"),
        "url": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DTWEXBGS",
        "text": "Broad dollar index changed from the previous observation.",
    }
    b = {
        **document("yield", "macro_table"),
        "url": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS2",
        "text": "Two-year yield changed from the previous observation.",
    }
    _, kept, checks = deduplicate([], [a, b])
    assert len(kept) == 2 and not checks


def test_migration_copies_private_settings_without_printing_or_overwriting(tmp_path):
    import subprocess, sys

    source, dest = tmp_path / "old project", tmp_path / "new project"
    source.mkdir()
    (dest / "scripts").mkdir(parents=True)
    (source / "app.py").write_text("# old app")
    (source / ".env").write_text("GROQ_API_KEY=synthetic-migration-secret")
    (source / "data").mkdir()
    (source / "data/example.txt").write_text("keep me")
    write_json(
        source / "v2_config.json",
        {"version": "0.2.1", "ai_provider": "openrouter", "hidden_key": "never copy"},
    )
    write_json(dest / "v2_config.json", DEFAULTS)
    script = dest / "scripts/migrate_v2.py"
    shutil.copy(Path(__file__).resolve().parents[1] / "scripts/migrate_v2.py", script)
    result = subprocess.run(
        [sys.executable, str(script), "--from", str(source)],
        capture_output=True,
        text=True,
    )
    assert (
        result.returncode == 0
        and "synthetic-migration-secret" not in result.stdout + result.stderr
    )
    assert (dest / ".env").read_bytes() == (source / ".env").read_bytes()
    assert read_json(dest / "v2_config.json")["version"] == "0.2.2"
    assert read_json(dest / "v2_config.json")["ai_provider"] == "openrouter"
    assert "hidden_key" not in read_json(dest / "v2_config.json")
    again = subprocess.run(
        [sys.executable, str(script), "--from", str(source)],
        capture_output=True,
        text=True,
    )
    assert (
        again.returncode != 0 and (source / "data/example.txt").read_text() == "keep me"
    )


def test_optional_finz_empty_response_does_not_crash_update(tmp_path, monkeypatch):
    from atlas.finz import collect_finz

    monkeypatch.setenv("FINZDATA_API_KEY", "synthetic-finz-secret")

    class Response:
        status_code = 200

        def json(self):
            return {"data": None}

    monkeypatch.setattr(requests, "get", lambda *a, **kw: Response())
    result = collect_finz(tmp_path)
    assert result["status"] == "failed"
    assert "synthetic-finz-secret" not in json.dumps(records(tmp_path, "source_checks"))


def test_provider_rate_headers_pause_next_call_with_a_bound(tmp_path, monkeypatch):
    now = pd.Timestamp("2026-11-22T20:00:00Z").to_pydatetime()
    monkeypatch.setattr(ai, "utc_now", lambda: now)
    waited = []
    monkeypatch.setattr(ai.time, "sleep", waited.append)
    ai.capture_rate(
        tmp_path,
        "groq",
        "model",
        {"x-ratelimit-remaining-tokens": "10", "x-ratelimit-reset-tokens": "7.5s"},
    )
    ai.pace_request(tmp_path, "groq", "model", 4000)
    assert waited == [7.5]
    ai.capture_rate(
        tmp_path,
        "groq",
        "different-model",
        {"x-ratelimit-remaining-tokens": "0", "x-ratelimit-reset-tokens": "2m"},
    )
    with pytest.raises(ValueError, match="retry later"):
        ai.pace_request(tmp_path, "groq", "different-model", 4000)


def test_compact_api_packet_preserves_exact_passages_and_source_metadata():
    packet = {"passages": ai.passages([document()]), "role": "fundamentals"}
    small = ai.compact_packet(packet)
    assert [p["text"] for p in small["passages"]] == [
        p["text"] for p in packet["passages"]
    ]
    assert len(small["sources"]) == 1
    assert small["sources"][0]["url"] == document()["url"]
