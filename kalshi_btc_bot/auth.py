"""
Kalshi API authentication using RSA-PSS request signing.

Every authenticated request must include three headers:
  KALSHI-ACCESS-KEY       : your API key UUID
  KALSHI-ACCESS-TIMESTAMP : current UTC time in milliseconds
  KALSHI-ACCESS-SIGNATURE : base64(RSA-PSS-SHA256(ts + METHOD + /trade-api/v2 + path))

The private key must be the one whose public counterpart was uploaded to
https://kalshi.com/account/settings.
"""
import base64
import time
from pathlib import Path

from cryptography.hazmat.primitives import hashes, serialization
from cryptography.hazmat.primitives.asymmetric import padding
from cryptography.hazmat.primitives.asymmetric.rsa import RSAPrivateKey

from . import config


def _load_private_key() -> RSAPrivateKey:
    if config.KALSHI_PRIVATE_KEY_PEM:
        pem_bytes = config.KALSHI_PRIVATE_KEY_PEM.encode()
    else:
        path = Path(config.KALSHI_PRIVATE_KEY_PATH)
        if not path.exists():
            raise FileNotFoundError(
                f"Kalshi private key not found at '{path}'. "
                "Set KALSHI_PRIVATE_KEY_PATH or KALSHI_PRIVATE_KEY_PEM."
            )
        pem_bytes = path.read_bytes()

    key = serialization.load_pem_private_key(pem_bytes, password=None)
    if not isinstance(key, RSAPrivateKey):
        raise TypeError("Kalshi requires an RSA private key.")
    return key


# Load once at module import so the file is only read once.
_PRIVATE_KEY: RSAPrivateKey | None = None


def get_private_key() -> RSAPrivateKey:
    global _PRIVATE_KEY
    if _PRIVATE_KEY is None:
        _PRIVATE_KEY = _load_private_key()
    return _PRIVATE_KEY


def make_auth_headers(method: str, path: str) -> dict[str, str]:
    """
    Build the three authentication headers for a Kalshi REST request.

    Args:
        method: HTTP verb in uppercase, e.g. "GET" or "POST".
        path:   URL path *after* the base URL, starting with '/'.
                e.g. "/markets/KXBTC15M-24DEC0900"
    """
    if not config.KALSHI_API_KEY_ID:
        raise ValueError("KALSHI_API_KEY_ID env var is not set.")

    ts_ms = str(int(time.time() * 1000))

    # Canonical message: timestamp + METHOD + full path including /trade-api/v2
    full_path = f"/trade-api/v2{path}"
    message = f"{ts_ms}{method.upper()}{full_path}".encode()

    signature = get_private_key().sign(
        message,
        padding.PSS(
            mgf=padding.MGF1(hashes.SHA256()),
            salt_length=32,   # digest length for SHA-256 (EMSA-PSS standard)
        ),
        hashes.SHA256(),
    )

    return {
        "KALSHI-ACCESS-KEY": config.KALSHI_API_KEY_ID,
        "KALSHI-ACCESS-TIMESTAMP": ts_ms,
        "KALSHI-ACCESS-SIGNATURE": base64.b64encode(signature).decode(),
        "Content-Type": "application/json",
    }


def make_ws_auth_headers() -> dict[str, str]:
    """Auth headers for the WebSocket upgrade request (path = /trade-api/ws/v2)."""
    ts_ms = str(int(time.time() * 1000))
    full_path = "/trade-api/ws/v2"
    message = f"{ts_ms}GET{full_path}".encode()

    signature = get_private_key().sign(
        message,
        padding.PSS(
            mgf=padding.MGF1(hashes.SHA256()),
            salt_length=32,
        ),
        hashes.SHA256(),
    )

    return {
        "KALSHI-ACCESS-KEY": config.KALSHI_API_KEY_ID,
        "KALSHI-ACCESS-TIMESTAMP": ts_ms,
        "KALSHI-ACCESS-SIGNATURE": base64.b64encode(signature).decode(),
    }
