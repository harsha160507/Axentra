"""Cross-bank tokens: HMAC-SHA256(K_join, account_id), hex, first 32 chars (B5.1). Phase 4.

K_join is held by both banks only. The matching service never holds it.
"""
from __future__ import annotations

TOKEN_HEX_CHARS = 32
KEY_ENV = "AXENTRA_JOIN_KEY"           # demo key from the environment; never committed


def tokenize(account_id: str, key: bytes) -> str:
    raise NotImplementedError("phase 4: tokens")


def join_key() -> bytes:
    """Read K_join from AXENTRA_JOIN_KEY (hex or utf-8, >= 32 bytes); fail if missing or short."""
    raise NotImplementedError("phase 4: tokens")
