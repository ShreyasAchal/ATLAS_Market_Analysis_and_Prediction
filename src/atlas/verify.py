"""Replay stored evaluation predictions without downloading data or refitting."""

import joblib
import numpy as np
import pandas as pd

from .market import features
from .storage import digest, read_json, utc_now, write_json


def verify(root):
    model_id = read_json(root / "artifacts" / "active_model.json")["model_id"]
    folder = root / "artifacts" / model_id
    bundle = joblib.load(folder / "model.joblib")
    report = read_json(folder / "training.json")
    prices = pd.read_parquet(folder / "price_snapshot.parquet")
    X = features(prices)
    original_features = pd.read_parquet(folder / "features.parquet")
    pd.testing.assert_frame_equal(X, original_features)
    pred = pd.read_parquet(folder / "evaluation_predictions.parquet")
    p = bundle["model"].predict_proba(X.loc[pred.index, bundle["features"]])[:, 1]
    np.testing.assert_allclose(
        p, pred.market_probability.to_numpy(), rtol=1e-12, atol=1e-12
    )
    result = {
        "verified_at": utc_now().isoformat(),
        "model_id": model_id,
        "feature_replay": "passed",
        "prediction_replay": "passed",
        "rows_compared": len(pred),
        "maximum_absolute_probability_difference": float(
            np.max(np.abs(p - pred.market_probability.to_numpy()))
        ),
    }
    write_json(root / "reports" / "reproducibility_check.json", result)
    return result
