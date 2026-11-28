from __future__ import annotations

import json
import joblib
import numpy as np
import pandas as pd

from .calendar import cutoffs, expected_latest, outcome_session
from .market import FEATURES, PRICE_URL, features
from .storage import config, digest, read_json, utc_now, write_json


def combine(components, weights):
    if set(components) != set(weights) or not components:
        raise ValueError("Weights must match available components explicitly")
    if any(not np.isfinite(w) or w < 0 for w in weights.values()) or not np.isclose(
        sum(weights.values()), 1
    ):
        raise ValueError("Nonnegative weights must sum to one")
    targets = {
        (
            x["reference_session"],
            x["outcome_session"],
            x["cutoff_utc"],
            x["horizon_sessions"],
            x["price_definition"],
        )
        for x in components.values()
    }
    if len(targets) != 1:
        raise ValueError("Cannot combine estimates for different targets/cutoffs")
    if any(
        not np.isfinite(x["probability_higher"])
        or not 0 <= x["probability_higher"] <= 1
        for x in components.values()
    ):
        raise ValueError("Invalid probability")
    contributions = {
        k: float(weights[k] * v["probability_higher"]) for k, v in components.items()
    }
    return float(sum(contributions.values())), contributions


def forecast(root):
    c = config(root)
    pointer = root / "artifacts" / "active_model.json"
    if not pointer.exists():
        raise ValueError("No trained model. Run train first.")
    model_id = read_json(pointer)["model_id"]
    # Only load artifacts produced locally by this project. Never load untrusted joblib files.
    bundle = joblib.load(root / "artifacts" / model_id / "model.joblib")
    if bundle["config"] != c:
        raise ValueError(
            "Configuration changed since training. Review changes and train explicitly."
        )
    prices = pd.read_parquet(root / "data" / "processed" / "prices.parquet")
    source_meta = read_json(root / "data" / "processed" / "prices_metadata.json")
    now = utc_now()
    expected = expected_latest(now, c)
    if prices.index.max() != expected:
        raise ValueError(
            f"Prices are stale: latest calendar row {prices.index.max().date()}, expected {expected.date()}. Previous forecast retained."
        )
    if source_meta["fetch_mode"] == "cache_after_error":
        raise ValueError(
            "Latest price fetch failed; previous forecast retained. Retry collect."
        )
    collection_path = root / "reports" / "latest_collection.json"
    if collection_path.exists():
        collection = read_json(collection_path)
        if not collection["market_updated"]:
            raise ValueError(
                "Latest collection failed to update prices; previous forecast retained."
            )
    f = features(prices)
    row = f.iloc[-1]
    if not row.feature_ready:
        raise ValueError(
            "Latest session lacks required price features; previous forecast retained."
        )
    day = f.index[-1]
    target_day = outcome_session(day, c)
    key = digest((str(day.date()) + model_id).encode())[:20]
    path = root / "artifacts" / "forecasts" / (key + ".json")
    if path.exists():
        previous = read_json(path)
        write_json(root / "reports" / "latest_forecast.json", previous)
        return previous  # One immutable forecast per reference session and model.
    X = f.iloc[[-1]][FEATURES]
    model = bundle["model"]
    p = float(model.predict_proba(X)[0, 1])
    transformed = model.named_steps["scale"].transform(
        model.named_steps["imputer"].transform(X)
    )[0]
    terms = transformed * model.named_steps["classifier"].coef_[0]
    effects = [
        {
            "feature": name,
            "value": float(row[name]) if pd.notna(row[name]) else None,
            "log_odds_contribution": float(term),
        }
        for name, term in zip(FEATURES, terms)
    ]
    effects.sort(key=lambda x: abs(x["log_odds_contribution"]), reverse=True)
    common = {
        "reference_session": str(day.date()),
        "outcome_session": str(target_day.date()),
        "cutoff_utc": prices.iloc[-1].cutoff_utc.isoformat(),
        "horizon_sessions": 5,
        "price_definition": source_meta["quality"]["price_definition"],
    }
    market = {
        **common,
        "probability_higher": p,
        "model_id": model_id,
        "source": PRICE_URL,
        "status": "exploratory",
        "feature_contributions": effects,
        "intercept_log_odds": float(model.named_steps["classifier"].intercept_[0]),
    }
    overall, contributions = combine({"market": market}, {"market": 1.0})
    result = {
        "forecast_id": key,
        "generated_at": now.isoformat(),
        **common,
        "reference_price": float(row.reference_price),
        "probability_higher": overall,
        "direction": "higher" if overall >= c["threshold"] else "not higher",
        "components": {"market": market},
        "weights": {"market": 1.0},
        "contributions": contributions,
        "unavailable_components": ["fundamentals", "macro_news"],
        "configuration": "market_only_development",
        "full_engine_complete": False,
        "strict_evaluation_allowed": False,
        "source_snapshot": source_meta,
        "input_features": {
            name: float(row[name]) if pd.notna(row[name]) else None for name in FEATURES
        },
        "recorded_before_outcome_cutoff": now
        < cutoffs([target_day])[0].to_pydatetime(),
        "explanation_method": "deterministic_template",
        "explanation": f"The market-only model estimates {overall:.1%} for the provider's CL=F close being higher after five sessions. "
        f"The reference close is {row.reference_price:.2f} on {day.date()}. "
        "Fundamentals and news are not included in this estimate. Feature contributions describe this model's log-odds calculation, not causal market effects. "
        "Contract mapping and probability calibration remain unverified.",
    }
    write_json(path, result)
    write_json(root / "reports" / "latest_forecast.json", result)
    return result


def score_history(root):
    price_path = root / "data" / "processed" / "prices.parquet"
    if not price_path.exists():
        return []
    prices = pd.read_parquet(price_path)
    out = []
    for path in sorted((root / "artifacts" / "forecasts").glob("*.json")):
        f = read_json(path)
        day = pd.Timestamp(f["outcome_session"])
        actual = prices.loc[day, "close"] if day in prices.index else np.nan
        observed = pd.notna(actual)
        out.append(
            {
                "forecast_id": f["forecast_id"],
                "reference_session": f["reference_session"],
                "outcome_session": f["outcome_session"],
                "generated_at": f["generated_at"],
                "model_id": f["components"]["market"]["model_id"],
                "probability_higher": f["probability_higher"],
                "outcome_price": float(actual) if observed else None,
                "outcome_higher": (
                    int(actual > f["reference_price"]) if observed else None
                ),
                "status": "observed_exploratory" if observed else "pending",
                "recorded_before_outcome_cutoff": f["recorded_before_outcome_cutoff"],
            }
        )
    write_json(root / "reports" / "forecast_outcomes.json", out)
    return out
