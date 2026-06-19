"""
Kalshi BTC 15-minute prediction market trading bot.

Main loop
─────────
Every POLL_INTERVAL_SECONDS:
  1. Discover open KXBTC15M markets in the entry timing window.
  2. Fetch BTC candles from Coinbase.
  3. For each candidate market, get its orderbook.
  4. Run the momentum strategy to produce a TradeSignal.
  5. Run pre-trade risk checks.
  6. Submit a limit order to Kalshi.

The Coinbase price feed WebSocket and Kalshi market WebSocket run as
background asyncio tasks to keep data fresh between poll cycles.

Usage
─────
  python -m kalshi_btc_bot.main

Required env vars:
  KALSHI_API_KEY_ID          UUID from kalshi.com/account/settings
  KALSHI_PRIVATE_KEY_PATH    path to your RSA PEM file  (or KALSHI_PRIVATE_KEY_PEM)

Optional:
  KALSHI_DEMO=true           use demo environment (default: true)
  MAX_ORDER_CONTRACTS=10
  MAX_DAILY_LOSS_CENTS=5000
  MIN_EDGE_CENTS=7
  LOG_LEVEL=INFO
"""
import asyncio
import logging
import os
import time
import uuid
from datetime import datetime, timezone

from dotenv import load_dotenv

load_dotenv()

from . import config
from .kalshi_client import (
    cancel_order,
    create_order,
    get_balance,
    get_open_btc15m_markets,
    get_orderbook,
)
from .kalshi_ws import KalshiWebSocket
from .price_feed import PriceFeed, fetch_candles
from .risk_manager import RiskManager
from .strategy import generate_signal

logging.basicConfig(
    level=getattr(logging, config.LOG_LEVEL, logging.INFO),
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
log = logging.getLogger("kalshi_bot")


# ── Helpers ────────────────────────────────────────────────────────────────

def _filter_entry_candidates(markets: list[dict]) -> list[dict]:
    """Keep only markets within the timing window for entry."""
    return [
        m for m in markets
        if config.ENTRY_MIN_SECONDS_REMAINING
        <= m["_seconds_left"]
        <= config.ENTRY_MAX_SECONDS_REMAINING
    ]


def _log_status(markets: list[dict], balance: int) -> None:
    log.info(
        "Status: balance=$%.2f  open_markets=%d  env=%s",
        balance / 100,
        len(markets),
        "DEMO" if config.USE_DEMO else "LIVE",
    )


# ── Trading logic ──────────────────────────────────────────────────────────

async def trading_loop(
    price_feed: PriceFeed,
    ws_client: KalshiWebSocket,
    risk: RiskManager,
) -> None:
    """
    Core async loop: scan markets, evaluate signals, execute trades.
    """
    while True:
        cycle_start = time.time()

        try:
            # 1. Discover eligible markets
            all_markets  = get_open_btc15m_markets()
            candidates   = _filter_entry_candidates(all_markets)
            balance      = get_balance()
            _log_status(all_markets, balance)

            # 2. Subscribe to WebSocket tickers for live price tracking
            tickers = [m["ticker"] for m in candidates]
            if tickers:
                await ws_client.subscribe(tickers)

            # 3. Fetch BTC candles (shared across all markets this cycle)
            candles = fetch_candles(
                granularity=config.CANDLE_GRANULARITY,
                limit=config.CANDLE_LOOKBACK,
            )
            price_age = time.time() - price_feed.latest_timestamp

            for market in candidates:
                ticker       = market["ticker"]
                seconds_left = market["_seconds_left"]

                log.info(
                    "Evaluating %s (%.0fs remaining, BTC=$%.2f)",
                    ticker, seconds_left, price_feed.latest_price or 0.0,
                )

                # 4. Get orderbook – prefer WebSocket snapshot; fall back to REST
                ws_snap = ws_client.get_snapshot(ticker)
                if ws_snap and ws_snap.get("yes_bid") is not None:
                    # Build a minimal orderbook dict from WS snapshot
                    orderbook = {
                        "orderbook": {
                            "yes": [[ws_snap["yes_bid"], 100]],
                            "no":  [[ws_snap["no_bid"],  100]],
                        }
                    }
                else:
                    orderbook = get_orderbook(ticker, depth=5)

                # 5. Strategy
                signal = generate_signal(ticker, candles, orderbook, balance)
                if signal is None:
                    log.info("No signal for %s.", ticker)
                    continue

                log.info(
                    "Signal: %s %s @ %d¢ × %d contracts  edge=%.1f%%",
                    signal.side.upper(), ticker,
                    signal.price_cents, signal.contracts, signal.edge_pct,
                )

                # 6. Risk check
                ok, reason = risk.can_trade(
                    ticker=ticker,
                    price_cents=signal.price_cents,
                    contracts=signal.contracts,
                    balance_cents=balance,
                    price_feed_age_seconds=price_age,
                )
                if not ok:
                    log.warning("Risk block for %s: %s", ticker, reason)
                    continue

                # 7. Execute
                client_id = str(uuid.uuid4())[:8]
                try:
                    resp = create_order(
                        ticker=ticker,
                        side=signal.side,
                        count=signal.contracts,
                        price_cents=signal.price_cents,
                        client_order_id=client_id,
                    )
                    order_id = resp.get("order", {}).get("order_id", "?")
                    log.info("Order submitted: %s → order_id=%s", ticker, order_id)
                    risk.record_market_open(ticker)
                    risk.record_fill(
                        side=signal.side,
                        price_cents=signal.price_cents,
                        contracts=signal.contracts,
                    )
                except Exception as exc:
                    log.error("Order failed for %s: %s", ticker, exc)

        except Exception as exc:
            log.exception("Unexpected error in trading loop: %s", exc)

        # Sleep until next cycle
        elapsed = time.time() - cycle_start
        sleep_for = max(0, config.POLL_INTERVAL_SECONDS - elapsed)
        log.debug("Cycle complete in %.1fs; sleeping %.1fs.", elapsed, sleep_for)
        await asyncio.sleep(sleep_for)


# ── Entry point ────────────────────────────────────────────────────────────

async def main() -> None:
    log.info("=" * 60)
    log.info("Kalshi BTC 15-min Trading Bot starting")
    log.info("Environment: %s", "DEMO" if config.USE_DEMO else "LIVE")
    log.info("Event series: %s", config.BTC_15M_EVENT)
    log.info("Max daily loss: $%.2f", config.MAX_DAILY_LOSS_CENTS / 100)
    log.info("=" * 60)

    if not config.KALSHI_API_KEY_ID:
        log.error(
            "KALSHI_API_KEY_ID is not set. "
            "Create an API key at kalshi.com/account/settings and set the env var."
        )
        return

    price_feed = PriceFeed()
    ws_client  = KalshiWebSocket()
    risk       = RiskManager()

    # Start background tasks
    price_task  = asyncio.create_task(price_feed.run(), name="price-feed")
    ws_task     = asyncio.create_task(ws_client.run(),  name="kalshi-ws")

    # Give feeds a moment to connect before first trade cycle
    await asyncio.sleep(3)

    try:
        await trading_loop(price_feed, ws_client, risk)
    except asyncio.CancelledError:
        log.info("Bot shutting down.")
    finally:
        price_feed.stop()
        ws_client.stop()
        price_task.cancel()
        ws_task.cancel()
        await asyncio.gather(price_task, ws_task, return_exceptions=True)
        log.info("Shutdown complete.")


if __name__ == "__main__":
    asyncio.run(main())
