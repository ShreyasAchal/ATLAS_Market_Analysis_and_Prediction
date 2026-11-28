"""Recent-provider comparison only. Never splice unmatched contract histories."""

import re
import pandas as pd
from .storage import read_json, write_json

MONTHS = {
    m: c
    for m, c in zip(
        [
            "Jan",
            "Feb",
            "Mar",
            "Apr",
            "May",
            "Jun",
            "Jul",
            "Aug",
            "Sep",
            "Oct",
            "Nov",
            "Dec",
        ],
        "FGHJKMNQUVXZ",
    )
}


def crosscheck(root):
    result = {
        "status": "not_available",
        "used_for_training": False,
        "policy": "Separate feeds. No historical gap filling without verified contract and close-definition compatibility.",
    }
    paths = [
        root / "data/processed" / n
        for n in ["prices.parquet", "prices_metadata.json", "finz_contracts.parquet"]
    ]
    if all(p.exists() for p in paths):
        p = pd.read_parquet(paths[0])
        m = read_json(paths[1])["quality"]["provider_metadata"]
        f = pd.read_parquet(paths[2])
        match = re.search(
            r"\b(" + "|".join(MONTHS) + r") (\d{2})\b", m.get("shortName", "")
        )
        day = p.close.last_valid_index()
        trade = (
            pd.Timestamp(m.get("regularMarketTime", 0), unit="s", tz="UTC")
            .tz_convert("America/New_York")
            .date()
        )
        if match and day is not None and day.date() == trade:
            contract = "CL" + MONTHS[match[1]] + match[2]
            rows = f[(f.contract == contract) & (pd.to_datetime(f.session) == day)]
            if len(rows) == 1:
                result.update(
                    status="comparison_only",
                    contract=contract,
                    session=str(day.date()),
                    yahoo_close=float(p.loc[day, "close"]),
                    finz_close=float(rows.iloc[0].close),
                    difference=float(rows.iloc[0].close - p.loc[day, "close"]),
                    identity_basis="Yahoo current short name, not an audited historical mapping",
                    note="A price difference can reflect close definitions or provider timing; this does not validate interchangeability.",
                )
    write_json(root / "reports/provider_comparison21.json", result)
    return result
