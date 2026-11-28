"""Small paired validation experiment; never changes the active model."""

import numpy as np
import pandas as pd
from .market import features, FEATURES
from .model import split_chronologically, make_model, metrics
from .storage import config, write_json, utc_now


def extended_features(prices):
    f = features(prices)
    p = prices.close
    change = p.diff()
    gain = change.clip(lower=0).rolling(14).mean()
    loss = (-change.clip(upper=0)).rolling(14).mean()
    f["rsi14"] = 100 * gain / (gain + loss)
    f.loc[(gain + loss).eq(0), "rsi14"] = 50
    # Strict rolling windows avoid indicators bridging missing prices.
    tr = pd.concat(
        [
            prices.high - prices.low,
            (prices.high - p.shift()).abs(),
            (prices.low - p.shift()).abs(),
        ],
        axis=1,
    ).max(axis=1)
    tr[p.isna() | p.shift().isna() | prices.high.isna() | prices.low.isna()] = np.nan
    f["atr14"] = tr.rolling(14).mean()
    f["momentum_acceleration"] = p.diff(5) - p.diff(5).shift(5)
    return f


def experiment(root):
    c = config(root)
    prices = pd.read_parquet(root / "data" / "processed" / "prices.parquet")
    f = extended_features(prices)
    extras = ["rsi14", "atr14", "momentum_acceleration"]
    f["feature_ready"] = f.feature_ready & f[extras].notna().all(axis=1)
    tr, va, te = split_chronologically(f, c)
    rows = []
    for label, names in [
        ("v1_baseline", FEATURES),
        ("v2_candidates", FEATURES + extras),
    ]:
        scores = []
        for C in c["logistic_C_candidates"]:
            m = make_model(C, c["random_state"])
            m.fit(tr[names], tr.target.astype(int))
            scores.append(
                (
                    metrics(va.target, m.predict_proba(va[names])[:, 1])["brier_score"],
                    C,
                    m,
                )
            )
        _, C, m = min(scores, key=lambda x: (x[0], x[1]))
        rows.append(
            {
                "model": label,
                "C": C,
                "validation": metrics(va.target, m.predict_proba(va[names])[:, 1]),
                "development_test": metrics(
                    te.target, m.predict_proba(te[names])[:, 1]
                ),
            }
        )
    result = {
        "executed_at": utc_now().isoformat(),
        "candidates": extras,
        "common_rows": {
            k: len(v)
            for k, v in [("train", tr), ("validation", va), ("development_test", te)]
        },
        "results": rows,
        "selected_by_validation": min(
            rows, key=lambda r: r["validation"]["brier_score"]
        )["model"],
        "active_model_changed": False,
        "note": "Paired exploratory feature experiment only. Inspected development test is not a new final holdout. No automatic feature promotion.",
    }
    write_json(root / "reports" / "v2_feature_experiment.json", result)
    return result
