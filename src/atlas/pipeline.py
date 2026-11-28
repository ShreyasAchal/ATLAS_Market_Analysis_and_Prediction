from datetime import timedelta
import json
import pandas as pd
from .storage import (
    read_json,
    write_json,
    utc_now,
    digest,
    environment,
    source_code_hash,
    config,
)
from .settings import settings, credential_status
from .v2store import save, records
from .factors import capture, predict_factor, train_factor
from .ai import extract


def direction(p, c):
    return (
        "Bullish"
        if p >= c["bullish_threshold"]
        else (
            "Low upward probability"
            if p <= c["low_upward_threshold"]
            else "Inconclusive"
        )
    )


def run_ai(root, provider=None, model=None):
    c = settings(root)
    capture(root)
    docs = records(root, "documents")
    latest = pd.Timestamp(utc_now()) - pd.Timedelta(days=c["news_window_days"])
    docs = [d for d in docs if pd.Timestamp(d["available_at"]) >= latest]
    docs.sort(key=lambda x: x["available_at"], reverse=True)
    # Include EIA narrative and other official releases, content hashes deduplicate exact text.
    summary = [d for d in docs if d["source"] == "eia_summary"]
    others = [d for d in docs if d["source"] != "eia_summary"]
    chosen = (summary[:1] + others)[: c["max_documents_per_run"]]
    out = []
    for d in chosen:
        try:
            r = extract(root, d, c, provider, model)
            out.append(
                {
                    "document_id": d["id"],
                    "status": "extracted",
                    "extraction_id": r["id"],
                }
            )
        except (ValueError, KeyError, TypeError) as e:
            out.append(
                {"document_id": d["id"], "status": "failed", "reason": str(e)[:240]}
            )
    report = {
        "checked_at": utc_now().isoformat(),
        "documents_considered": len(chosen),
        "results": out,
        "notice": "AI outputs are unreviewed evidence assessments, never directional probabilities.",
    }
    write_json(root / "reports" / "ai_run.json", report)
    return report


def snapshot(root, c):
    active = {}
    for key, file in [
        ("market", "latest_training.json"),
        ("fundamentals", "fundamentals_training.json"),
        ("macro_news", "macro_news_training.json"),
    ]:
        path = root / "reports" / file
        if path.exists():
            r = read_json(path)
            active[key] = {
                k: r[k]
                for k in [
                    "model_id",
                    "features",
                    "selected_C",
                    "status",
                    "text_features_included",
                    "splits",
                    "split_dates",
                ]
                if k in r
            }
    payload = {
        "application": "0.2.0",
        "settings": c,
        "models": active,
        "environment": environment(),
        "code_hash": source_code_hash(root),
        "forecast_target": "Yahoo CL=F provider close higher after five calendar sessions; exploratory",
        "finz_use": "separate contract display only; not spliced into trained history",
    }
    payload["market_configuration"] = config(root)
    payload["aggregation_rule"] = (
        "Equal weights over available numerical models; label reduced when fewer than three. AI assessments excluded."
    )
    payload["evaluation_selection_rule"] = (
        "First saved version per reference session and price definition, only if generated before the first target session opens; later versions are development records."
    )
    payload["app_hash"] = (
        digest((root / "app.py").read_bytes()) if (root / "app.py").exists() else None
    )
    vid = digest(json.dumps(payload, sort_keys=True).encode())[:20]
    payload["version_id"] = vid
    return save(root, "versions", payload, vid)


def build_run(root):
    c = settings(root)
    from .forecast import forecast

    f = forecast(root)  # Blocks stale, failed, incomplete market inputs.
    prices = pd.read_parquet(root / "data" / "processed" / "prices.parquet")
    v = snapshot(root, c)
    components = {"market": f["components"]["market"]}
    for factor in ("fundamentals", "macro_news"):
        components[factor] = {
            **{
                k: f[k]
                for k in [
                    "reference_session",
                    "outcome_session",
                    "cutoff_utc",
                    "horizon_sessions",
                    "price_definition",
                ]
            },
            **predict_factor(root, factor, prices),
        }
    available = {
        k: r for k, r in components.items() if r.get("probability_higher") is not None
    }
    from .forecast import combine

    weights = {k: 1 / len(available) for k in available}
    prob, terms = combine(available, weights)
    cutoff = pd.Timestamp(f["cutoff_utc"])
    events = []
    for e in records(root, "extractions"):
        # Retain as separate assessments; do not pretend historical LLM generation was prospective.
        at = pd.Timestamp(e["source_available_at"])
        if cutoff - pd.Timedelta(days=c["news_window_days"]) <= at <= cutoff:
            events.append(e)
    ident = digest((f["reference_session"] + v["version_id"]).encode())[:24]
    run = {
        "forecast_id": ident,
        "version_id": v["version_id"],
        "generated_at": utc_now().isoformat(),
        **{
            k: f[k]
            for k in [
                "reference_session",
                "outcome_session",
                "cutoff_utc",
                "horizon_sessions",
                "price_definition",
                "reference_price",
            ]
        },
        "components": components,
        "probability_higher": prob,
        "direction": direction(prob, c),
        "weights": weights,
        "contributions": terms,
        "configuration": (
            "full_numeric" if len(available) == 3 else "reduced_components"
        ),
        "full_engine_complete": False,
        "strict_evaluation_allowed": False,
        "assessment_ids": [e["id"] for e in events],
        "ai_in_probability": False,
        "magnitude": None,
        "notice": "AI assessments are separate from numerical forecasts. Probabilities remain exploratory and uncalibrated.",
    }
    run["instrument"] = "CL WTI futures"
    run["contract_id"] = None
    run["market_inputs"] = f.get("input_features", {})
    run["market_source_snapshot"] = f.get("source_snapshot", {})
    import pandas_market_calendars as mcal

    reference = pd.Timestamp(f["reference_session"])
    schedule = mcal.get_calendar(config(root)["calendar"]).schedule(
        start_date=(reference + pd.Timedelta(days=1)).date(),
        end_date=(reference + pd.Timedelta(days=10)).date(),
    )
    run["first_target_session_opens_at"] = schedule.iloc[0].market_open.isoformat()
    run["generated_before_first_target_open"] = (
        pd.Timestamp(run["generated_at"]) < schedule.iloc[0].market_open
    )
    result = save(root, "forecasts", run, ident)
    if result["generated_before_first_target_open"]:
        selection_key = digest(
            (result["reference_session"] + result["price_definition"]).encode()
        )
        save(
            root,
            "evaluation_selection",
            {
                "reference_session": result["reference_session"],
                "forecast_id": result["forecast_id"],
                "rule": "first_saved_before_first_target_open",
            },
            selection_key,
        )
    write_json(root / "reports" / "v2_latest.json", result)
    return result


def score(root):
    path = root / "data" / "processed" / "prices.parquet"
    if not path.exists():
        return []
    prices = pd.read_parquet(path)
    out = []
    saved = {r["forecast_id"]: r for r in records(root, "outcomes")}
    for r in records(root, "forecasts"):
        if r["forecast_id"] in saved:
            out.append(saved[r["forecast_id"]])
            continue
        target = pd.Timestamp(r["outcome_session"])
        ref = pd.Timestamp(r["reference_session"])
        actual = None
        if target in prices.index:
            window = prices.loc[ref:target, "close"]
            if len(window) == 6 and window.notna().all():
                actual = float(window.iloc[-1])
        status = (
            ("pending" if target > prices.index.max() else "excluded_missing_prices")
            if actual is None
            else "observed_exploratory"
        )
        payload = {
            "forecast_id": r["forecast_id"],
            "status": status,
            "outcome_price": actual,
            "outcome_higher": (
                None if actual is None else int(actual > r["reference_price"])
            ),
        }
        if actual is not None:
            payload.update(
                observed_at=utc_now().isoformat(),
                outcome_price_snapshot_sha256=digest(path.read_bytes()),
            )
            payload = save(root, "outcomes", payload, r["forecast_id"])
        out.append(payload)
    write_json(root / "reports" / "v2_outcomes.json", out)
    return out


def refresh(root, offline=False):
    c = settings(root)
    from .collect import collect
    from .finz import collect_finz

    report = collect(root, offline=offline)
    capture(root)
    finz = {"status": "offline_skipped"} if offline else collect_finz(root)
    write_json(root / "reports" / "finz_latest.json", finz)
    issues = []
    try:
        build_run(root)
    except ValueError as e:
        issues.append(str(e))
    score(root)
    result = {
        "updated_at": utc_now().isoformat(),
        "market_updated": report["market_updated"],
        "finz_status": finz["status"],
        "issues": issues,
        "ai": "Run explicitly; refresh does not spend AI requests or retrain",
    }
    write_json(root / "reports" / "v2_refresh.json", result)
    return result
