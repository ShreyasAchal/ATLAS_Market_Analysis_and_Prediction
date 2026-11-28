from __future__ import annotations

import json
import numpy as np
import pandas as pd

from .calendar import cutoffs, expected_latest, sessions

PRICE_URL = (
    "https://query1.finance.yahoo.com/v8/finance/chart/CL%3DF?range=10y&interval=1d"
)


def parse_yahoo(body, now, c):
    chart = json.loads(body)["chart"]
    if chart.get("error") or not chart.get("result"):
        raise ValueError(f"Yahoo chart error: {chart.get('error')}")
    result = chart["result"][0]
    if result["meta"].get("symbol") != "CL=F":
        raise ValueError("Unexpected instrument")
    q = result["indicators"]["quote"][0]
    df = pd.DataFrame({k: q[k] for k in ["open", "high", "low", "close", "volume"]})
    dates = (
        pd.to_datetime(result["timestamp"], unit="s", utc=True)
        .tz_convert(c["timezone"])
        .tz_localize(None)
        .normalize()
    )
    df.index = dates
    if df.index.has_duplicates:
        raise ValueError("Duplicate provider dates: refusing ambiguous price history")
    df = df.sort_index().apply(pd.to_numeric, errors="coerce")
    df = df.replace([np.inf, -np.inf], np.nan)
    incomplete = cutoffs(df.index, c["timezone"]) + pd.Timedelta(
        minutes=c["completion_grace_minutes"]
    ) > pd.Timestamp(now)
    excluded_incomplete = df.index[incomplete].strftime("%Y-%m-%d").tolist()
    df = df.loc[~incomplete].copy()
    if df.empty:
        raise ValueError("No completed labelled sessions")
    bad = (
        (df.high < df[["open", "close", "low"]].max(axis=1))
        | (df.low > df[["open", "close", "high"]].min(axis=1))
        | (df.volume < 0)
    )
    bad_dates = df.index[bad].strftime("%Y-%m-%d").tolist()
    df.loc[bad, :] = np.nan
    end = expected_latest(now, c)
    idx = sessions(df.index.min(), max(df.index.max(), end), c["calendar"])
    outside = df.index.difference(idx).strftime("%Y-%m-%d").tolist()
    df = df.reindex(idx)
    df.index.name = "session"
    df["cutoff_utc"] = cutoffs(df.index, c["timezone"])
    # Provider can omit a session. Keep its empty row: never shift the horizon across it.
    report = {
        "provider_rows": len(dates),
        "calendar_rows": len(df),
        "valid_closes": int(df.close.notna().sum()),
        "first_session": str(df.index.min().date()),
        "last_calendar_session": str(df.index.max().date()),
        "last_valid_session": (
            str(df.close.last_valid_index().date()) if df.close.notna().any() else None
        ),
        "excluded_incomplete_dates": excluded_incomplete,
        "quarantined_ohlcv_dates": bad_dates,
        "provider_dates_outside_calendar": outside,
        "missing_close_dates": df.index[df.close.isna()].strftime("%Y-%m-%d").tolist(),
        "nonpositive_close_dates": df.index[df.close <= 0]
        .strftime("%Y-%m-%d")
        .tolist(),
        "historical_contract_mapping": "unavailable",
        "strict_evaluation_allowed": False,
        "price_definition": "Yahoo CL=F unadjusted close; not verified exchange settlement",
        "provider_metadata": result["meta"],
    }
    return df, report


FEATURES = [
    "change_1",
    "change_5",
    "ma_gap_5",
    "ma_gap_20",
    "volatility_20",
    "range_1",
    "volume_log_change_5",
]


def features(prices, horizon=5):
    if horizon != 5:
        raise ValueError("Only the five-session target is implemented")
    p = prices.close
    f = pd.DataFrame(index=prices.index)
    f["change_1"] = p.diff()
    f["change_5"] = p.diff(5)
    f["ma_gap_5"] = p - p.rolling(5, min_periods=5).mean()
    f["ma_gap_20"] = p - p.rolling(20, min_periods=20).mean()
    f["volatility_20"] = p.diff().rolling(20, min_periods=20).std(ddof=1)
    f["range_1"] = prices.high - prices.low
    f["volume_log_change_5"] = np.log1p(prices.volume.where(prices.volume >= 0)).diff(5)
    f["reference_price"] = p
    f["target_price"] = p.shift(-horizon)
    f["target_session"] = pd.Series(f.index, index=f.index).shift(-horizon)
    f["target"] = (f.target_price > p).astype(float)
    known_window = p.notna().rolling(horizon + 1).sum().shift(-horizon).eq(horizon + 1)
    f.loc[~known_window, "target"] = np.nan
    # All price features must exist; volume alone may be imputed on TRAINING data.
    f["feature_ready"] = f[FEATURES[:-1]].notna().all(axis=1)
    return f
