"""Small, cached evidence packs. Sources and timestamps accompany every document."""

import json, re
from urllib.parse import urljoin, urlparse, urlencode
import pandas as pd
from bs4 import BeautifulSoup
from .http import Fetcher
from .storage import read_json, write_json, digest, utc_now
from .context import parse_eia_table, article_text, parse_feed

HOME = "https://www.eia.gov/petroleum/supply/weekly/"
DOMAINS = {
    "www.reuters.com",
    "www.cnbc.com",
    "www.bbc.com",
    "www.bbc.co.uk",
    "www.aljazeera.com",
    "oilprice.com",
    "apnews.com",
    "www.eia.gov",
    "www.federalreserve.gov",
    "www.opec.org",
}


def doc(title, url, text, meta, kind, published=None):
    return {
        "id": digest((url + text).encode())[:20],
        "title": title,
        "url": url,
        "text": text,
        "available_at": meta["retrieved_at"],
        "published_at": published,
        "kind": kind,
        "fetch_mode": meta.get("fetch_mode", "unknown"),
    }


def collect_evidence(root, offline=False):
    fetch = Fetcher(root, 6, offline)
    fund = []
    news = []
    checks = []
    now = pd.Timestamp(utc_now())

    def get(key, url):
        try:
            b, m = fetch.get(key, url)
            checks.append({"title": key, "url": url, "status": m["fetch_mode"]})
            return b, m
        except Exception as e:
            checks.append(
                {"title": key, "url": url, "status": "failed", "reason": str(e)[:250]}
            )
            return None, None

    # Discover archive locations from EIA, never invent historical release dates.
    b, m = get("eia_weekly_index", HOME)
    links = []
    if b:
        soup = BeautifulSoup(b, "html.parser")
        for a in soup.select("a[href]"):
            url = urljoin(HOME, a["href"])
            if "/archive/" in url and re.search(r"/\d{4}_\d{2}_\d{2}/", url):
                try:
                    date = pd.Timestamp(
                        a.get_text(" ", strip=True), tz="America/New_York"
                    )
                except (ValueError, TypeError):
                    continue
                if date <= now and (now - date).days <= 35:
                    links.append((date, url))
    links = sorted(set(links), reverse=True)[:3]
    for date, url in links:
        b, m = get("eia_issue_" + date.strftime("%Y%m%d"), url)
        if not b:
            continue
        soup = BeautifulSoup(b, "html.parser")
        candidates = []
        for a in soup.select("a[href]"):
            target = urljoin(url, a["href"])
            if "/archive/" in target and target.endswith(("summary.txt", "table1.csv")):
                candidates.append(target)
        # Archive index must supply file paths; do not substitute today's table into an older report.
        for target in sorted(set(candidates)):
            body, meta = get("eia_archive_" + digest(target.encode())[:16], target)
            if not body:
                continue
            try:
                if target.endswith(".csv"):
                    rows = parse_eia_table(body)
                    lines = [
                        f"{r['label']}: current {r['value']:g}, previous {r['previous_value']:g}, change {r['value']-r['previous_value']:g} {r['unit']}; observation week {r['observation_date']}."
                        for r in rows
                    ]
                    text = (
                        "Verified table values; changes calculated in Python.\n"
                        + "\n".join(lines)
                    )
                    d = doc(
                        "EIA weekly figures — " + date.strftime("%d %b %Y"),
                        target,
                        text,
                        meta,
                        "eia_table",
                        date.isoformat(),
                    )
                    d["rows"] = rows
                else:
                    d = doc(
                        "EIA weekly summary — " + date.strftime("%d %b %Y"),
                        target,
                        body.decode("utf-8-sig"),
                        meta,
                        "eia_summary",
                        date.isoformat(),
                    )
                fund.append(d)
            except (ValueError, IndexError, UnicodeError) as e:
                checks.append(
                    {"title": target, "status": "parse_failed", "reason": str(e)}
                )
    # Current downloaded official tables remain useful if archive discovery fails.
    current = root / "data/processed/eia_table.json"
    if current.exists() and not any(d["kind"] == "eia_table" for d in fund):
        ob = read_json(current)
        r = ob["rows"]
        t = "\n".join(
            f"{x['label']}: current {x['value']:g}, previous {x['previous_value']:g}, change {x['value']-x['previous_value']:g} {x['unit']}; observation week {x['observation_date']}."
            for x in r
        )
        d = doc(
            "EIA latest downloaded weekly figures",
            ob["metadata"]["url"],
            t,
            ob["metadata"],
            "eia_table",
        )
        d["rows"] = r
        fund.append(d)
    summary = root / "data/processed/eia_summary.json"
    if summary.exists() and not any(d["kind"] == "eia_summary" for d in fund):
        ob = read_json(summary)
        fund.append(
            doc(
                "EIA latest downloaded weekly summary",
                ob["metadata"]["url"],
                ob["text"],
                ob["metadata"],
                "eia_summary",
            )
        )
    # Macro numerical observations are computed from actual downloaded rows.
    for name, label in [
        ("fred_dollar", "Broad US dollar index"),
        ("fred_yield", "US two-year Treasury yield"),
    ]:
        path = root / f"data/processed/{name}.parquet"
        cache = root / f"data/cache/{name}.json"
        if not path.exists() or not cache.exists():
            continue
        rows = (
            pd.read_parquet(path)
            .dropna(subset=["value"])
            .sort_values("observation_date")
        )
        rows = rows[pd.to_datetime(rows.observation_date).dt.date <= now.date()]
        if len(rows) < 6:
            continue
        last, previous = rows.iloc[-1], rows.iloc[-6]
        delta = float(last.value - previous.value)
        if (now.date() - last.observation_date.date()).days > 14:
            continue
        meta = read_json(cache)
        text = f"{label}: {last.value:g} on {last.observation_date.date()}, versus {previous.value:g} on {previous.observation_date.date()}; change over five observations {delta:g}. This is current-vintage downloaded data, not a historical release reconstruction."
        d = doc(label, meta["url"], text, meta, "macro_table")
        d.update(change=delta, series=name)
        news.append(d)
    # Relevant official articles, using publication dates rather than retrieval alone for recency.
    for p in (root / "data/documents").glob("*.json"):
        ob = read_json(p)
        published = ob.get("published_at")
        if not published:
            continue
        when = pd.Timestamp(published)
        if not now - pd.Timedelta(days=7) <= when <= now:
            continue
        if not re.search(
            r"oil|petroleum|crude|energy|inflation|interest rate|monetary|dollar",
            ob.get("text", ""),
            re.I,
        ):
            continue
        if ob.get("source", "").startswith("eia"):
            continue  # Avoid duplicating fundamentals.
        news.append(
            doc(
                ob.get("title", "Official economic release"),
                ob["url"],
                ob["text"],
                ob["metadata"],
                "official_article",
                published,
            )
        )
    # Publisher RSS supplies dated summaries even when an article body is unavailable.
    for name, feed in [
        ("oilprice_rss", "https://oilprice.com/rss/main"),
        ("cnbc_energy_rss", "https://www.cnbc.com/id/19836768/device/rss/rss.html"),
    ]:
        body, meta = get(name, feed)
        if not body:
            continue
        try:
            items = parse_feed(body, name, meta["retrieved_at"])
        except Exception:
            checks.append({"title": name, "status": "invalid_feed"})
            continue
        used = 0
        for item in items:
            if used >= 5:
                break
            if not item.get("published_at"):
                continue
            published = pd.Timestamp(item["published_at"])
            title = item.get("title") or "Energy news"
            if not now - pd.Timedelta(days=7) <= published <= now:
                continue
            if not re.search(
                r"\boil\b|crude|opec|sanction|petroleum|dollar|refiner", title, re.I
            ):
                continue
            if (
                urlparse(item["url"]).hostname not in DOMAINS
                or urlparse(item["url"]).scheme != "https"
            ):
                continue
            if any(d["url"] == item["url"] for d in news):
                continue
            article, article_meta = get(
                "news_" + digest(item["url"].encode())[:16], item["url"]
            )
            text = None
            if article:
                try:
                    text = article_text(article)
                except ValueError:
                    pass
            if text:
                news.append(
                    doc(
                        title,
                        item["url"],
                        text,
                        article_meta,
                        "news_article",
                        published.isoformat(),
                    )
                )
            elif len(item.get("description", "")) >= 80:
                news.append(
                    doc(
                        title + " (publisher RSS summary)",
                        item["url"],
                        title + "\n" + item["description"],
                        meta,
                        "news_summary",
                        published.isoformat(),
                    )
                )
                checks.append({"title": title, "status": "publisher_summary_only"})
            else:
                continue
            used += 1
    # Search discovery is not article text. Only accessible allowlisted article bodies qualify.
    query = "(oil OR OPEC OR crude) (supply OR demand OR sanctions OR production OR dollar) sourcelang:english"
    url = "https://api.gdeltproject.org/api/v2/doc/doc?" + urlencode(
        {
            "query": query,
            "mode": "artlist",
            "format": "json",
            "timespan": "7d",
            "maxrecords": 30,
            "sort": "datedesc",
        }
    )
    b, m = (
        get("gdelt_oil_7d", url)
        if sum(d["kind"] in ("news_article", "news_summary") for d in news) < 5
        else (None, None)
    )
    seen = set()
    fetched = 0
    if b:
        try:
            articles = json.loads(b).get("articles", [])
        except (ValueError, TypeError):
            articles = []
            checks.append({"title": "GDELT", "status": "invalid_response"})
        for item in articles:
            link = item.get("url", "")
            title = item.get("title", "").strip()
            host = urlparse(link).hostname
            if (
                host not in DOMAINS
                or urlparse(link).scheme != "https"
                or not title
                or title.lower() in seen
            ):
                continue
            if fetched >= 8:
                break
            seen.add(title.lower())
            fetched += 1
            body, meta = get("news_" + digest(link.encode())[:16], link)
            if not body:
                continue
            try:
                text = article_text(body)
            except ValueError:
                checks.append({"title": title, "status": "article_body_unavailable"})
                continue
            soup = BeautifulSoup(body, "html.parser")
            published = None
            for attr in [
                {"property": "article:published_time"},
                {"name": "date"},
                {"itemprop": "datePublished"},
            ]:
                tag = soup.find("meta", attrs=attr)
                if tag and tag.get("content"):
                    try:
                        published = pd.Timestamp(tag["content"])
                        published = (
                            published.tz_localize("UTC")
                            if published.tzinfo is None
                            else published
                        )
                    except (ValueError, TypeError):
                        published = None
                    if published is not None:
                        break
            if published is None or not now - pd.Timedelta(days=7) <= published <= now:
                checks.append(
                    {
                        "title": title,
                        "status": "publication_time_unverified_or_outside_window",
                    }
                )
                continue
            news.append(
                doc(title, link, text, meta, "news_article", published.isoformat())
            )
            if sum(d["kind"] == "news_article" for d in news) >= 5:
                break
    # Fail closed on future retrieval/publication; old snapshots are never called current.
    now = pd.Timestamp(utc_now())

    def eligible(d, max_days):
        at = pd.Timestamp(d["available_at"])
        pub = pd.Timestamp(d["published_at"]) if d["published_at"] else at
        return (
            at <= now
            and pub <= now
            and now - at <= pd.Timedelta(days=max_days)
            and now - pub <= pd.Timedelta(days=max_days)
        )

    fund = [d for d in fund if eligible(d, 35)]
    news = [d for d in news if eligible(d, 14 if d["kind"] == "macro_table" else 7)]
    result = {
        "collected_at": now.isoformat(),
        "fundamentals": fund[:6],
        "macro_news": news[:10],
        "checks": checks,
        "news_articles": sum(
            d["kind"] in ("news_article", "news_summary", "official_article")
            for d in news
        ),
    }
    write_json(root / "reports/evidence21.json", result)
    return result
