import os, json, hashlib, hmac, secrets
from pathlib import Path
from dotenv import load_dotenv
from .storage import read_json, write_json

DEFAULTS = {
    "version": "0.2.2",
    "ai_provider": "groq",
    "groq_model": "openai/gpt-oss-120b",
    "openrouter_model": "",
    "max_documents_per_run": 3,
    "max_ai_calls_per_day": 12,
    "max_document_chars": 10000,
    "bullish_threshold": 0.55,
    "low_upward_threshold": 0.45,
    "news_window_days": 10,
}


def settings(root):
    load_dotenv(root / ".env", override=False)
    c = {
        **DEFAULTS,
        **(
            read_json(root / "v2_config.json")
            if (root / "v2_config.json").exists()
            else {}
        ),
    }
    if c["ai_provider"] not in ("groq", "openrouter"):
        raise ValueError("Unsupported AI provider")
    if c["groq_model"] not in ("openai/gpt-oss-120b", "openai/gpt-oss-20b"):
        raise ValueError("Use a benchmarked Groq model")
    if not 0 <= c["low_upward_threshold"] < 0.5 < c["bullish_threshold"] <= 1:
        raise ValueError("Invalid display thresholds")
    for k, lo, hi in [
        ("max_documents_per_run", 1, 10),
        ("max_ai_calls_per_day", 1, 40),
        ("max_document_chars", 1000, 14000),
        ("news_window_days", 1, 30),
    ]:
        if not isinstance(c[k], int) or not lo <= c[k] <= hi:
            raise ValueError("Invalid " + k)
    # Whitelist excludes arbitrary extra configuration, including accidentally pasted keys.
    return {k: c[k] for k in DEFAULTS}


def credential_status():
    return {
        k: bool(os.getenv(k))
        for k in ["FINZDATA_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY"]
    }


def hash_password(password, salt=None):
    if len(password) < 12:
        raise ValueError("Use at least 12 characters")
    salt = salt or secrets.token_hex(16)
    return (
        salt
        + ":"
        + hashlib.pbkdf2_hmac(
            "sha256", password.encode(), bytes.fromhex(salt), 600000
        ).hex()
    )


def verify_password(password, encoded):
    try:
        salt, _ = encoded.split(":")
        return hmac.compare_digest(hash_password(password, salt), encoded)
    except (ValueError, TypeError):
        return False


def setup(root):
    import getpass

    path = root / ".env"
    existing = {}
    if path.exists():
        from dotenv import dotenv_values

        existing = dict(dotenv_values(path))
    for k in ["FINZDATA_API_KEY", "GROQ_API_KEY", "OPENROUTER_API_KEY"]:
        value = getpass.getpass(k + " (hidden; Enter keeps existing): ").strip()
        if value:
            existing[k] = value
    password = getpass.getpass(
        "New developer password, at least 12 characters (Enter keeps existing): "
    )
    if password:
        existing["ATLAS_PASSWORD_HASH"] = hash_password(password)
    # JSON quoted strings are accepted by dotenv. Do not print secrets.
    path.write_text(
        "\n".join(
            k + "=" + json.dumps(str(v))
            for k, v in existing.items()
            if k in [*credential_status(), "ATLAS_PASSWORD_HASH", "ATLAS_V3_READER_DATABASE_URL", "ATLAS_V3_WORKER_DATABASE_URL", "ATLAS_V3_CURATOR_DATABASE_URL", "ATLAS_OILPRICE_AUTOMATION_APPROVED"]
        )
        + "\n",
        encoding="utf-8",
    )
    try:
        path.chmod(0o600)
    except OSError:
        pass
    print("Private local settings saved. Restart the app to load changes.")
