"""Availability-aware observations and independently trained factor models."""

import json
import pandas as pd
import numpy as np
import joblib
from .storage import (
    read_json,
    write_json,
    digest,
    utc_now,
    config,
    environment,
    source_code_hash,
)
from .v2store import save, records
from .market import features
from .model import split_chronologically, make_model, metrics

GROUPS = {
    "fundamentals": ["inventory_change", "production_change"],
    "macro_news": ["DTWEXBGS", "DGS2"],
}


def capture(root):
    """Current-vintage values usable no earlier than retrieval; never backdate rows."""
    folder = root / "data" / "processed"
    count = 0
    path = folder / "eia_table.json"
    if path.exists():
        obj = read_json(path)
        at = obj["metadata"]["retrieved_at"]
        for row in obj["rows"]:
            series = (
                "inventory_change"
                if row["unit"] == "million barrels"
                else "production_change"
            )
            payload = {
                "series": series,
                "value": row["value"] - row["previous_value"],
                "unit": row["unit"],
                "observed_at": row["observation_date"],
                "available_at": at,
                "source_url": obj["metadata"]["url"],
                "source_hash": obj["metadata"]["sha256"],
                "availability_basis": "first_retrieved_current_vintage",
            }
            save(
                root,
                "releases",
                payload,
                digest(json.dumps([series, payload["source_hash"]]).encode()),
            )
            count += 1
    snap = folder / "context_snapshot.json"
    if snap.exists():
        for row in read_json(snap)["observations"]:
            if row.get("series") in ("DTWEXBGS", "DGS2"):
                payload = {
                    "series": row["series"],
                    "value": row["value"],
                    "unit": row["unit"],
                    "observed_at": row["observation_date"],
                    "available_at": row["retrieved_at"],
                    "source_url": row["url"],
                    "availability_basis": "first_retrieved_current_vintage",
                }
                save(
                    root,
                    "releases",
                    payload,
                    digest(
                        json.dumps(
                            [row["series"], row["observation_date"], row["value"]]
                        ).encode()
                    ),
                )
                count += 1
    # Snapshot actual fetched text, not feed snippets. Retrieval is conservative availability.
    docs = list((root / "data" / "documents").glob("*.json"))
    summary = folder / "eia_summary.json"
    objects = [read_json(p) for p in docs]
    if summary.exists():
        ob = read_json(summary)
        objects.append(
            {
                **ob,
                "title": "EIA Weekly Petroleum Status Report",
                "source": "eia_summary",
                "url": ob["metadata"]["url"],
            }
        )
    for doc in objects:
        if not doc.get("text"):
            continue
        meta = doc["metadata"]
        at = meta["retrieved_at"]
        published = doc.get("published_at")
        if published:
            at = max(pd.Timestamp(at), pd.Timestamp(published)).isoformat()
        text = doc["text"]
        id = digest((doc["url"] + text).encode())
        save(
            root,
            "documents",
            {
                "id": id,
                "text": text,
                "url": doc["url"],
                "title": doc.get("title", "Official release"),
                "source": doc.get("source", "official"),
                "available_at": at,
                "published_at": published,
                "timestamp_status": doc.get("timestamp_status", "retrieval_only"),
                "source_hash": meta["sha256"],
            },
            id,
        )
    return count


def import_releases(root, path):
    """Explicit curated archive import. Requires evidence for availability, no guessed dates."""
    rows = pd.read_csv(path).to_dict("records")
    validated = []
    allowed = {s for names in GROUPS.values() for s in names}
    units = {
        "inventory_change": "million barrels",
        "production_change": "thousand barrels/day",
        "DTWEXBGS": "index, Jan 2006=100",
        "DGS2": "percent",
    }
    for r in rows:
        if r.get("series") not in allowed:
            raise ValueError("Unknown series")
        if r.get("unit") != units[r["series"]]:
            raise ValueError("Unexpected unit for series")
        if not np.isfinite(float(r["value"])):
            raise ValueError("Nonfinite observation")
        t = pd.Timestamp(r["available_at"])
        if t.tzinfo is None:
            raise ValueError("Timezone required for availability")
        if t > pd.Timestamp(utc_now()):
            raise ValueError("Future release availability")
        if r.get("availability_basis") != "verified_original_release" or not str(
            r.get("evidence_url", "")
        ).startswith("https://"):
            raise ValueError("Verified original release evidence required")
        if not str(r.get("source_url", "")).startswith("https://"):
            raise ValueError("Source URL required")
        import re

        if not re.fullmatch("[a-fA-F0-9]{64}", str(r.get("source_hash", ""))):
            raise ValueError("Source SHA256 required")
        observed = pd.Timestamp(r["observed_at"])
        if pd.isna(observed):
            raise ValueError("Observation date required")
        if observed.date() > t.date():
            raise ValueError("Observation is after availability")
        validated.append(
            {k: str(v) if k != "value" else float(v) for k, v in r.items()}
        )
    for r in validated:
        save(root, "releases", r)
    return len(validated)


def factor_frame(prices, releases, factor):
    if not prices.index.is_monotonic_increasing or prices.index.has_duplicates:
        raise ValueError("Prices must have sorted unique sessions")
    names = GROUPS[factor]
    base = features(prices)
    out = base.copy()
    cutoff = pd.to_datetime(prices.cutoff_utc, utc=True)
    for series in names:
        rr = [r for r in releases if r["series"] == series]
        out[series] = np.nan
        if not rr:
            continue
        df = pd.DataFrame(rr)
        df["available_at"] = pd.to_datetime(df.available_at, utc=True)
        df = df.sort_values("available_at", kind="stable").drop_duplicates(
            "available_at", keep="last"
        )
        # A released figure is allowed for at most 14 days, no implicit unlimited forward-fill.
        joined = pd.merge_asof(
            pd.DataFrame({"cutoff": cutoff.to_numpy()}),
            df,
            left_on="cutoff",
            right_on="available_at",
            direction="backward",
            tolerance=pd.Timedelta(days=14),
        )
        out[series] = pd.to_numeric(joined.value, errors="coerce").to_numpy()
    out["feature_ready"] = out[names].notna().all(axis=1)
    return out, names


def train_factor(root, factor):
    prices = pd.read_parquet(root / "data" / "processed" / "prices.parquet")
    frame, names = factor_frame(prices, records(root, "releases"), factor)
    c = config(root)
    try:
        tr, va, te = split_chronologically(frame, c)
    except ValueError as e:
        result = {
            "factor": factor,
            "status": "insufficient_verified_history",
            "eligible_rows": int((frame.feature_ready & frame.target.notna()).sum()),
            "reason": str(e),
        }
        write_json(root / "reports" / f"{factor}_training.json", result)
        return result
    candidates = []
    for C in c["logistic_C_candidates"]:
        m = make_model(C, c["random_state"])
        m.fit(tr[names], tr.target.astype(int))
        candidates.append(
            (metrics(va.target, m.predict_proba(va[names])[:, 1])["brier_score"], C, m)
        )
    score, C, m = min(candidates, key=lambda x: (x[0], x[1]))
    provenance = {
        "config": c,
        "code_hash": source_code_hash(root),
        "environment": environment(),
    }
    identity = digest(
        (
            frame[names + ["target"]].to_json()
            + str(C)
            + factor
            + json.dumps(provenance, sort_keys=True)
        ).encode()
    )[:16]
    model_id = factor + "_" + identity
    dest = root / "artifacts" / model_id
    dest.mkdir(parents=True, exist_ok=True)
    joblib.dump(
        {"model": m, "features": names, "model_id": model_id, "config": c},
        dest / "model.joblib",
    )
    report = {
        "factor": factor,
        "status": "trained_exploratory",
        "model_id": model_id,
        "features": names,
        "selected_C": C,
        "splits": {
            n: len(f) for n, f in [("train", tr), ("validation", va), ("test", te)]
        },
        "validation": metrics(va.target, m.predict_proba(va[names])[:, 1]),
        "test": metrics(te.target, m.predict_proba(te[names])[:, 1]),
        "baseline_test": metrics(te.target, np.repeat(tr.target.mean(), len(te))),
        "strict_evaluation_allowed": False,
        "text_features_included": False,
    }
    report["provenance"] = provenance
    report["split_dates"] = {
        label: {
            "first_reference": str(part.index.min().date()),
            "last_reference": str(part.index.max().date()),
            "last_outcome": str(part.target_session.max().date()),
        }
        for label, part in [("train", tr), ("validation", va), ("test", te)]
    }
    write_json(root / "reports" / f"{factor}_training.json", report)
    write_json(dest / "training.json", report)
    return report


def predict_factor(root, factor, prices):
    p = root / "reports" / f"{factor}_training.json"
    if not p.exists():
        return {"status": "not_trained", "probability_higher": None}
    report = read_json(p)
    if report["status"] != "trained_exploratory":
        return {"status": report["status"], "probability_higher": None}
    f, names = factor_frame(prices, records(root, "releases"), factor)
    if not bool(f.iloc[-1].feature_ready):
        return {"status": "inputs_unavailable_at_cutoff", "probability_higher": None}
    b = joblib.load(root / "artifacts" / report["model_id"] / "model.joblib")
    if b["config"] != config(root):
        return {
            "status": "configuration_changed_retrain_required",
            "probability_higher": None,
        }
    return {
        "status": "trained_exploratory",
        "model_id": b["model_id"],
        "probability_higher": float(
            b["model"].predict_proba(f.iloc[[-1]][names])[0, 1]
        ),
        "inputs": {k: float(f.iloc[-1][k]) for k in names},
        "text_features_included": False,
    }
