# Binance Futures Testnet Trading Bot

A small, structured Python application for placing **MARKET**, **LIMIT**, and
**STOP (stop-limit)** orders on **Binance USDT-M Futures Testnet**, with a
scriptable CLI, a guided interactive CLI, a lightweight web UI, structured
logging, and input/error handling.

> ⚠️ **Testnet only.** This project is hard-configured against
> `https://testnet.binancefuture.com`. Do not point it at Binance production
> endpoints without a thorough independent review — it is a learning/demo
> project, not production trading infrastructure.

---

## Project structure

```
trading_bot/
  bot/
    __init__.py
    client.py         # Binance REST client wrapper (signing, HTTP, errors)
    orders.py          # Order placement orchestration (validation + client)
    validators.py       # Input validation (symbol/side/type/qty/price)
    logging_config.py    # Rotating file logger setup
  ui/
    app.py              # Lightweight Streamlit UI
  cli.py                 # CLI entry point (direct + interactive modes)
  logs/                  # trading_bot.log written here at runtime
  requirements.txt
  .env.example
  README.md
```

**Layering:** `cli.py` and `ui/app.py` are both thin presentation layers.
Neither talks to Binance directly — they call `bot.orders.OrderManager`,
which validates input via `bot.validators` and then calls `bot.client`
(the only module that knows about HTTP/signing). This means the same
validation and business logic backs both the CLI and the UI.

---

## 1. Generate Testnet API credentials

1. Go to **https://testnet.binancefuture.com**.
2. Log in with a GitHub account (the testnet uses GitHub OAuth, not a
   regular Binance account).
3. Once logged in, find the **API Key** section on the testnet site
   (usually in the account/profile area) and generate a new HMAC API
   key/secret pair.
4. Copy the **API Key** and **Secret Key** — the secret is only shown once.
5. The testnet also gives you a virtual USDT-M futures balance automatically
   for placing test orders.

---

## 2. Setup

Requires **Python 3.9+**.

```bash
cd trading_bot

# (recommended) create a virtual environment
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# install dependencies
pip install -r requirements.txt

# configure credentials
cp .env.example .env
# then edit .env and paste in your BINANCE_API_KEY / BINANCE_API_SECRET
```

`.env` is loaded automatically by both the CLI and the UI via `python-dotenv`.
It is already excluded via `.gitignore` — never commit real API keys.

---

## 3. Running — CLI (direct / scriptable mode)

```bash
# Market order
python cli.py order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.01

# Limit order
python cli.py order --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.01 --price 65000

# Stop-limit order (triggers a LIMIT sell of 0.01 BTC at 60000 once price hits 60500)
python cli.py order --symbol BTCUSDT --side SELL --type STOP --quantity 0.01 --price 60000 --stop-price 60500

# Optional: override time-in-force (default GTC)
python cli.py order --symbol BTCUSDT --side BUY --type LIMIT --quantity 0.01 --price 50000 --time-in-force IOC
```

Each run prints:
- an **order request summary** (what is about to be sent)
- the **order response** (`orderId`, `status`, `executedQty`, `avgPrice`, etc.)
- a clear **success / failure** message

Exit code is `0` on success and `1` on any validation, API, or network error
— useful if you wrap this in scripts/CI.

---

## 4. Running — CLI (guided interactive mode)

Run with no arguments, or explicitly with `interactive`:

```bash
python cli.py
# or
python cli.py interactive
```

This walks you through symbol / side / order type / quantity / price /
stop price with prompts, default values, and inline validation messages
(e.g. rejecting a non-numeric quantity or a missing price on a LIMIT order
before anything is sent). You get an order summary and a **confirmation
prompt** before anything is submitted, and you can place multiple orders
in one session.

---

## 5. Running — lightweight Web UI

A small Streamlit UI is included for point-and-click order placement:

```bash
streamlit run ui/app.py
```

This opens a browser form (symbol, side, order type, quantity, price,
stop price as applicable) that calls the exact same `OrderManager` used by
the CLI, and displays the request/response/success-or-failure in the page.

---

## 6. Order types supported

| Type   | Required fields                         | Notes                                                   |
|--------|------------------------------------------|-----------------------------------------------------------|
| MARKET | symbol, side, quantity                   | Executes immediately at best available price              |
| LIMIT  | symbol, side, quantity, price            | Executes at price or better; `timeInForce` defaults to GTC |
| STOP   | symbol, side, quantity, price, stop_price | Stop-limit: triggers a LIMIT order once market hits `stop_price` (Binance Futures `type=STOP`) |

STOP was chosen as the required third order type because it maps directly
onto a single native Binance Futures order type (`STOP`), unlike OCO (which
Binance Futures handles differently from spot) or TWAP/Grid (which are
client-side algorithms built from many orders, out of scope for this demo).
The code is structured so an OCO/TWAP/Grid strategy could be added as a new
function in `bot/orders.py` that issues multiple `client.place_order()`
calls without touching `client.py`.

---

## 7. Logging

All API requests, responses, and errors are logged to `logs/trading_bot.log`
(rotating, 5 backups x 2MB) via `bot/logging_config.py`. API signatures are
redacted in the log. Console output only shows warnings/errors by default —
detailed request/response tracing lives in the log file so the CLI/UI stay
readable.

---

## 8. Error handling

- **Invalid input** (bad symbol format, non-numeric quantity, missing price
  on a LIMIT/STOP order, etc.) is caught by `bot/validators.py` and reported
  before any network call is made.
- **API errors** (e.g. insufficient testnet balance, invalid symbol,
  rate limits) raise `BinanceAPIError` with the exchange's error code/message.
- **Network failures** (timeouts, DNS issues, connection errors) raise
  `BinanceNetworkError`.
- Both CLI and UI catch these distinctly and print/display a clear message
  rather than a raw stack trace; full details are always in the log file.

---

## 9. Assumptions

- "USDT-M Futures Testnet" refers to `https://testnet.binancefuture.com`
  and its `/fapi/v1` REST endpoints (not the COIN-M or Spot testnets).
- Only HMAC (API key + secret) authentication is used — Ed25519/RSA key
  auth is not implemented.
- Orders use `timeInForce=GTC` by default for LIMIT/STOP orders, overridable
  via `--time-in-force`.
- `quantity`/`price`/`stop_price` are accepted as plain decimals typed by
  the user; this project does not fetch and enforce per-symbol
  `LOT_SIZE`/`PRICE_FILTER` exchange rules from `exchangeInfo` — if you
  submit a size/price that violates a symbol's filters, Binance will reject
  it with a descriptive API error, which the app surfaces to you as-is.
- No order-cancellation or position-management UI is built beyond what's
  exposed on `BinanceFuturesClient` (`get_order`, `cancel_order`) — the
  CLI/UI focus on order placement per the brief.
- Direct REST calls (via `requests`) were used instead of `python-binance`
  to keep the dependency surface small and make the signing/error-handling
  logic fully visible and easy to audit in `bot/client.py`.

---

## 10. Quick smoke test

Once your `.env` is set up, this confirms everything is wired correctly:

```bash
python cli.py order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
```

Check `logs/trading_bot.log` afterward to see the exact request/response
that was logged.
