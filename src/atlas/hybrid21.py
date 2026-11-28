"""V2.1 hybrid: empirical market probability plus two directional evidence judgments."""

import json
import joblib
import pandas as pd
from .storage import (
    config,
    read_json,
    write_json,
    utc_now,
    digest,
    source_code_hash,
    environment,
)
from .settings import settings
from .market import features, FEATURES
from .calendar import outcome_session, expected_latest, sessions
from .v2store import save, records
from .reasoner import assess
from .fallback21 import frame, NAMES, train_fallback

VOTE = {"upward": 1, "no_clear_direction": 0, "downward": -1}


def rule_assessment(role, docs, reason):
    signs = []
    facts = []
    if role == "fundamentals":
        latest = next((d for d in docs if d.get("rows")), None)
        if latest:
            for r in latest["rows"]:
                delta = r["value"] - r["previous_value"]
                signs.append(-1 if delta > 0 else 1 if delta < 0 else 0)
            facts = [
                {
                    "source_id": latest["id"],
                    "claim": "Inventory and production changes are compared with the previous week, without a consensus-surprise assumption.",
                    "quote": latest["text"],
                }
            ]
        explanation = "Simple fallback rule: inventory and production decreases vote upward; increases vote downward. Opposing signs cancel. It ignores expectations, seasonality and demand."
    else:
        for d in docs:
            if d.get("series") in ("fred_dollar", "fred_yield"):
                delta = d["change"]
                signs.append(-1 if delta > 0 else 1 if delta < 0 else 0)
                facts.append(
                    {
                        "source_id": d["id"],
                        "claim": "The change over five reported observations supplies one mechanical vote.",
                        "quote": d["text"],
                    }
                )
        explanation = "Simple fallback rule: a weaker dollar and lower two-year yield vote upward for crude; increases vote downward. This is a simplified macro proxy, not news reasoning or a fitted model."
    direction = (
        "upward"
        if sum(signs) > 0
        else "downward" if sum(signs) < 0 else "no_clear_direction"
    )
    return {
        "direction": direction,
        "evidence_sufficient": bool(signs),
        "status": "rule_fallback" if signs else "unavailable",
        "method": "Rule-based fallback",
        "explanation": (
            explanation
            if signs
            else "No usable current evidence. Refresh sources before generating an outlook."
        ),
        "facts": facts,
        "counterarguments": [
            "These assumed relationships can reverse; supply shocks and already-priced expectations may dominate."
        ],
        "invalidation": "New reports, opposite market responses or stale inputs would invalidate this simple outlook.",
        "ai_issue": reason,
        "human_reviewed": False,
    }


def market_assessment(root, prices):
    reference = prices.close.last_valid_index()
    if reference is None:
        raise ValueError("No valid reference close")
    p = prices.loc[:reference]
    f = features(p)
    active = root / "artifacts/active_model.json"
    if not active.exists():
        raise ValueError("Train the market model first: python -m atlas.cli train")
    ident = read_json(active)["model_id"]
    bundle = joblib.load(root / "artifacts" / ident / "model.joblib")
    method = "Statistical market model"
    fallback = False
    if not f.iloc[-1].feature_ready:
        report = root / "reports/short_training.json"
        if not report.exists():
            raise ValueError("Short-feature fallback is not trained; run train-short")
        ident = read_json(report)["model_id"]
        bundle = joblib.load(root / "artifacts" / ident / "model.joblib")
        f = frame(p)
        fallback = True
        method = "Statistical short-feature fallback"
    if bundle["config"] != config(root):
        raise ValueError("Configuration changed; retrain the active market model")
    names = bundle["features"]
    if not f.iloc[-1][names].notna().all():
        raise ValueError(
            "Required short price features missing; no invented prices used"
        )
    prob = float(bundle["model"].predict_proba(f.iloc[[-1]][names])[0, 1])
    c = settings(root)
    direction = (
        "upward"
        if prob >= c["bullish_threshold"]
        else "downward" if prob <= c["low_upward_threshold"] else "no_clear_direction"
    )
    return reference, {
        "direction": direction,
        "probability_higher": prob,
        "method": method,
        "status": "assessed",
        "evidence_sufficient": True,
        "model_id": ident,
        "inputs": {k: float(f.iloc[-1][k]) for k in names},
        "explanation": "A logistic regression combines historical price features. Its probability is exploratory and uncalibrated; the directional vote uses 45% / 55% bands.",
        "counterarguments": [
            "The development evaluation has not established a convincing advantage over a simple baseline."
        ],
        "invalidation": "Unexpected news, contract rolls or missing price inputs can weaken this estimate.",
        "short_feature_fallback": fallback,
    }


def aggregate(components):
    usable = {
        k: v
        for k, v in components.items()
        if v.get("evidence_sufficient") and v.get("direction") in VOTE
    }
    if not usable:
        return {
            "direction": "unavailable",
            "score": None,
            "weights": {},
            "coverage": 0,
            "status": "unavailable",
        }
    weights = {k: 1 / len(usable) for k in usable}
    score = sum(weights[k] * VOTE[v["direction"]] for k, v in usable.items())
    up = sum(v["direction"] == "upward" for v in usable.values())
    down = sum(v["direction"] == "downward" for v in usable.values())
    return {
        "direction": (
            "upward"
            if score > 1e-8
            else "downward" if score < -1e-8 else "no_clear_direction"
        ),
        "score": score,
        "weights": weights,
        "coverage": len(usable),
        "status": "three_components" if len(usable) == 3 else "reduced_components",
        "agreement": f"{up} upward, {down} downward, {len(usable)-up-down} no clear direction.",
        "notice": "Equal-weight directional vote, not a probability or validated confidence score. Shared AI models and related sources are not independent confirmations.",
    }


def generate(root, evidence=None, use_ai=True):
    from .evidence21 import collect_evidence

    c = settings(root)
    prices = pd.read_parquet(root / "data/processed/prices.parquet")
    now = pd.Timestamp(utc_now())
    expected = expected_latest(now, config(root))
    reference, market = market_assessment(root, prices)
    age = len(sessions(reference, expected, config(root)["calendar"])) - 1
    if age > 2:
        raise ValueError(
            "Reference price is over two scheduled sessions old; showing saved historical outlook only"
        )
    target = outcome_session(reference, config(root))
    if target < expected:
        raise ValueError("The target horizon has already elapsed")
    evidence = evidence if evidence is not None else collect_evidence(root)
    now = pd.Timestamp(utc_now())
    docs = {}
    for role in ("fundamentals", "macro_news"):
        docs[role] = []
        for d in evidence[role]:
            t = pd.Timestamp(d["available_at"])
            publication = (
                pd.Timestamp(d["published_at"]) if d.get("published_at") else t
            )
            days = (
                35
                if role == "fundamentals"
                else 14 if d["kind"] == "macro_table" else 7
            )
            if (
                t <= now
                and publication <= now
                and now - t <= pd.Timedelta(days=days)
                and now - publication <= pd.Timedelta(days=days)
            ):
                docs[role].append(d)
    common = {
        "reference_session": str(reference.date()),
        "reference_price": float(prices.loc[reference, "close"]),
        "outcome_session": str(target.date()),
        "horizon_sessions": 5,
        "price_definition": "Yahoo CL=F provider close, unresolved historical contracts/rolls",
    }
    # Same actual input snapshot returns the saved run. New evidence creates a new versioned record.
    version = {
        "version": "0.2.1",
        "settings": c,
        "market_config": config(root),
        "code_hash": source_code_hash(root),
        "model_id": market["model_id"],
        "environment": environment(),
        "weights_policy": "equal over usable components",
        "ai_requested": use_ai,
    }
    version_id = digest(json.dumps(version, sort_keys=True).encode())[:20]
    identity = digest(
        json.dumps([common, market, docs, version_id], sort_keys=True).encode()
    )[:24]
    old = next(
        (x for x in reversed(records(root, "outlooks21")) if x["id"] == identity), None
    )
    if old:
        # Permit an explicit retry after failure/rules when credentials become available.
        if not use_ai or all(
            old["components"][r]["method"] == "AI judgment"
            for r in ("fundamentals", "macro_news")
        ):
            write_json(root / "reports/latest21.json", old)
            return old
    cutoff = now.isoformat()
    components = {"market": market}
    for role in ("fundamentals", "macro_news"):
        try:
            if not use_ai:
                raise ValueError("AI disabled explicitly for this run")
            components[role] = assess(
                root, role, docs[role], {**common, "information_cutoff": cutoff}, c
            )
        except ValueError as exc:
            components[role] = rule_assessment(role, docs[role], str(exc))
    import pandas_market_calendars as mcal

    schedule = mcal.get_calendar(config(root)["calendar"]).schedule(
        start_date=(reference + pd.Timedelta(days=1)).date(), end_date=target.date()
    )
    generated = pd.Timestamp(utc_now())
    before = generated < schedule.iloc[0].market_open
    # Content identity includes actual judgments so fallback -> AI is a new immutable record.
    run_id = digest(json.dumps([identity, components], sort_keys=True).encode())[:24]
    result = {
        "id": identity,
        "forecast_id": run_id,
        "version_id": version_id,
        "generated_at": generated.isoformat(),
        "information_cutoff": cutoff,
        **common,
        "components": components,
        "combined": aggregate(components),
        "sources": docs,
        "reference_age_sessions": age,
        "generated_before_first_target_open": bool(before),
        "strict_evaluation_allowed": False,
        "issues": (
            []
            if age == 0
            else [
                "Reference price is delayed; target remains anchored to the displayed date."
            ]
        )
        + (
            []
            if before
            else [
                "Generated after the first target session opened; not a full forward five-session observation."
            ]
        ),
    }
    save(root, "versions21", {**version, "version_id": version_id}, version_id)
    result = save(root, "outlooks21", result, run_id)
    if before:
        save(
            root,
            "primary21",
            {"reference_session": common["reference_session"], "forecast_id": run_id},
            common["reference_session"],
        )
    write_json(root / "reports/latest21.json", result)
    score(root)
    return result


def score(root):
    path = root / "data/processed/prices.parquet"
    if not path.exists():
        return []
    p = pd.read_parquet(path)
    saved = {r["forecast_id"]: r for r in records(root, "outcomes21")}
    results = []
    for r in records(root, "outlooks21"):
        if r["forecast_id"] in saved:
            results.append(saved[r["forecast_id"]])
            continue
        ref, target = pd.Timestamp(r["reference_session"]), pd.Timestamp(
            r["outcome_session"]
        )
        window = p.loc[ref:target, "close"]
        observed = target in p.index and len(window) == 6 and window.notna().all()
        out = {
            "forecast_id": r["forecast_id"],
            "status": (
                "observed_exploratory"
                if observed
                else "pending" if target > p.index.max() else "excluded_missing_prices"
            ),
        }
        if observed:
            change = float(window.iloc[-1] - r["reference_price"])
            out.update(
                outcome_change=change,
                outcome_direction=(
                    "upward"
                    if change > 0
                    else "downward" if change < 0 else "unchanged"
                ),
                observed_at=utc_now().isoformat(),
                price_hash=digest(path.read_bytes()),
            )
            out["component_correct"] = {
                k: (
                    None
                    if v["direction"] == "no_clear_direction"
                    else v["direction"] == out["outcome_direction"]
                )
                for k, v in r["components"].items()
            }
            out["combined_correct"] = (
                None
                if r["combined"]["direction"] in ("no_clear_direction", "unavailable")
                else r["combined"]["direction"] == out["outcome_direction"]
            )
            save(root, "outcomes21", out, r["forecast_id"])
        results.append(out)
    write_json(root / "reports/outcomes21.json", results)
    return results


def update(root, offline=False, use_ai=True):
    from .collect import collect
    from .finz import collect_finz
    from .evidence21 import collect_evidence

    collection = collect(root, offline=offline)
    finz = {"status": "offline_skipped"} if offline else collect_finz(root)
    write_json(root / "reports/finz_latest.json", finz)
    from .crosscheck21 import crosscheck

    crosscheck(root)
    evidence = collect_evidence(root, offline=offline)
    result = generate(root, evidence, use_ai=use_ai and not offline)
    write_json(
        root / "reports/update21.json",
        {
            "updated_at": utc_now().isoformat(),
            "market_updated": collection["market_updated"],
            "finz_status": finz["status"],
            "evidence_documents": {
                k: len(evidence[k]) for k in ("fundamentals", "macro_news")
            },
            "ai_methods": {k: v["method"] for k, v in result["components"].items()},
            "forecast_id": result["forecast_id"],
        },
    )
    return result
