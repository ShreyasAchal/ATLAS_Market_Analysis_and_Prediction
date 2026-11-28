from __future__ import annotations

import pandas as pd
import pandas_market_calendars as mcal


def sessions(start, end, calendar="CMEGlobex_CL"):
    return mcal.get_calendar(calendar).schedule(start_date=start, end_date=end).index


def cutoffs(index, timezone="America/New_York"):
    # Calendar-day arithmetic BEFORE localization is essential around DST.
    return (pd.DatetimeIndex(index) + pd.Timedelta(days=1)).tz_localize(
        timezone
    ).tz_convert("UTC") - pd.Timedelta(seconds=1)


def expected_latest(now, c):
    now = pd.Timestamp(now)
    idx = sessions((now - pd.Timedelta(days=15)).date(), now.date(), c["calendar"])
    ready = cutoffs(idx, c["timezone"]) + pd.Timedelta(
        minutes=c["completion_grace_minutes"]
    )
    return idx[ready <= now][-1]


def outcome_session(reference, c):
    idx = sessions(
        reference, pd.Timestamp(reference) + pd.Timedelta(days=25), c["calendar"]
    )
    return idx[c["horizon_sessions"]]
