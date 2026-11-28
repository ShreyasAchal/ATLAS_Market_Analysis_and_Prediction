"""Official-source observations. No unverified historical release dates invented."""

from __future__ import annotations

import csv
import io
import json
import re
import xml.etree.ElementTree as ET
from email.utils import parsedate_to_datetime
from urllib.parse import urlparse

import pandas as pd
from bs4 import BeautifulSoup

URLS = {
    "eia_inventory": "https://ir.eia.gov/wpsr/psw00.json",
    "eia_table": "https://ir.eia.gov/wpsr/table1.csv",
    "eia_summary": "https://ir.eia.gov/wpsr/summary.txt",
    "fred_dollar": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DTWEXBGS",
    "fred_yield": "https://fred.stlouisfed.org/graph/fredgraph.csv?id=DGS2",
    "eia_rss": "https://www.eia.gov/rss/todayinenergy.xml",
    "fed_rss": "https://www.federalreserve.gov/feeds/press_monetary.xml",
    "eia_archive_pilot": "https://www.eia.gov/petroleum/supply/weekly/archive/2020/2020_01_03/csv/table1.csv",
}


def parse_inventory(body):
    obj = json.loads(body)
    series = obj["data"]["U.S."]
    if series["sourcekey"] != "WCESTUS1" or series["units"] != "thousand barrels":
        raise ValueError("EIA inventory series/units changed")
    df = pd.DataFrame(series["time_series"])
    df["observation_date"] = pd.to_datetime(df.pop("date"))
    df["value"] = pd.to_numeric(df.value, errors="coerce")
    if "suppression_flag" in df:
        df.loc[df.suppression_flag.notna(), "value"] = float("nan")
    meta = obj["metadata"]
    release = (
        pd.Timestamp(meta["release_date"] + " " + meta["release_time"])
        .tz_localize("America/New_York")
        .tz_convert("UTC")
    )
    return df, {
        "unit": series["units"],
        "series": "WCESTUS1",
        "release_time_utc": release.isoformat(),
        "release_scope": "current release only; historical vintages not reconstructed",
    }


def parse_eia_table(body):
    try:
        text = body.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = body.decode("cp1252")  # EIA CSV footnotes can contain Windows en dashes.
    rows = list(csv.reader(io.StringIO(text)))
    header = rows[0]
    date = pd.to_datetime(header[1], format="%m/%d/%y").date().isoformat()
    picked = []
    for r in rows[1:]:
        if not r:
            continue
        label = r[0].strip()
        if label == "Commercial (Excluding SPR)":
            picked.append(
                {
                    "observation_date": date,
                    "label": label,
                    "value": float(r[1].replace(",", "")),
                    "previous_value": float(r[2].replace(",", "")),
                    "unit": "million barrels",
                }
            )
        elif len(r) > 3 and "Domestic Production" in r[1]:
            picked.append(
                {
                    "observation_date": date,
                    "label": "U.S. crude oil domestic production",
                    "value": float(r[2].replace(",", "")),
                    "previous_value": float(r[3].replace(",", "")),
                    "unit": "thousand barrels/day",
                }
            )
    if len(picked) != 2:
        raise ValueError("Expected EIA table rows missing")
    return picked


def parse_fred(body, series):
    df = pd.read_csv(io.BytesIO(body), na_values=["."])
    if list(df.columns) != ["observation_date", series]:
        raise ValueError("Unexpected FRED CSV schema")
    df["observation_date"] = pd.to_datetime(df.observation_date)
    df["value"] = pd.to_numeric(df.pop(series), errors="coerce")
    return df


def parse_feed(body, source, retrieved_at):
    root = ET.fromstring(body)
    out = []
    seen = set()
    for item in root.findall("./channel/item"):
        url = (item.findtext("link") or "").strip()
        if url in seen or not url:
            continue
        seen.add(url)
        raw_date = item.findtext("pubDate") or ""
        try:
            dt = pd.Timestamp(parsedate_to_datetime(raw_date))
            if dt.tzinfo is None:
                raise ValueError("No timezone")
            published = dt.tz_convert("UTC").isoformat()
        except (ValueError, TypeError, OverflowError):
            published = None
        out.append(
            {
                "source": source,
                "title": item.findtext("title"),
                "url": url,
                "published_raw": raw_date,
                "published_at": published,
                "retrieved_at": retrieved_at,
                "timestamp_status": (
                    "needs_timezone_review"
                    if source == "eia_rss"
                    else ("feed_reported" if published else "unresolved")
                ),
                "description": BeautifulSoup(
                    item.findtext("description") or "", "html.parser"
                ).get_text(" ", strip=True),
            }
        )
    return out


def article_text(body):
    soup = BeautifulSoup(body, "html.parser")
    main = (
        soup.select_one(".tie-article")
        or soup.find("main")
        or soup.find("div", id="article")
        or soup.find("article")
        or soup.find("div", id="content")
    )
    if main is None:
        raise ValueError("No article container; manual parser review required")
    for node in main.select("script, style, nav, header, footer"):
        node.decompose()
    text = re.sub(r"\s+", " ", main.get_text(" ", strip=True))
    if len(text) < 150:
        raise ValueError("Too little article text; extraction needs review")
    return text


def allowed_article(url):
    u = urlparse(url)
    return u.scheme in ("http", "https") and u.hostname in (
        "www.eia.gov",
        "www.federalreserve.gov",
    )


def asof_join(forecasts, releases):
    """Future M3 input contract: availability is mandatory; never join by period alone."""
    if "available_at" not in releases:
        raise ValueError("Release availability timestamp required")
    left, right = forecasts.copy(), releases.copy()
    left["cutoff_utc"] = pd.to_datetime(left.cutoff_utc, utc=True)
    right["available_at"] = pd.to_datetime(right.available_at, utc=True)
    if right.available_at.isna().any():
        raise ValueError("Unknown availability: cannot enter historical forecasts")
    return pd.merge_asof(
        left.sort_values("cutoff_utc"),
        right.sort_values("available_at"),
        left_on="cutoff_utc",
        right_on="available_at",
        direction="backward",
    )
