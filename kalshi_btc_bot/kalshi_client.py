"""
Authenticated REST client for the Kalshi Trade API v2.
"""
import logging
from datetime import datetime, timezone
from typing import Any

import requests

from . import config
from .auth import make_auth_headers

log = logging.getLogger(__name__)

_SESSION = requests.Session()
_SESSION.headers.update({"Accept": "application/json"})


def _base() -> str:
    return config.DEMO_BASE_URL if config.USE_DEMO else config.PROD_BASE_URL


def _request(
    method: str,
    path: str,
    params: dict | None = None,
    body: dict | None = None,
    authenticated: bool = True,
) -> Any:
    url = _base() + path
    headers = make_auth_headers(method, path) if authenticated else {}

    response = _SESSION.request(
        method,
        url,
        headers=headers,
        params=params,
        json=body,
        timeout=10,
    )

    if not response.ok:
        log.error("Kalshi API error %s %s → %s: %s", method, path, response.status_code, response.text)
        response.raise_for_status()

    return response.json()


# ── Market Discovery ───────────────────────────────────────────────────────

def get_event_markets(event_ticker: str) -> list[dict]:
    """Return all markets belonging to an event series."""
    data = _request("GET", f"/events/{event_ticker}", authenticated=False)
    return data.get("markets", [])


def get_open_btc15m_markets() -> list[dict]:
    """
    Return Kalshi BTC 15-minute markets that are currently open.
    Sorted by close_time ascending (soonest-to-expire first).
    """
    data = _request(
        "GET",
        "/markets",
        params={
            "event_ticker": config.BTC_15M_EVENT,
            "status": "open",
            "limit": 20,
        },
        authenticated=False,
    )
    markets = data.get("markets", [])
    now = datetime.now(timezone.utc)

    result = []
    for m in markets:
        close_raw = m.get("close_time") or m.get("expiration_time")
        if not close_raw:
            continue
        close_dt = datetime.fromisoformat(close_raw.replace("Z", "+00:00"))
        seconds_left = (close_dt - now).total_seconds()
        m["_seconds_left"] = seconds_left
        if seconds_left > 0:
            result.append(m)

    return sorted(result, key=lambda m: m["_seconds_left"])


def get_market(ticker: str) -> dict:
    return _request("GET", f"/markets/{ticker}", authenticated=False)


def get_orderbook(ticker: str, depth: int = 5) -> dict:
    return _request(
        "GET",
        f"/markets/{ticker}/orderbook",
        params={"depth": depth},
        authenticated=False,
    )


# ── Portfolio ──────────────────────────────────────────────────────────────

def get_balance() -> int:
    """Return available balance in cents."""
    data = _request("GET", "/portfolio/balance")
    return data.get("balance", 0)


def get_positions() -> list[dict]:
    data = _request("GET", "/portfolio/positions")
    return data.get("market_positions", [])


def get_fills(limit: int = 50) -> list[dict]:
    data = _request("GET", "/portfolio/fills", params={"limit": limit})
    return data.get("fills", [])


# ── Order Management ───────────────────────────────────────────────────────

def create_order(
    ticker: str,
    side: str,          # "yes" or "no"
    count: int,         # number of contracts (1 contract = 1 cent risk at price 99)
    price_cents: int,   # limit price in cents (1–99)
    action: str = "buy",
    client_order_id: str = "",
) -> dict:
    """
    Place a limit order.

    Kalshi prices contracts in cents on a 0–100 scale.  A YES contract at
    45 cents pays $1 if YES settles; you lose 45¢ if NO settles.
    """
    body: dict = {
        "ticker": ticker,
        "action": action,
        "side": side,
        "type": "limit",
        "count": count,
        "yes_price" if side == "yes" else "no_price": price_cents,
    }
    if client_order_id:
        body["client_order_id"] = client_order_id

    log.info("Placing order: %s", body)
    return _request("POST", "/portfolio/orders", body=body)


def cancel_order(order_id: str) -> dict:
    return _request("DELETE", f"/portfolio/orders/{order_id}")


def get_order(order_id: str) -> dict:
    return _request("GET", f"/portfolio/orders/{order_id}")
