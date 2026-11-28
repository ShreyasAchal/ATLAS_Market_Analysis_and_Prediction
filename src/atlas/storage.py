from __future__ import annotations

import hashlib
import json
import os
import platform
import uuid
from datetime import datetime, timezone
from importlib.metadata import version
from pathlib import Path


def utc_now():
    return datetime.now(timezone.utc)


def stamp():
    return utc_now().strftime("%Y%m%dT%H%M%S") + "_" + uuid.uuid4().hex[:6]


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def write_json(path: Path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    tmp.write_text(
        json.dumps(data, indent=2, default=str, allow_nan=False), encoding="utf-8"
    )
    os.replace(tmp, path)


def read_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def write_parquet(path: Path, frame):
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_name(path.name + "." + uuid.uuid4().hex + ".tmp")
    frame.to_parquet(tmp, index=True)
    os.replace(tmp, path)


def config(root: Path):
    c = read_json(root / "config.json")
    if c["horizon_sessions"] != 5 or c["symbol"] != "CL=F":
        raise ValueError("This implementation supports CL=F and five sessions only.")
    if c["cutoff"] != "end_of_labelled_date" or c["timezone"] != "America/New_York":
        raise ValueError(
            "Unsupported cutoff/timezone; changing the target requires review."
        )
    if c["evaluation_status"] != "exploratory_unverified_contract_mapping":
        raise ValueError(
            "Strict evaluation is not enabled: contract mapping remains unresolved."
        )
    return c


def environment():
    return {
        "python": platform.python_version(),
        "platform": platform.platform(),
        "packages": {
            p: version(p)
            for p in [
                "numpy",
                "pandas",
                "scikit-learn",
                "streamlit",
                "plotly",
                "pyarrow",
                "pandas-market-calendars",
                "pydantic",
                "python-dotenv",
                "requests",
            ]
        },
    }


def source_code_hash(root):
    files = sorted((root / "src" / "atlas").glob("*.py"))
    return digest(b"".join(p.name.encode() + p.read_bytes() for p in files))
