"""
Trading strategy for Kalshi BTC 15-minute prediction markets.

Signal: volatility-normalized momentum measured on 1-minute BTC candles.

The market asks: "Will BTC price be higher at expiry than at window open?"
  YES pays $1 if price is higher; NO pays $1 if price is lower.

Decision pipeline
─────────────────
1. Compute 1-minute log returns from recent candles.
2. Calculate a Z-score: how many σ is recent momentum above historical?
3. Map Z-score through a sigmoid to get YES probability.
4. Read the best bid/ask from the Kalshi orderbook.
5. Compute edge = our_prob − market_ask_price.
6. Size via fractional Kelly criterion.
7. Return a TradeSignal or None.

Volatility normalization matters because BTC at $67k has tiny % moves
that are nonetheless large in absolute terms.  The Z-score adapts
automatically to current market volatility.
"""
import logging
import math
from dataclasses import dataclass

from . import config
from .price_feed import Candle

log = logging.getLogger(__name__)


@dataclass
class TradeSignal:
    ticker: str
    side: str           # "yes" or "no"
    price_cents: int    # limit price we are willing to pay
    contracts: int      # number of contracts
    edge_pct: float     # edge in percentage points
    z_score: float      # momentum Z-score (diagnostic)


def _log_returns(candles: list[Candle]) -> list[float]:
    """Compute 1-minute log returns from a sequence of candles."""
    returns = []
    for i in range(1, len(candles)):
        prev_c = candles[i - 1].close
        curr_c = candles[i].close
        if prev_c > 0:
            returns.append(math.log(curr_c / prev_c))
    return returns


def _sigmoid(x: float) -> float:
    """Standard logistic function mapping ℝ → (0, 1)."""
    return 1.0 / (1.0 + math.exp(-x))


def implied_probability(candles: list[Candle]) -> tuple[float, float] | None:
    """
    Map recent BTC momentum to a YES win probability.

    Uses a Z-score of short-term mean return vs. historical mean return,
    normalized by historical standard deviation.  This makes the signal
    scale-invariant: a 0.05% move in a quiet market is just as meaningful
    as a 0.05% move in a volatile one, and both are correctly weighted.

    Returns None when there are insufficient candles.
    """
    min_candles = config.MOMENTUM_LONG_WINDOW + 2
    if len(candles) < min_candles:
        log.debug("Insufficient candles (%d < %d).", len(candles), min_candles)
        return None

    returns = _log_returns(candles)
    if len(returns) < config.MOMENTUM_LONG_WINDOW:
        return None

    # Recent window vs. historical baseline
    recent  = returns[-config.MOMENTUM_SHORT_WINDOW:]
    history = returns[-config.MOMENTUM_LONG_WINDOW : -config.MOMENTUM_SHORT_WINDOW]

    if not history:
        return None

    mu_hist  = sum(history) / len(history)
    var_hist = sum((r - mu_hist) ** 2 for r in history) / len(history)
    sigma    = math.sqrt(var_hist)

    # Minimum sigma prevents Z-score explosion during very quiet/uniform periods.
    # Real BTC 1-min data always has some noise; this only guards synthetic edge cases.
    sigma = max(sigma, 1e-5)

    mu_recent = sum(recent) / len(recent)
    z_score   = (mu_recent - mu_hist) / sigma

    # Clamp Z-score to [-6, 6] to keep sigmoid finite and avoid overconfidence
    z_score = max(-6.0, min(6.0, z_score))

    # sigmoid(z): z=2 → 88%, z=1 → 73%, z=0 → 50%, z=-1 → 27%
    prob = _sigmoid(z_score)

    log.debug(
        "μ_recent=%.5f μ_hist=%.5f σ=%.5f z=%.2f → YES_prob=%.3f",
        mu_recent, mu_hist, sigma, z_score, prob,
    )
    return prob, z_score   # return both for logging


def _best_prices(orderbook: dict) -> tuple[int, int]:
    """
    Extract the best (lowest) ask prices for YES and NO from a Kalshi orderbook.

    Kalshi's orderbook structure:
      { "orderbook": { "yes": [[price, size], ...], "no": [[price, size], ...] } }

    The 'yes' list contains YES bids (descending); 'no' list contains NO bids
    (descending).  Since YES + NO prices sum to 100 at any level:
      best YES ask  = 100 − best NO bid
      best NO ask   = 100 − best YES bid
    """
    ob        = orderbook.get("orderbook", {})
    yes_bids  = ob.get("yes", [])
    no_bids   = ob.get("no",  [])

    best_yes_bid = yes_bids[0][0] if yes_bids else 50
    best_no_bid  = no_bids[0][0]  if no_bids  else 50

    return 100 - best_no_bid, 100 - best_yes_bid   # (yes_ask, no_ask)


def _kelly_contracts(probability: float, price_cents: int, balance_cents: int) -> int:
    """
    Number of contracts from fractional Kelly criterion.

      full_kelly = (p·win − q·loss) / win
    where win = 100 − price_cents, loss = price_cents.

    We apply KELLY_FRACTION to reduce variance.
    """
    p    = probability
    q    = 1.0 - p
    win  = 100 - price_cents
    loss = price_cents

    if win <= 0:
        return 0

    full_kelly = (p * win - q * loss) / win
    if full_kelly <= 0:
        return 0

    bet_cents = config.KELLY_FRACTION * full_kelly * balance_cents
    contracts = int(bet_cents / price_cents)
    return max(0, min(contracts, config.MAX_ORDER_CONTRACTS))


def generate_signal(
    ticker: str,
    candles: list[Candle],
    orderbook: dict,
    balance_cents: int,
) -> TradeSignal | None:
    """
    Core signal generator.  Returns a TradeSignal or None if no trade is warranted.
    """
    result = implied_probability(candles)
    if result is None:
        return None
    prob, z_score = result

    yes_ask, no_ask = _best_prices(orderbook)
    log.debug("Orderbook: YES ask=%d  NO ask=%d", yes_ask, no_ask)

    # Edge for each side (positive = market is cheap on that side)
    yes_edge = prob - yes_ask / 100.0
    no_edge  = (1.0 - prob) - no_ask / 100.0

    if yes_edge >= no_edge:
        side, edge, ask = "yes", yes_edge, yes_ask
        side_prob = prob
    else:
        side, edge, ask = "no", no_edge, no_ask
        side_prob = 1.0 - prob

    min_edge = config.MIN_EDGE_CENTS / 100.0
    if edge < min_edge:
        log.debug("Edge %.1f%% below minimum %.1f%%; skipping.", edge * 100, min_edge * 100)
        return None

    # Price caps prevent overpaying on high-confidence but illiquid markets
    cap = config.MAX_YES_PRICE if side == "yes" else config.MAX_NO_PRICE
    if ask > cap:
        log.debug("%s ask %d > cap %d; skipping.", side.upper(), ask, cap)
        return None

    contracts = _kelly_contracts(side_prob, ask, balance_cents)
    if contracts == 0:
        log.debug("Kelly sizing returned 0 contracts.")
        return None

    return TradeSignal(
        ticker=ticker,
        side=side,
        price_cents=ask,
        contracts=contracts,
        edge_pct=round(edge * 100, 2),
        z_score=round(z_score, 2),
    )
