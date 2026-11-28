import copy
import json
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import pytest
import requests

from atlas.ai import extract, validate_extraction
from atlas.calendar import cutoffs, sessions
from atlas.experiment import extended_features
from atlas.factors import factor_frame, import_releases, train_factor, predict_factor
from atlas.finz import collect_finz, validate_bars
from atlas.settings import DEFAULTS, hash_password, settings, verify_password
from atlas.storage import config, read_json, write_json
from atlas.v2store import records, save

ROOT = Path(__file__).resolve().parents[1]


@pytest.fixture
def project(tmp_path):
    shutil.copyfile(ROOT / "config.json", tmp_path / "config.json")
    return tmp_path


def prices(n=600):
    index = sessions("2020-01-01", "2024-01-01")[:n]
    p = 60 + np.random.default_rng(41).normal(size=n).cumsum()
    return pd.DataFrame(
        dict(
            open=p,
            high=p + 1,
            low=p - 1,
            close=p,
            volume=1000 + np.arange(n),
            cutoff_utc=cutoffs(index),
        ),
        index=index,
    )


def document():
    return {
        "id": "document-one",
        "url": "https://www.eia.gov/test",
        "available_at": "2026-11-18T15:30:00+00:00",
        "text": "Commercial inventories decreased by 2.5 million barrels this week.",
    }


def output():
    return {
        "relevant": True,
        "events": [
            {
                "category": "inventory",
                "fact": "Inventories decreased by 2.5 million barrels.",
                "evidence_quote": document()["text"],
                "implication": "bullish",
                "explanation": "Lower inventories may indicate tighter supply; expectations matter.",
                "uncertainty": "The release alone does not determine price direction.",
            }
        ],
    }


def response(payload, status=200):
    class Response:
        status_code = status
        content = json.dumps(payload).encode()

        def json(self):
            return payload

    return Response()


def test_ai_rejects_invented_quotes_numbers_and_extra_probabilities():
    assert validate_extraction(output(), document()["text"])["relevant"]
    invalid = output()
    invalid["events"][0]["fact"] = "Inventories decreased by 9.5 million barrels."
    with pytest.raises(ValueError, match="Numeric"):
        validate_extraction(invalid, document()["text"])
    invalid = output()
    invalid["events"][0][
        "evidence_quote"
    ] = "This sentence is absent from the document."
    with pytest.raises(ValueError, match="quotation"):
        validate_extraction(invalid, document()["text"])
    invalid = output()
    invalid["probability"] = 0.8
    with pytest.raises(ValueError):
        validate_extraction(invalid, document()["text"])


def test_ai_cache_preserves_document_provenance_and_enforces_shared_budget(
    project, monkeypatch
):
    monkeypatch.setenv("GROQ_API_KEY", "test-secret-never-persist")
    calls = []

    def post(*args, **kwargs):
        calls.append(kwargs)
        return response(
            {
                "model": "openai/gpt-oss-120b",
                "choices": [
                    {
                        "finish_reason": "stop",
                        "message": {"content": json.dumps(output())},
                    }
                ],
            }
        )

    monkeypatch.setattr(requests, "post", post)
    c = {**DEFAULTS, "max_ai_calls_per_day": 1}
    a = extract(project, document(), c)
    b = extract(project, document(), c)
    assert a == b and len(calls) == 1
    assert a["human_reviewed"] is False and "probability" not in a
    changed = {**document(), "id": "document-two"}
    with pytest.raises(ValueError, match="budget"):
        extract(project, changed, c)
    assert "test-secret-never-persist" not in json.dumps(
        records(project, "extractions") + records(project, "ai_attempt")
    )
    assert calls[0]["json"]["response_format"]["json_schema"]["strict"]


def test_ai_refuses_paid_routes_truncation_and_leaking_provider_error(
    project, monkeypatch
):
    monkeypatch.setenv("OPENROUTER_API_KEY", "test-secret")
    for name in ["vendor/paid-model", "openrouter/free"]:
        with pytest.raises(ValueError, match="fixed"):
            extract(project, document(), DEFAULTS, "openrouter", name)
    monkeypatch.setenv("GROQ_API_KEY", "test-secret")
    monkeypatch.setattr(
        requests,
        "post",
        lambda *a, **k: response({"error": "sensitive-provider-body"}, 429),
    )
    with pytest.raises(ValueError, match="HTTP 429") as e:
        extract(project, document(), DEFAULTS)
    assert "sensitive-provider-body" not in str(e.value)
    monkeypatch.setattr(
        requests,
        "post",
        lambda *a, **k: response(
            {
                "choices": [
                    {
                        "finish_reason": "length",
                        "message": {"content": json.dumps(output())},
                    }
                ]
            }
        ),
    )
    with pytest.raises(ValueError, match="Incomplete"):
        extract(project, document(), DEFAULTS)
    assert not records(project, "extractions")


def test_finz_contract_validation_preserves_gaps_and_negative_prices():
    rows = [
        dict(
            root="CL",
            contract="CLF27",
            date=d,
            open=-2,
            high=0,
            low=-4,
            close=-3,
            volume=10,
            status="final",
        )
        for d in ["2026-11-17", "2026-11-19", "2026-11-20"]
    ]
    good, quality = validate_bars(
        rows, pd.Timestamp("2026-11-20T12:00:00Z"), config(ROOT)
    )
    assert len(good) == 2 and good.close.lt(0).all()
    assert quality["missing_sessions_by_contract"]["CLF27"] == ["2026-11-18"]
    assert quality["rejected"][0]["date"] == "2026-11-20"
    with pytest.raises(ValueError, match="Duplicate"):
        validate_bars(
            rows + [rows[0]], pd.Timestamp("2026-11-22T12:00:00Z"), config(ROOT)
        )
    rows[0]["root"] = "ES"
    with pytest.raises(ValueError, match="root"):
        validate_bars(rows, pd.Timestamp("2026-11-22T12:00:00Z"), config(ROOT))


def test_finz_failure_keeps_old_data_and_hides_credentials(project, monkeypatch):
    monkeypatch.setenv("FINZDATA_API_KEY", "fake-test-secret")
    path = project / "data/processed/finz_contracts.parquet"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"previous")

    def get(url, **kw):
        assert (
            kw["params"]["interval"] == "1d" and kw["params"]["continuous"] == "false"
        )
        return response({"error": "fake-test-secret"}, 403)

    monkeypatch.setattr(requests, "get", get)
    result = collect_finz(project)
    assert result["status"] == "failed" and path.read_bytes() == b"previous"
    assert "fake-test-secret" not in json.dumps(records(project, "source_checks"))


def test_factor_inputs_do_not_appear_before_availability_and_expire():
    p = prices(45)
    cutoff = p.iloc[5].cutoff_utc
    release = [
        {
            "series": s,
            "value": v,
            "available_at": (cutoff + pd.Timedelta(seconds=1)).isoformat(),
        }
        for s, v in [("inventory_change", -2), ("production_change", 10)]
    ]
    f, names = factor_frame(p, release, "fundamentals")
    assert not f.iloc[5].feature_ready and f.iloc[6].feature_ready
    assert f.iloc[6].inventory_change == -2
    assert not f.iloc[-1].feature_ready
    changed = release + [
        {
            "series": "inventory_change",
            "value": 999,
            "available_at": p.iloc[25].cutoff_utc.isoformat(),
        }
    ]
    later, _ = factor_frame(p, changed, "fundamentals")
    pd.testing.assert_frame_equal(f.iloc[:25][names], later.iloc[:25][names])


def test_release_import_is_atomic_and_requires_evidence(project):
    valid = dict(
        series="inventory_change",
        unit="million barrels",
        value=-2,
        observed_at="2020-01-03",
        available_at="2020-01-08T15:30:00Z",
        source_url="https://www.eia.gov/archive",
        evidence_url="https://www.eia.gov/release",
        source_hash="a" * 64,
        availability_basis="verified_original_release",
    )
    invalid = {**valid, "available_at": "2020-01-09"}
    path = project / "releases.csv"
    pd.DataFrame([valid, invalid]).to_csv(path, index=False)
    with pytest.raises(ValueError, match="Timezone"):
        import_releases(project, path)
    assert records(project, "releases") == []
    pd.DataFrame([valid]).to_csv(path, index=False)
    assert import_releases(project, path) == 1
    import_releases(project, path)
    assert len(records(project, "releases")) == 1


def test_factor_training_readiness_and_independent_model(project):
    p = prices()
    path = project / "data/processed/prices.parquet"
    path.parent.mkdir(parents=True)
    p.to_parquet(path)
    assert (
        train_factor(project, "fundamentals")["status"]
        == "insufficient_verified_history"
    )
    for i, row in enumerate(p.itertuples()):
        for s, v in [("inventory_change", np.sin(i)), ("production_change", np.cos(i))]:
            save(
                project,
                "releases",
                {
                    "series": s,
                    "value": v,
                    "available_at": (
                        row.cutoff_utc - pd.Timedelta(minutes=1)
                    ).isoformat(),
                },
            )
    report = train_factor(project, "fundamentals")
    assert report["status"] == "trained_exploratory" and report["features"] == [
        "inventory_change",
        "production_change",
    ]
    assert (
        report["split_dates"]["train"]["last_outcome"]
        < report["split_dates"]["validation"]["first_reference"]
    )
    result = predict_factor(project, "fundamentals", p)
    assert 0 <= result["probability_higher"] <= 1
    c = config(project)
    c["threshold"] = 0.6
    write_json(project / "config.json", c)
    assert predict_factor(project, "fundamentals", p)["probability_higher"] is None


def test_candidate_indicators_do_not_use_future_prices_or_bridge_gaps():
    p = prices(100)
    old = extended_features(p)
    p.iloc[70:, p.columns.get_indexer(["open", "high", "low", "close"])] *= 3
    future = extended_features(p)
    cols = ["rsi14", "atr14", "momentum_acceleration"]
    pd.testing.assert_frame_equal(old.iloc[:70][cols], future.iloc[:70][cols])
    p.iloc[60, p.columns.get_loc("close")] = np.nan
    missing = extended_features(p)
    assert (
        missing.iloc[60:74].rsi14.isna().all()
        and missing.iloc[60:74].atr14.isna().all()
    )


def test_immutable_records_and_public_configuration(project):
    assert save(project, "forecasts", {"p": 0.2}, "a") == {"p": 0.2}
    assert save(project, "forecasts", {"p": 0.9}, "a") == {"p": 0.2}
    write_json(project / "v2_config.json", {"GROQ_API_KEY": "accidental-secret"})
    assert "accidental-secret" not in json.dumps(settings(project))
    password = "correct-test-password"
    hashed = hash_password(password)
    assert verify_password(password, hashed) and not verify_password(
        "incorrect-password", hashed
    )
    assert not verify_password(password, "broken") and password not in hashed


def test_outcomes_require_all_six_scheduled_closes(project):
    from atlas.pipeline import score

    p = prices(10)
    path = project / "data/processed/prices.parquet"
    path.parent.mkdir(parents=True)
    r = {
        "forecast_id": "a",
        "reference_session": str(p.index[0].date()),
        "outcome_session": str(p.index[5].date()),
        "reference_price": float(p.iloc[0].close),
    }
    save(project, "forecasts", r, "a")
    saved = p.iloc[2].close
    p.iloc[2, p.columns.get_loc("close")] = np.nan
    p.to_parquet(path)
    assert (
        score(project)[0]["status"] == "excluded_missing_prices"
        and records(project, "outcomes") == []
    )
    p.iloc[2, p.columns.get_loc("close")] = saved
    p.to_parquet(path)
    assert score(project)[0]["status"] == "observed_exploratory"


def test_clean_dashboard_viewer_and_developer_routes(project, monkeypatch):
    from streamlit.testing.v1 import AppTest

    monkeypatch.setenv("ATLAS_PASSWORD_HASH", hash_password("test-password-123"))
    shutil.copyfile(ROOT / "app.py", project / "app.py")
    app = AppTest.from_file(str(project / "app.py"), default_timeout=30).run()
    assert not app.exception
    assert "Developer workspace" not in app.radio[0].options
    assert not any(b.label == "Update data & generate outlook" for b in app.button)
    app.radio[0].set_value("Three-component outlook").run()
    assert not app.exception
    next(b for b in app.button if b.label == "Developer sign-in").click().run()
    app.text_input[0].set_value("test-password-123")
    next(b for b in app.button if b.label == "Sign in").click().run()
    assert not app.exception
    assert "Developer workspace" in app.radio[0].options
    app.radio[0].set_value("Developer workspace").run()
    for page in ["Diagnostics", "Sources", "Evaluation", "History", "Configuration"]:
        app.selectbox[0].set_value(page).run()
        assert not app.exception
    next(b for b in app.button if b.label == "Sign out").click().run()
    assert not app.exception and "Developer workspace" not in app.radio[0].options
