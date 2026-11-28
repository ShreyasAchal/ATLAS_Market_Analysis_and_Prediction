"""Separately evaluated short-feature market fallback. Missing outcomes are never filled."""

import pandas as pd
import joblib
from .market import features
from .model import make_model, split_chronologically, metrics
from .storage import config, write_json, digest, source_code_hash

NAMES = ["change_1", "change_5", "range_1"]


def frame(prices):
    f = features(prices)
    f["feature_ready"] = f[NAMES].notna().all(axis=1)
    return f


def train_fallback(root):
    p = pd.read_parquet(root / "data/processed/prices.parquet")
    f = frame(p)
    c = config(root)
    tr, va, te = split_chronologically(f, c)
    choices = []
    for C in c["logistic_C_candidates"]:
        m = make_model(C, c["random_state"]).fit(tr[NAMES], tr.target.astype(int))
        choices.append(
            (metrics(va.target, m.predict_proba(va[NAMES])[:, 1])["brier_score"], C, m)
        )
    _, C, m = min(choices, key=lambda x: (x[0], x[1]))
    ident = digest((f.to_json() + str(C) + source_code_hash(root)).encode())[:16]
    path = root / "artifacts" / ("short_" + ident)
    path.mkdir(parents=True, exist_ok=True)
    joblib.dump({"model": m, "features": NAMES, "config": c}, path / "model.joblib")
    r = {
        "model_id": "short_" + ident,
        "features": NAMES,
        "selected_C": C,
        "test": metrics(te.target, m.predict_proba(te[NAMES])[:, 1]),
        "baseline_test": metrics(te.target, [tr.target.mean()] * len(te)),
        "splits": {"train": len(tr), "validation": len(va), "test": len(te)},
        "notice": "Fallback only when long-window features are missing. Different eligible dates; not a paired superiority comparison.",
    }
    write_json(root / "reports/short_training.json", r)
    return r
