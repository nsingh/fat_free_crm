"""
BTC price feed sourced from Coinbase Exchange (public REST + WebSocket).
Coinbase is the same feed Kalshi uses for settlement.
"""
import asyncio
import json
import logging
import time
from dataclasses import dataclass, field
from datetime import datetime, timezone
from threading import Lock

import requests
import websockets

from . import config

log = logging.getLogger(__name__)

COINBASE_REST = config.COINBASE_REST_URL
PRODUCT_ID    = config.BTC_PRODUCT_ID


# ── Candle / Price data ────────────────────────────────────────────────────

@dataclass
class Candle:
    time: datetime
    low:  float
    high: float
    open: float
    close: float
    volume: float


def fetch_candles(granularity: int = 60, limit: int = 20) -> list[Candle]:
    """
    Fetch recent 1-minute OHLCV candles from Coinbase Exchange.
    Returns candles ordered oldest → newest.
    """
    url = f"{COINBASE_REST}/products/{PRODUCT_ID}/candles"
    resp = requests.get(url, params={"granularity": granularity}, timeout=8)
    resp.raise_for_status()

    raw = resp.json()   # [[time, low, high, open, close, volume], ...]
    candles = [
        Candle(
            time=datetime.fromtimestamp(row[0], tz=timezone.utc),
            low=float(row[1]),
            high=float(row[2]),
            open=float(row[3]),
            close=float(row[4]),
            volume=float(row[5]),
        )
        for row in raw
    ]
    # Coinbase returns newest-first; reverse so index 0 = oldest
    candles.sort(key=lambda c: c.time)
    return candles[-limit:]


def fetch_spot_price() -> float:
    """Return the latest BTC-USD mid price."""
    url = f"{COINBASE_REST}/products/{PRODUCT_ID}/ticker"
    resp = requests.get(url, timeout=5)
    resp.raise_for_status()
    data = resp.json()
    return float(data["price"])


# ── Real-time WebSocket feed ───────────────────────────────────────────────

class PriceFeed:
    """
    Maintains a live BTC spot price by subscribing to Coinbase's
    public ticker WebSocket channel.

    Usage (in an asyncio context):
        feed = PriceFeed()
        asyncio.create_task(feed.run())
        price = feed.latest_price
    """

    COINBASE_WS = "wss://advanced-trade-api.coinbase.com/ws/public"

    def __init__(self) -> None:
        self._lock = Lock()
        self._latest_price: float = 0.0
        self._latest_ts: float = 0.0
        self._running = False

    @property
    def latest_price(self) -> float:
        with self._lock:
            return self._latest_price

    @property
    def latest_timestamp(self) -> float:
        with self._lock:
            return self._latest_ts

    def is_stale(self, max_age_seconds: float = 10.0) -> bool:
        return (time.time() - self.latest_timestamp) > max_age_seconds

    async def run(self) -> None:
        """Maintain a persistent WebSocket connection with auto-reconnect."""
        self._running = True
        backoff = 1
        while self._running:
            try:
                await self._connect()
                backoff = 1
            except Exception as exc:
                log.warning("PriceFeed WebSocket disconnected (%s); retrying in %ds", exc, backoff)
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, 60)

    async def _connect(self) -> None:
        subscribe_msg = json.dumps({
            "type": "subscribe",
            "product_ids": [PRODUCT_ID],
            "channel": "ticker",
        })

        async with websockets.connect(self.COINBASE_WS, ping_interval=20) as ws:
            await ws.send(subscribe_msg)
            log.info("PriceFeed: subscribed to Coinbase ticker for %s", PRODUCT_ID)

            async for raw in ws:
                msg = json.loads(raw)
                if msg.get("channel") != "ticker":
                    continue
                for event in msg.get("events", []):
                    for tick in event.get("tickers", []):
                        price_str = tick.get("price")
                        if price_str:
                            with self._lock:
                                self._latest_price = float(price_str)
                                self._latest_ts = time.time()

    def stop(self) -> None:
        self._running = False
