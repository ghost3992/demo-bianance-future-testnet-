# Binance Futures Testnet Trading Bot

A Python CLI application for placing **MARKET**, **LIMIT**, and **STOP_LIMIT** orders on [Binance Futures Testnet](https://testnet.binancefuture.com) (USDT-M).

## Features

- **Three order types**: MARKET, LIMIT, and STOP_LIMIT (bonus)
- **Both sides**: BUY and SELL
- **Rich CLI output**: colored panels, tables, and status messages via [Typer](https://typer.tiangolo.com/) + [Rich](https://rich.readthedocs.io/)
- **Input validation**: symbol, side, type, quantity, price — all validated before API call
- **Structured logging**: rotating log file (DEBUG) + console output (INFO)
- **Error handling**: API errors, network failures, invalid input — all handled gracefully with retries on transient network issues
- **Utility commands**: `balance` to check account, `info` to view symbol trading rules

## Project Structure

```
trading_bot/
├── bot/
│   ├── __init__.py          # Package init
│   ├── client.py            # Binance API client (signing, retries, logging)
│   ├── orders.py            # Order placement logic (MARKET / LIMIT / STOP_LIMIT)
│   ├── validators.py        # Input validation functions
│   └── logging_config.py    # Dual-output logging configuration
├── logs/                    # Log files (auto-created)
│   └── trading_bot.log
├── cli.py                   # CLI entry point (Typer)
├── requirements.txt
├── .env.example
└── README.md
```

## Setup

### 1. Prerequisites

- Python 3.9+
- A [Binance Futures Testnet](https://testnet.binancefuture.com) account with API credentials

### 2. Clone & install

```bash
git clone <repo-url>
cd trading_bot

# Create virtual environment
python -m venv venv

# Activate (Windows)
venv\Scripts\activate

# Activate (macOS/Linux)
source venv/bin/activate

# Install dependencies
pip install -r requirements.txt
```

### 3. Configure credentials

Copy the example env file and fill in your API keys:

```bash
cp .env.example .env
```

Edit `.env`:

```
BINANCE_TESTNET_API_KEY=your_api_key_here
BINANCE_TESTNET_API_SECRET=your_api_secret_here
```

> **Note**: Never commit `.env` to version control.

## Usage

### Place a MARKET order

```bash
python cli.py order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001
```

### Place a LIMIT order

```bash
python cli.py order --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 100000
```

### Place a STOP_LIMIT order (bonus)

```bash
python cli.py order --symbol ETHUSDT --side SELL --type STOP_LIMIT \
    --quantity 0.01 --price 2400 --stop-price 2450
```

### Skip confirmation prompt

Add `--yes` or `-y` to skip the "Place this order?" confirmation:

```bash
python cli.py order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001 --yes
```

### Check account balances

```bash
python cli.py balance
```

### View symbol trading rules

```bash
python cli.py info --symbol BTCUSDT
```

### Help

```bash
python cli.py --help
python cli.py order --help
```

## Logging

All API requests, responses, and errors are logged to `logs/trading_bot.log`.

- **Console**: INFO level — shows key actions and results
- **Log file**: DEBUG level — full request/response details for auditing
- Log files rotate at 5 MB with up to 3 backups

Example log entry:

```
[2026-06-01 12:00:00,123] [DEBUG   ] [bot.client          ] API POST /fapi/v1/order (attempt 1/3) params={'symbol': 'BTCUSDT', 'side': 'BUY', 'type': 'MARKET', 'quantity': 0.001, 'timestamp': 1748765400123}
[2026-06-01 12:00:00,456] [INFO    ] [bot.client          ] Order placed — orderId=12345678 status=FILLED
```

## Assumptions & Design Decisions

1. **Direct REST calls over `python-binance`**: Using `httpx` gives full control over signing, error handling, retry logic, and logging — no hidden behaviour from a third-party wrapper.

2. **Testnet only**: The base URL is hardcoded to `https://testnet.binancefuture.com`. This is intentional to prevent accidental real trades. To use production, you would need to change `BASE_URL` in `bot/client.py`.

3. **No automatic quantity/price adjustment**: The bot does not auto-adjust quantity or price to match the exchange's step size / tick size. Use `python cli.py info --symbol BTCUSDT` to check the allowed precision before placing orders.

4. **STOP_LIMIT maps to Binance's `STOP` order type**: Binance Futures uses `STOP` as the order type for stop-limit orders (a limit order triggered by a stop price). The CLI accepts `STOP_LIMIT` for clarity and maps it internally.

5. **Retry only on network errors**: Transient network failures (timeouts, connection resets) are retried up to 3 times with exponential backoff. API-level errors (e.g., insufficient balance, invalid parameters) are not retried.

6. **Credentials from environment**: API keys are read from environment variables or a `.env` file. They are never logged or printed.

## Error Handling

| Scenario | Behaviour |
|---|---|
| Invalid CLI input | Coloured error message + exit code 1 |
| Missing API credentials | Clear message pointing to `.env` setup |
| Binance API error (4xx) | Shows error code and message from Binance |
| Network failure | Retries 3× with backoff, then shows failure message |
| Unknown symbol | Error from Binance API with descriptive message |

## Requirements

See [requirements.txt](requirements.txt):

- `httpx` — async-capable HTTP client
- `typer[all]` — CLI framework with shell completion
- `python-dotenv` — load `.env` files
- `rich` — terminal formatting (tables, panels, colours)
