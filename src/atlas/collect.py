from __future__ import annotations

import pandas as pd

from .context import (
    URLS,
    allowed_article,
    article_text,
    parse_eia_table,
    parse_feed,
    parse_fred,
    parse_inventory,
)
from .http import Fetcher
from .market import PRICE_URL, parse_yahoo
from .storage import config, digest, stamp, utc_now, write_json, write_parquet


def collect(root, offline=False, force=False, market_only=False):
    c = config(root)
    fetch = Fetcher(root, c["cache_hours"], offline, force)
    run_id, now = stamp(), utc_now()
    run_dir = root / "reports" / "runs" / run_id
    statuses, evidence, observations = [], [], []

    def obtain(key, url, parser):
        try:
            raw, meta = fetch.get(key, url)
            value = parser(raw, meta)
            statuses.append(
                {
                    **meta,
                    "status": (
                        "degraded"
                        if meta["fetch_mode"] == "cache_after_error"
                        else "ok"
                    ),
                }
            )
            return value, meta
        except Exception as exc:
            statuses.append(
                {
                    "source": key,
                    "url": url,
                    "status": "error",
                    "error": str(exc),
                    "checked_at": utc_now().isoformat(),
                }
            )
            return None, None

    value, market_meta = obtain(
        "yahoo_cl", PRICE_URL, lambda b, m: parse_yahoo(b, now, c)
    )
    if value is not None:
        prices, quality = value
        write_parquet(root / "data" / "processed" / "prices.parquet", prices)
        write_json(
            root / "data" / "processed" / "prices_metadata.json",
            {**market_meta, "quality": quality, "config": c},
        )
        write_json(run_dir / "market_quality.json", quality)

    if not market_only:
        for key, url in URLS.items():

            def parse(body, meta, key=key):
                if key == "eia_inventory":
                    df, extra = parse_inventory(body)
                    df["first_seen_at"] = meta["retrieved_at"]
                    write_parquet(root / "data" / "processed" / (key + ".parquet"), df)
                    last = (
                        df.dropna(subset=["value"])
                        .sort_values("observation_date")
                        .iloc[-1]
                    )
                    observations.append(
                        {
                            "source": key,
                            "url": url,
                            "observation_date": str(last.observation_date.date()),
                            "value": float(last.value),
                            "retrieved_at": meta["retrieved_at"],
                            **extra,
                            "model_use": "display_only",
                        }
                    )
                elif key in ("eia_table", "eia_archive_pilot"):
                    rows = parse_eia_table(body)
                    write_json(
                        root / "data" / "processed" / (key + ".json"),
                        {"rows": rows, "metadata": meta},
                    )
                    if key == "eia_table":
                        observations.extend(
                            {
                                **r,
                                "source": key,
                                "url": url,
                                "retrieved_at": meta["retrieved_at"],
                                "model_use": "display_only",
                            }
                            for r in rows
                        )
                elif key.startswith("fred_"):
                    series = "DTWEXBGS" if key == "fred_dollar" else "DGS2"
                    df = parse_fred(body, series)
                    df["first_seen_at"] = meta["retrieved_at"]
                    write_parquet(root / "data" / "processed" / (key + ".parquet"), df)
                    last = (
                        df.dropna(subset=["value"])
                        .sort_values("observation_date")
                        .iloc[-1]
                    )
                    observations.append(
                        {
                            "source": key,
                            "series": series,
                            "url": url,
                            "observation_date": str(last.observation_date.date()),
                            "value": float(last.value),
                            "unit": (
                                "index, Jan 2006=100"
                                if series == "DTWEXBGS"
                                else "percent"
                            ),
                            "retrieved_at": meta["retrieved_at"],
                            "historical_vintages": "unverified",
                            "model_use": "display_only",
                        }
                    )
                elif key.endswith("rss"):
                    items = parse_feed(body, key, meta["retrieved_at"])
                    evidence.extend(items)
                    write_json(
                        root / "data" / "processed" / (key + ".json"),
                        {"items": items, "metadata": meta},
                    )
                elif key == "eia_summary":
                    text = body.decode("utf-8-sig")
                    if "crude" not in text.lower():
                        raise ValueError("Unexpected EIA summary content")
                    write_json(
                        root / "data" / "processed" / "eia_summary.json",
                        {
                            "text": text,
                            "metadata": meta,
                            "extraction_status": "not_model_processed",
                        },
                    )
                return True

            obtain(key, url, parse)

        # Small official-text pilot. Cache full source and extracted text; no sentiment fabricated.
        for feed in ("eia_rss", "fed_rss"):
            for item in [x for x in evidence if x["source"] == feed][
                : c["news_article_limit_per_feed"]
            ]:
                if not allowed_article(item["url"]):
                    item["article_status"] = "unsupported_url"
                    continue
                url = item["url"].replace("http://", "https://", 1)
                key = "article_" + digest(url.encode())[:16]
                text, meta = obtain(key, url, lambda b, m: article_text(b))
                item["article_status"] = (
                    "fetched_pending_manual_review" if text else "failed"
                )
                if text:
                    write_json(
                        root / "data" / "documents" / (key + ".json"),
                        {
                            **item,
                            "text": text,
                            "metadata": meta,
                            "llm_status": "see_separate_v2_extraction_records",
                            "historical_feature_eligibility": False,
                        },
                    )
                    item["text_path"] = "data/documents/" + key + ".json"
        write_json(
            root / "data" / "processed" / "context_snapshot.json",
            {
                "collected_at": utc_now().isoformat(),
                "observations": observations,
                "documents": evidence,
                "notice": "Current context for inspection only; not inputs to the market forecast. Historical availability/vintages and text extraction remain unresolved.",
            },
        )

    report = {
        "run_id": run_id,
        "started_at": now.isoformat(),
        "finished_at": utc_now().isoformat(),
        "offline": offline,
        "market_only": market_only,
        "sources": statuses,
        "market_updated": value is not None,
        "strict_evaluation_allowed": False,
    }
    write_json(run_dir / "source_checks.json", report)
    write_json(root / "reports" / "latest_collection.json", report)
    return report
