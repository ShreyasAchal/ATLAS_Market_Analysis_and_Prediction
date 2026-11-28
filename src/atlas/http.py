from __future__ import annotations

import time
from pathlib import Path

import requests

from .storage import digest, read_json, utc_now, write_json


class Fetcher:
    """Content-addressed raw snapshots; two conservative attempts, explicit fallback."""

    def __init__(self, root: Path, ttl_hours=6, offline=False, force=False):
        self.root, self.ttl, self.offline, self.force = root, ttl_hours, offline, force

    def get(self, key, url):
        cache = self.root / "data" / "cache" / (key + ".json")
        old = read_json(cache) if cache.exists() else None
        now = utc_now()
        if old:
            from datetime import datetime

            age = (
                now - datetime.fromisoformat(old["retrieved_at"])
            ).total_seconds() / 3600
            raw = self.root / old["raw_path"]
            usable = (
                raw.exists()
                and digest(raw.read_bytes()) == old["sha256"]
                and old["url"] == url
            )
        else:
            age, usable = float("inf"), False
        if usable and (self.offline or (not self.force and age < self.ttl)):
            return raw.read_bytes(), {
                **old,
                "fetch_mode": "offline_cache" if self.offline else "fresh_cache",
                "cache_age_hours": round(age, 2),
            }
        if self.offline:
            raise RuntimeError(
                f"No verified cached response for {key}. Run collect online first."
            )
        error = None
        for attempt in range(2):
            try:
                response = requests.get(
                    url,
                    timeout=(10, 30),
                    headers={
                        "User-Agent": "ATLAS-Academic-Prototype/0.1 (local research; cached requests)"
                    },
                )
                response.raise_for_status()
                body = response.content
                if not body:
                    raise ValueError("Empty response")
                sha = digest(body)
                target = self.root / "data" / "raw" / key / (sha + ".bin")
                target.parent.mkdir(parents=True, exist_ok=True)
                if not target.exists():
                    target.write_bytes(body)
                meta = {
                    "source": key,
                    "url": url,
                    "retrieved_at": utc_now().isoformat(),
                    "sha256": sha,
                    "raw_path": target.relative_to(self.root).as_posix(),
                    "http_status": response.status_code,
                    "content_type": response.headers.get("Content-Type"),
                    "fetch_mode": "network",
                    "cache_age_hours": 0,
                }
                write_json(cache, meta)
                return body, meta
            except (requests.RequestException, ValueError) as exc:
                error = f"{type(exc).__name__}: {exc}"
                if isinstance(exc, requests.HTTPError) and exc.response.status_code in (
                    401,
                    403,
                    404,
                    429,
                ):
                    break  # Do not work around denied access or rate limits.
                if attempt == 0:
                    time.sleep(1)
        if usable:
            return raw.read_bytes(), {
                **old,
                "fetch_mode": "cache_after_error",
                "cache_age_hours": round(age, 2),
                "error": error,
            }
        raise RuntimeError(error)
