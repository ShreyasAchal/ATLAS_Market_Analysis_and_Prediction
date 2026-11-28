"""Separate contract display feed. Never splice into Yahoo training history."""

import os
import pandas as pd
import requests
from .calendar import cutoffs, sessions
from .storage import utc_now, config, write_json, write_parquet, digest
from .v2store import save


def validate_bars(rows, now, c):
    df = pd.DataFrame(rows)
    required = {
        "root",
        "contract",
        "date",
        "open",
        "high",
        "low",
        "close",
        "volume",
        "status",
    }
    if not required.issubset(df):
        raise ValueError("FinzData response missing required fields")
    if set(df.root) != {"CL"}:
        raise ValueError("Unexpected futures root")
    if not df.contract.astype(str).str.fullmatch(r"CL[FGHJKMNQUVXZ]\d{2,4}").all():
        raise ValueError("Invalid CL contract identity")
    df["session"] = (
        pd.to_datetime(df.date, errors="raise").dt.tz_localize(None).dt.normalize()
    )
    if df.duplicated(["contract", "session"]).any():
        raise ValueError("Duplicate contract/session")
    for k in ["open", "high", "low", "close", "volume", "open_interest"]:
        if k in df:
            df[k] = pd.to_numeric(df[k], errors="coerce").replace(
                [float("inf"), -float("inf")], float("nan")
            )
    ready = cutoffs(df.session, c["timezone"]) + pd.Timedelta(
        minutes=c["completion_grace_minutes"]
    ) <= pd.Timestamp(now)
    expected = sessions(df.session.min(), df.session.max(), c["calendar"])
    valid = (
        df[["open", "high", "low", "close", "volume"]].notna().all(axis=1)
        & df.volume.ge(0)
        & df.high.ge(df[["open", "close", "low"]].max(axis=1))
        & df.low.le(df[["open", "close", "high"]].min(axis=1))
        & df.status.eq("final")
        & ready
        & df.session.isin(expected)
    )
    rejected = df.loc[~valid, ["contract", "date", "status"]].to_dict("records")
    good = df.loc[valid].sort_values(["contract", "session"])
    if good.empty:
        raise ValueError("No valid completed daily contract bars")
    gaps = {
        contract: [
            str(x.date())
            for x in sessions(
                g.session.min(), g.session.max(), c["calendar"]
            ).difference(pd.DatetimeIndex(g.session))
        ]
        for contract, g in good.groupby("contract")
    }
    return good, {
        "rejected": rejected,
        "missing_sessions_by_contract": gaps,
        "strict_evaluation_allowed": False,
        "note": "Provider final flags checked; expiry and exchange timing still need validation. Display only, not the Yahoo model input.",
    }


def collect_finz(root):
    key = os.getenv("FINZDATA_API_KEY")
    if not key:
        return {"status": "not_configured", "provider": "finzdata"}
    now = utc_now()
    params = {
        "root": "CL",
        "interval": "1d",
        "continuous": "false",
        "adjust": "none",
        "start": str((pd.Timestamp(now) - pd.Timedelta(days=29)).date()),
        "limit": 100000,
    }
    http_status = None
    try:
        r = requests.get(
            "https://api.finzdata.com/v1/futures/bars",
            params=params,
            headers={"X-API-Key": key},
            timeout=(10, 40),
        )
        http_status = r.status_code
        if r.status_code != 200:
            raise ValueError(
                "FinzData HTTP "
                + str(r.status_code)
                + "; check email confirmation, entitlement or quota"
            )
        obj = r.json()
        rows = obj.get("data", []) if isinstance(obj, dict) else obj
        if not isinstance(rows, list) or not rows:
            raise ValueError("FinzData returned no valid list of bars")
        if isinstance(obj, dict) and (obj.get("has_more") or obj.get("next_cursor")):
            raise ValueError(
                "Paginated response requires review; refusing a partial dataset"
            )
        if len(rows) >= params["limit"]:
            raise ValueError("Response at limit; refusing potentially truncated data")
        df, quality = validate_bars(rows, now, config(root))
        meta = {
            "provider": "finzdata",
            "retrieved_at": now.isoformat(),
            "sha256": digest(r.content),
            "quality": quality,
            "rows": len(df),
            "status": "ok",
        }
        raw = root / "data" / "raw" / "finzdata" / f"{meta['sha256']}.json"
        raw.parent.mkdir(parents=True, exist_ok=True)
        raw.write_bytes(r.content)
        write_parquet(root / "data" / "processed" / "finz_contracts.parquet", df)
        write_json(root / "data" / "processed" / "finz_metadata.json", meta)
        save(root, "source_checks", meta)
        return meta
    except (requests.RequestException, ValueError, KeyError, TypeError):
        # Never persist request headers or raw server error bodies.
        result = {
            "provider": "finzdata",
            "status": "failed",
            "http_status": http_status,
            "checked_at": now.isoformat(),
            "message": "Collection failed; check key/entitlements/network/schema. Prior bars retained and must be treated as stale.",
        }
        save(root, "source_checks", result)
        return result
