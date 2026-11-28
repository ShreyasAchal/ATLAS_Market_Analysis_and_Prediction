from __future__ import annotations

import json
import joblib
import numpy as np
import pandas as pd
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    balanced_accuracy_score,
    brier_score_loss,
    confusion_matrix,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from .market import FEATURES, features
from .storage import (
    config,
    digest,
    environment,
    read_json,
    source_code_hash,
    stamp,
    utc_now,
    write_json,
    write_parquet,
)


def split_chronologically(frame, c):
    eligible = frame.loc[frame.feature_ready & frame.target.notna()].copy()
    n = len(eligible)
    a, b = int(n * c["train_fraction"]), int(
        n * (c["train_fraction"] + c["validation_fraction"])
    )
    if a <= 0 or b >= n or a >= b:
        raise ValueError("Insufficient data or invalid chronological split fractions")
    val_start, test_start = eligible.index[a], eligible.index[b]
    train = eligible.iloc[:a]
    val = eligible.iloc[a:b]
    train = train[train.target_session < val_start]
    val = val[val.target_session < test_start]
    test = eligible.iloc[b:]
    if len(train) < c["min_train_rows"] or min(len(val), len(test)) < 30:
        raise ValueError("Insufficient observations for train/validation/test")
    if train.target.nunique() != 2:
        raise ValueError("Training period must contain both outcome classes")
    return train, val, test


def nonoverlapping(frame):
    selected, last_end = [], None
    for idx, row in frame.iterrows():
        if last_end is None or idx >= last_end:
            selected.append(idx)
            last_end = row.target_session
    return frame.loc[selected]


def make_model(C, seed):
    return Pipeline(
        [
            ("imputer", SimpleImputer(strategy="median", keep_empty_features=True)),
            ("scale", StandardScaler()),
            ("classifier", LogisticRegression(C=C, max_iter=2000, random_state=seed)),
        ]
    )


def metrics(y, probability, threshold=0.5):
    y, probability = np.asarray(y, dtype=int), np.asarray(probability, dtype=float)
    predicted = probability >= threshold
    return {
        "n": len(y),
        "higher_fraction": float(y.mean()),
        "accuracy": float(accuracy_score(y, predicted)),
        "balanced_accuracy": float(balanced_accuracy_score(y, predicted)),
        "brier_score": float(brier_score_loss(y, probability)),
        "confusion_matrix_labels": ["not higher", "higher"],
        "confusion_matrix": confusion_matrix(y, predicted, labels=[0, 1]).tolist(),
    }


def calibration(y, p):
    out = []
    y, p = np.asarray(y), np.asarray(p)
    for i in range(5):
        lo, hi = i / 5, (i + 1) / 5
        mask = (p >= lo) & ((p <= hi) if i == 4 else (p < hi))
        if mask.any():
            out.append(
                {
                    "bin_left": lo,
                    "bin_right": hi,
                    "n": int(mask.sum()),
                    "mean_prediction": float(p[mask].mean()),
                    "observed_fraction": float(y[mask].mean()),
                }
            )
    return out


def train(root):
    c = config(root)
    prices_path = root / "data" / "processed" / "prices.parquet"
    if not prices_path.exists():
        raise ValueError("No price data. Run collect first.")
    prices = pd.read_parquet(prices_path)
    meta = read_json(root / "data" / "processed" / "prices_metadata.json")
    f = features(prices, c["horizon_sessions"])
    train_df, val, test = split_chronologically(f, c)
    candidates = []
    fitted = {}
    for C in c["logistic_C_candidates"]:
        model = make_model(C, c["random_state"])
        model.fit(train_df[FEATURES], train_df.target.astype(int))
        probability = model.predict_proba(val[FEATURES])[:, 1]
        candidates.append(
            {
                "C": C,
                "validation_brier": float(brier_score_loss(val.target, probability)),
            }
        )
        fitted[C] = model
    chosen = min(candidates, key=lambda d: (d["validation_brier"], d["C"]))
    model = fitted[chosen["C"]]
    # Baseline probability is TRAIN prevalence; the >= 0.5 decision is TRAIN majority.
    base_probability = float(train_df.target.mean())
    data_hash = digest(prices_path.read_bytes())
    identity = {
        "config": c,
        "features": FEATURES,
        "data_hash": data_hash,
        "code_hash": source_code_hash(root),
        "sklearn": environment()["packages"]["scikit-learn"],
    }
    model_id = "market_" + digest(json.dumps(identity, sort_keys=True).encode())[:16]
    dest = root / "artifacts" / model_id
    if (dest / "training.json").exists():
        write_json(root / "artifacts" / "active_model.json", {"model_id": model_id})
        report = read_json(dest / "training.json")
        write_json(root / "reports" / "latest_training.json", report)
        return report
    dest.mkdir(parents=True, exist_ok=True)
    predictions = []
    results = []
    for label, part in [
        ("validation", val),
        ("test", test),
        ("test_nonoverlapping", nonoverlapping(test)),
    ]:
        p = model.predict_proba(part[FEATURES])[:, 1]
        baseline = np.repeat(base_probability, len(part))
        results.extend(
            [
                {
                    "split": label,
                    "model": "market_logistic",
                    **metrics(part.target, p, c["threshold"]),
                },
                {
                    "split": label,
                    "model": "train_majority",
                    **metrics(part.target, baseline, c["threshold"]),
                },
            ]
        )
        if label in ("validation", "test"):
            pred = part[
                ["reference_price", "target_price", "target_session", "target"]
            ].copy()
            pred["market_probability"], pred["baseline_probability"], pred["split"] = (
                p,
                baseline,
                label,
            )
            predictions.append(pred)
    split_info = {
        label: {
            "n": len(part),
            "first_reference": str(part.index.min().date()),
            "last_reference": str(part.index.max().date()),
            "last_outcome": str(part.target_session.max().date()),
        }
        for label, part in [("train", train_df), ("validation", val), ("test", test)]
    }
    report = {
        "model_id": model_id,
        "trained_at": utc_now().isoformat(),
        "status": c["evaluation_status"],
        "strict_evaluation_allowed": False,
        "selected_C": chosen["C"],
        "selection_metric": "validation Brier score",
        "candidates": candidates,
        "threshold": c["threshold"],
        "features": FEATURES,
        "splits": split_info,
        "baseline_probability": base_probability,
        "metrics": results,
        "calibration": calibration(
            test.target, model.predict_proba(test[FEATURES])[:, 1]
        ),
        "source_snapshot": meta,
        "identity": identity,
        "environment": environment(),
        "limitations": [
            "Unresolved historical contract mapping/rolls; all results exploratory.",
            "Downloaded history is current-vintage; historical provider corrections may exist.",
            "Daily five-session outcomes overlap. Non-overlapping subset is also reported.",
            "This development holdout is not the final untouched test of the future three-component system.",
            "Model fitted to training portion only; routine forecast refresh never refits it.",
            "Model probabilities are uncalibrated estimates, not demonstrated confidence levels.",
        ],
    }
    joblib.dump(
        {"model": model, "features": FEATURES, "model_id": model_id, "config": c},
        dest / "model.joblib",
    )
    write_parquet(dest / "features.parquet", f)
    write_parquet(dest / "evaluation_predictions.parquet", pd.concat(predictions))
    write_parquet(dest / "price_snapshot.parquet", prices)
    write_json(dest / "training.json", report)
    write_json(root / "reports" / "latest_training.json", report)
    write_json(root / "artifacts" / "active_model.json", {"model_id": model_id})
    return report
