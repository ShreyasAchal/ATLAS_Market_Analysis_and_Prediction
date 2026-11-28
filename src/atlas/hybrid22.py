"""V2.2 hybrid: source-linked component estimates plus bounded AI synthesis."""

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
from .reasoner22 import assess, snap_probability, direction
from .fallback21 import frame, NAMES, train_fallback

VOTE = {"upward": 1, "no_clear_direction": 0, "downward": -1}


def direction_correct(component, change):
    value = component.get("direction")
    if value not in ("upward", "downward"):
        return None
    # The binary target's second class includes unchanged; labels explain this.
    return bool(change > 0) if value == "upward" else bool(change <= 0)


def weighted_combine(components):
    usable = {
        k: v
        for k, v in components.items()
        if v.get("evidence_sufficient") and v.get("probability_higher") is not None
    }
    raw = {k: v.get("quality", {}).get("weight", 0.25) for k, v in usable.items()}
    total = sum(raw.values())
    weights = {k: v / total for k, v in raw.items()} if total else {}
    p = (
        snap_probability(
            sum(weights[k] * v["probability_higher"] for k, v in usable.items())
        )
        if weights
        else None
    )
    return {
        "method": "Quality-weighted fallback",
        "direction": direction(p) if p is not None else "unavailable",
        "probability_higher": p,
        "probability_kind": "Heuristic pooled estimate; not calibrated",
        "weights": weights,
        "coverage": len(usable),
        "evidence_sufficient": bool(usable),
        "status": (
            "three_components"
            if len(usable) == 3
            else "reduced_components" if usable else "unavailable"
        ),
        "explanation": "Available component estimates are averaged using fixed evidence-quality weights. These weights have not been learned from forecast performance.",
        "notice": "Shared sources/models are correlated. Weighting does not prove accuracy.",
    }


def combine(root, components, docs, reference, c, use_ai):
    baseline, weighted = aggregate(components), weighted_combine(components)
    if not use_ai or weighted["coverage"] < 2:
        return (
            {
                **weighted,
                "ai_issue": "AI synthesis disabled or fewer than two usable components",
            },
            baseline,
            weighted,
        )
    inputs, summaries = [], {}
    for role, component in components.items():
        summaries[role] = {
            k: component.get(k)
            for k in (
                "direction",
                "probability_higher",
                "probability_kind",
                "method",
                "quality",
                "evidence_sufficient",
            )
        }
        if not component.get("evidence_sufficient"):
            continue
        if role == "market":
            contributions = component.get("contributions", [])
            positive = next(
                (x for x in contributions if x["log_odds_contribution"] > 0), None
            )
            negative = next(
                (x for x in contributions if x["log_odds_contribution"] < 0), None
            )
            market_text = f"The statistical market estimate for a higher close is {component['probability_higher']:.1%}. "
            for label, value in [
                ("Largest upward model contribution", positive),
                ("Largest opposing model contribution", negative),
            ]:
                if value:
                    market_text += f"{label}: {value['feature'].replace('_', ' ')}, input {value['value']:.4f}, log-odds contribution {value['log_odds_contribution']:.4f}. "
            market_text += "These model contributions are not evidence of causation. Development evaluation has not established a convincing advantage over a simple baseline. Historical contract mapping is unresolved."
            inputs.append(
                {
                    "id": "market_snapshot",
                    "component": role,
                    "title": "Yahoo WTI market model inputs",
                    "url": "https://finance.yahoo.com/quote/CL=F/history/",
                    "kind": "market_model",
                    "published_at": None,
                    "available_at": reference["information_cutoff"],
                    "event_group": "market_model",
                    "text": market_text,
                }
            )
            continue
        lookup = {d["id"]: d for d in docs[role]}
        for i, fact in enumerate(component.get("facts", [])):
            source = lookup.get(fact["source_id"])
            if not source:
                continue
            inputs.append(
                {
                    **source,
                    "id": role + "_" + str(i),
                    "component": role,
                    "text": fact["quote"],
                    "event_group": fact.get(
                        "event_group", source.get("event_group", source["id"])
                    ),
                }
            )
    try:
        combined = assess(root, "synthesis", inputs, reference, c, components=summaries)
        if not combined.get("evidence_sufficient"):
            raise ValueError("AI synthesis did not find sufficient evidence")
        combined.update(
            coverage=weighted["coverage"],
            weights={},
            status=(
                "three_components"
                if weighted["coverage"] == 3
                else "reduced_components"
            ),
            notice="Subjective AI synthesis; shared evidence is not independent confirmation.",
        )
    except ValueError as exc:
        combined = {**weighted, "ai_issue": str(exc)}
    return combined, baseline, weighted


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
        "direction": direction if signs else "unavailable",
        "probability_higher": (
            (
                0.55
                if direction == "upward"
                else 0.45 if direction == "downward" else 0.5
            )
            if signs
            else None
        ),
        "probability_kind": "Rule-based illustrative estimate; not an AI forecast or calibrated probability",
        "quality": {
            "label": "Limited" if signs else "Unavailable",
            "weight": 0.25 if signs else 0.0,
            "reasons": ["Simple rules ignore expectations and competing mechanisms"],
        },
        "evidence_sufficient": bool(signs),
        "status": "rule_fallback" if signs else "unavailable",
        "method": "Rule-based fallback",
        "explanation": (
            explanation
            if signs
            else "No usable fallback inputs. News may have been collected, but no supported AI assessment is available. Check AI diagnostics or refresh sources."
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
    pipeline = bundle["model"]
    z = pipeline.named_steps["scale"].transform(
        pipeline.named_steps["imputer"].transform(f.iloc[[-1]][names])
    )[0]
    weights = pipeline.named_steps["classifier"].coef_[0]
    contributions = sorted(
        [
            {
                "feature": k,
                "value": float(f.iloc[-1][k]),
                "log_odds_contribution": float(z[i] * weights[i]),
            }
            for i, k in enumerate(names)
        ],
        key=lambda r: abs(r["log_odds_contribution"]),
        reverse=True,
    )
    intercept = float(pipeline.named_steps["classifier"].intercept_[0])
    c = settings(root)
    direction = (
        "upward"
        if prob >= c["bullish_threshold"]
        else "downward" if prob <= c["low_upward_threshold"] else "no_clear_direction"
    )
    return reference, {
        "direction": direction,
        "probability_higher": prob,
        "probability_kind": "Uncalibrated statistical estimate",
        "contributions": contributions,
        "intercept": intercept,
        "quality": {
            "label": "Limited",
            "weight": 0.5,
            "reasons": [
                "Development evaluation has not shown a convincing advantage over baseline",
                "Historical contract mapping remains unresolved",
            ],
        },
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
    from .evidence22 import collect_evidence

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
        "version": "0.2.2",
        "settings": c,
        "market_config": config(root),
        "code_hash": source_code_hash(root),
        "model_id": market["model_id"],
        "environment": environment(),
        "weights_policy": "AI synthesis with quality shrinkage; equal vote and quality-weighted baselines retained",
        "ai_requested": use_ai,
    }
    version_id = digest(json.dumps(version, sort_keys=True).encode())[:20]
    identity = digest(
        json.dumps([common, market, docs, version_id], sort_keys=True).encode()
    )[:24]
    old = next(
        (x for x in reversed(records(root, "outlooks22")) if x["id"] == identity), None
    )
    if old:
        # Permit an explicit retry after failure/rules when credentials become available.
        if not use_ai or (
            old.get("combined", {}).get("method") == "AI synthesis"
            and all(
                old["components"][r]["method"] == "AI judgment"
                for r in ("fundamentals", "macro_news")
            )
        ):
            write_json(root / "reports/latest22.json", old)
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
    combined, baseline, weighted = combine(
        root, components, docs, {**common, "information_cutoff": cutoff}, c, use_ai
    )
    import pandas_market_calendars as mcal

    schedule = mcal.get_calendar(config(root)["calendar"]).schedule(
        start_date=(reference + pd.Timedelta(days=1)).date(), end_date=target.date()
    )
    generated = pd.Timestamp(utc_now())
    before = generated < schedule.iloc[0].market_open
    # Content identity includes actual judgments so fallback -> AI is a new immutable record.
    run_id = digest(
        json.dumps([identity, components, combined], sort_keys=True).encode()
    )[:24]
    result = {
        "id": identity,
        "forecast_id": run_id,
        "version_id": version_id,
        "generated_at": generated.isoformat(),
        "information_cutoff": cutoff,
        **common,
        "components": components,
        "combined": combined,
        "baseline_combined": baseline,
        "weighted_combined": weighted,
        "source_checks": evidence.get("checks", []),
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
    save(root, "versions22", {**version, "version_id": version_id}, version_id)
    result = save(root, "outlooks22", result, run_id)
    if before:
        save(
            root,
            "primary22",
            {"reference_session": common["reference_session"], "forecast_id": run_id},
            common["reference_session"],
        )
    write_json(root / "reports/latest22.json", result)
    score(root)
    return result


def score(root):
    path = root / "data/processed/prices.parquet"
    if not path.exists():
        return []
    p = pd.read_parquet(path)
    saved = {r["forecast_id"]: r for r in records(root, "outcomes22")}
    results = []
    for r in records(root, "outlooks22"):
        if r["forecast_id"] in saved:
            results.append(saved[r["forecast_id"]])
            continue
        ref, target = pd.Timestamp(r["reference_session"]), pd.Timestamp(
            r["outcome_session"]
        )
        window = p.loc[ref:target, "close"]
        expected_index = sessions(ref, target, config(root)["calendar"])
        observed = (
            len(expected_index) == 6
            and window.index.equals(expected_index)
            and window.notna().all()
        )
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
            out["actual_higher"] = int(change > 0)
            forecasts = {
                **r["components"],
                "combined": r["combined"],
                "weighted_baseline": r.get("weighted_combined", {}),
            }
            out["probability_brier"] = {
                k: (v["probability_higher"] - out["actual_higher"]) ** 2
                for k, v in forecasts.items()
                if v.get("probability_higher") is not None
                and v.get("evidence_sufficient", True)
            }
            out["baseline_correct"] = direction_correct(
                r.get("baseline_combined", {}), change
            )
            out["component_correct"] = {
                k: direction_correct(v, change) for k, v in r["components"].items()
            }
            out["combined_correct"] = direction_correct(r["combined"], change)
            save(root, "outcomes22", out, r["forecast_id"])
        results.append(out)
    write_json(root / "reports/outcomes22.json", results)
    return results


def update(root, offline=False, use_ai=True, force=False):
    from .collect import collect
    from .finz import collect_finz
    from .evidence22 import collect_evidence

    collection = collect(root, offline=offline, force=force)
    finz = {"status": "offline_skipped"} if offline else collect_finz(root)
    write_json(root / "reports/finz_latest.json", finz)
    from .crosscheck21 import crosscheck

    crosscheck(root)
    evidence = collect_evidence(root, offline=offline, force=force)
    result = generate(root, evidence, use_ai=use_ai and not offline)
    write_json(
        root / "reports/update22.json",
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
