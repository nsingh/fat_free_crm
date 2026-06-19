"""
Configuration for the Kalshi BTC 15-minute prediction market trading bot.

Set credentials via environment variables or a .env file.
"""
import os

# ── Kalshi API ─────────────────────────────────────────────────────────────
# Which environment to target
USE_DEMO: bool = os.getenv("KALSHI_DEMO", "true").lower() == "true"

PROD_BASE_URL = "https://api.elections.kalshi.com/trade-api/v2"
DEMO_BASE_URL = "https://demo-api.kalshi.co/trade-api/v2"

PROD_WS_URL = "wss://api.elections.kalshi.com/trade-api/ws/v2"
DEMO_WS_URL = "wss://demo-api.kalshi.co/trade-api/ws/v2"

# Credentials – must be set before running the bot
KALSHI_API_KEY_ID: str = os.getenv("KALSHI_API_KEY_ID", "")
KALSHI_PRIVATE_KEY_PATH: str = os.getenv("KALSHI_PRIVATE_KEY_PATH", "kalshi_private_key.pem")
# Alternative: inline PEM (takes precedence over file path when set)
KALSHI_PRIVATE_KEY_PEM: str = os.getenv("KALSHI_PRIVATE_KEY_PEM", "")

# ── Price Feed ─────────────────────────────────────────────────────────────
# Coinbase Exchange (public, no auth required) – same feed Kalshi settles against
COINBASE_REST_URL = "https://api.exchange.coinbase.com"
BTC_PRODUCT_ID = "BTC-USD"
CANDLE_GRANULARITY = 60          # seconds per candle
CANDLE_LOOKBACK = 20             # number of 1-minute candles to fetch

# ── Market Selection ───────────────────────────────────────────────────────
BTC_15M_EVENT = "KXBTC15M"      # Kalshi event series ticker for 15-min BTC

# Trade entry window: only enter a market when it has between MIN and MAX
# seconds remaining before expiry.  Too early = noisy; too late = stale book.
ENTRY_MIN_SECONDS_REMAINING = 180   # 3 minutes
ENTRY_MAX_SECONDS_REMAINING = 540   # 9 minutes

# ── Strategy Thresholds ────────────────────────────────────────────────────
# Minimum required edge (our prob - market price) before placing an order
MIN_EDGE_CENTS = int(os.getenv("MIN_EDGE_CENTS", "7"))   # 7 cents on a 100-cent scale

# Momentum: look-back window used to estimate directional bias
MOMENTUM_SHORT_WINDOW = 3   # minutes (recent trend)
MOMENTUM_LONG_WINDOW  = 10  # minutes (baseline)

# Maximum YES/NO price we are willing to pay (caps our risk-per-contract)
MAX_YES_PRICE = 72   # cents
MAX_NO_PRICE  = 72   # cents

# ── Risk Management ────────────────────────────────────────────────────────
MAX_ORDER_CONTRACTS = int(os.getenv("MAX_ORDER_CONTRACTS", "10"))
MAX_DAILY_LOSS_CENTS = int(os.getenv("MAX_DAILY_LOSS_CENTS", "5000"))   # $50
KELLY_FRACTION = 0.20   # use 20% of full Kelly to reduce variance

# ── Operational ────────────────────────────────────────────────────────────
POLL_INTERVAL_SECONDS = 30          # how often to scan for new markets
LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
