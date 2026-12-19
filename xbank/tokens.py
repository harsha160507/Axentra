"""Cross-bank tokens: HMAC-SHA256(K_join, account_id), hex, first 32 chars (B5.1). Phase 4.

K_join is held by both banks only. The matching service never holds it.
"""
from __future__ import annotations

import hashlib
import hmac
import os
from pathlib import Path

TOKEN_HEX_CHARS = 32
KEY_ENV = "AXENTRA_JOIN_KEY"           # demo key from the environment; never committed
MIN_KEY_BYTES = 32
ENV_FILE = Path(__file__).resolve().parents[1] / ".env"


def tokenize(account_id: str, key: bytes) -> str:
    return hmac.new(key, str(account_id).encode("utf-8"), hashlib.sha256).hexdigest()[:TOKEN_HEX_CHARS]


def tokenize_many(ids, key: bytes) -> dict:
    """{id: token} for each distinct id (one HMAC per id)."""
    return {i: tokenize(i, key) for i in dict.fromkeys(ids)}


def _parse_key(raw: str) -> bytes:
    raw = raw.strip()
    try:
        key = bytes.fromhex(raw)
    except ValueError:
        key = raw.encode("utf-8")
    if len(key) < MIN_KEY_BYTES:
        raise ValueError(f"{KEY_ENV} must be at least {MIN_KEY_BYTES} bytes (got {len(key)})")
    return key


def join_key() -> bytes:
    """Read K_join from AXENTRA_JOIN_KEY (hex or utf-8, >= 32 bytes); fail if missing or short."""
    raw = os.environ.get(KEY_ENV)
    if not raw:
        raise KeyError(f"{KEY_ENV} is not set (see .env.example)")
    return _parse_key(raw)


def env_file_key(path: Path = ENV_FILE) -> bytes | None:
    """K_join from a local .env file (KEY=value lines), or None when absent or empty."""
    if not path.exists():
        return None
    for line in path.read_text(encoding="utf-8").splitlines():
        name, sep, value = line.partition("=")
        if sep and name.strip() == KEY_ENV and value.strip():
            return _parse_key(value)
    return None
