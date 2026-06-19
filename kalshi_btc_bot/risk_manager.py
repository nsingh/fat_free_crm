"""
Runtime risk checks applied before every order.

Guards:
  1. Daily loss limit  – abort if P&L is too negative for the day.
  2. Duplicate market  – don't enter a market we already have an open position in.
  3. Balance floor     – keep at least $5 in the account.
  4. Price feed health – refuse to trade on stale price data.
"""
import logging
from datetime import datetime, timezone

from . import config

log = logging.getLogger(__name__)

_MIN_BALANCE_CENTS = 500   # always keep $5 as a buffer


class RiskManager:
    def __init__(self) -> None:
        self._daily_realized_pnl_cents: int = 0
        self._open_tickers: set[str] = set()
        self._trade_date: str = ""

    # ── Daily loss tracking ────────────────────────────────────────────────

    def _reset_if_new_day(self) -> None:
        today = datetime.now(timezone.utc).strftime("%Y-%m-%d")
        if today != self._trade_date:
            self._trade_date = today
            self._daily_realized_pnl_cents = 0
            self._open_tickers.clear()
            log.info("New trading day %s: daily counters reset.", today)

    def record_fill(self, side: str, price_cents: int, contracts: int, settled: bool = False) -> None:
        """
        Call after an order is filled to update the daily P&L estimate.
        'settled' = True when we know the final outcome.
        """
        self._reset_if_new_day()
        if not settled:
            # Treat cost as a provisional loss until settlement resolves it.
            cost = price_cents * contracts
            self._daily_realized_pnl_cents -= cost
        else:
            # Winnings are credited back.
            self._daily_realized_pnl_cents += 100 * contracts  # full payout

    def record_market_open(self, ticker: str) -> None:
        self._open_tickers.add(ticker)

    def record_market_closed(self, ticker: str) -> None:
        self._open_tickers.discard(ticker)

    # ── Pre-trade checks ───────────────────────────────────────────────────

    def can_trade(
        self,
        ticker: str,
        price_cents: int,
        contracts: int,
        balance_cents: int,
        price_feed_age_seconds: float,
    ) -> tuple[bool, str]:
        """
        Return (True, "") if trade is allowed, or (False, reason) otherwise.
        """
        self._reset_if_new_day()

        if self._daily_realized_pnl_cents < -config.MAX_DAILY_LOSS_CENTS:
            return False, (
                f"Daily loss limit reached "
                f"(P&L {self._daily_realized_pnl_cents}¢ < -{config.MAX_DAILY_LOSS_CENTS}¢)"
            )

        if ticker in self._open_tickers:
            return False, f"Already have a position in {ticker}"

        cost = price_cents * contracts
        if balance_cents - cost < _MIN_BALANCE_CENTS:
            return False, (
                f"Insufficient balance after trade: "
                f"{balance_cents}¢ - {cost}¢ < {_MIN_BALANCE_CENTS}¢ buffer"
            )

        # Price feed must be fresh (< 15 seconds old)
        if price_feed_age_seconds > 15.0:
            return False, f"Price feed is stale ({price_feed_age_seconds:.1f}s old)"

        return True, ""
