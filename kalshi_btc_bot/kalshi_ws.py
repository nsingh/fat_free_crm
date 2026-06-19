"""
Real-time Kalshi WebSocket client.

Subscribes to the 'ticker' channel for a set of market tickers and
maintains an in-memory snapshot of the latest YES/NO prices.

Kalshi WebSocket protocol (v2)
──────────────────────────────
Connect to wss://api.elections.kalshi.com/trade-api/ws/v2 with RSA-signed
auth headers, then send subscription commands:

  { "id": 1, "cmd": "subscribe", "params": { "channels": ["ticker"], "market_tickers": ["KXBTC15M-..."] } }

Each 'ticker' message arrives as:
  { "type": "ticker", "msg": { "market_ticker": "...", "yes_bid": ..., "yes_ask": ..., ... } }
"""
import asyncio
import json
import logging
from collections import defaultdict
from threading import Lock

import websockets

from . import config
from .auth import make_ws_auth_headers

log = logging.getLogger(__name__)


class KalshiWebSocket:
    """
    Maintains live bid/ask snapshots for subscribed Kalshi markets.

    Thread-safe: background asyncio loop updates state; trading thread reads it.
    """

    def __init__(self) -> None:
        self._lock = Lock()
        # { ticker: {"yes_bid": int, "yes_ask": int, "no_bid": int, "no_ask": int} }
        self._snapshots: dict[str, dict] = defaultdict(dict)
        self._subscribed: set[str] = set()
        self._ws = None
        self._msg_id = 0
        self._running = False

    # ── Public interface ───────────────────────────────────────────────────

    def get_snapshot(self, ticker: str) -> dict | None:
        with self._lock:
            snap = self._snapshots.get(ticker)
            return dict(snap) if snap else None

    async def subscribe(self, tickers: list[str]) -> None:
        """Request a subscription for additional tickers."""
        new = [t for t in tickers if t not in self._subscribed]
        if not new or self._ws is None:
            return
        self._msg_id += 1
        msg = {
            "id": self._msg_id,
            "cmd": "subscribe",
            "params": {
                "channels": ["ticker"],
                "market_tickers": new,
            },
        }
        await self._ws.send(json.dumps(msg))
        self._subscribed.update(new)
        log.info("WS: subscribed to ticker channel for %s", new)

    async def unsubscribe(self, tickers: list[str]) -> None:
        if not tickers or self._ws is None:
            return
        self._msg_id += 1
        msg = {
            "id": self._msg_id,
            "cmd": "unsubscribe",
            "params": {
                "channels": ["ticker"],
                "market_tickers": tickers,
            },
        }
        await self._ws.send(json.dumps(msg))
        self._subscribed -= set(tickers)

    # ── Connection loop ────────────────────────────────────────────────────

    async def run(self) -> None:
        """Persistent WebSocket loop with auto-reconnect."""
        self._running = True
        backoff = 1
        while self._running:
            try:
                await self._connect()
                backoff = 1
            except Exception as exc:
                log.warning("Kalshi WS disconnected (%s); retry in %ds", exc, backoff)
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 60)

    async def _connect(self) -> None:
        ws_url = config.DEMO_WS_URL if config.USE_DEMO else config.PROD_WS_URL
        headers = make_ws_auth_headers()

        async with websockets.connect(ws_url, additional_headers=headers, ping_interval=20) as ws:
            self._ws = ws
            log.info("Kalshi WS connected to %s", ws_url)

            # Re-subscribe to previously known tickers after reconnect
            if self._subscribed:
                await self.subscribe(list(self._subscribed))

            async for raw in ws:
                self._handle(raw)

    def _handle(self, raw: str) -> None:
        try:
            msg = json.loads(raw)
        except json.JSONDecodeError:
            return

        msg_type = msg.get("type")

        if msg_type == "ticker":
            data = msg.get("msg", {})
            ticker = data.get("market_ticker")
            if not ticker:
                return
            with self._lock:
                self._snapshots[ticker].update({
                    "yes_bid": data.get("yes_bid"),
                    "yes_ask": data.get("yes_ask"),
                    "no_bid":  data.get("no_bid"),
                    "no_ask":  data.get("no_ask"),
                    "last_price": data.get("last_price"),
                    "volume":  data.get("volume"),
                })

        elif msg_type == "error":
            log.error("Kalshi WS error: %s", msg)

    def stop(self) -> None:
        self._running = False
