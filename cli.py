#!/usr/bin/env python3
"""CLI entry point for the Binance Futures Testnet Trading Bot.

Usage examples
--------------
  # Market order
  python cli.py order --symbol BTCUSDT --side BUY --type MARKET --quantity 0.001

  # Limit order
  python cli.py order --symbol BTCUSDT --side SELL --type LIMIT --quantity 0.001 --price 100000

  # Stop-Limit order (bonus)
  python cli.py order --symbol ETHUSDT --side SELL --type STOP_LIMIT --quantity 0.01 \\
      --price 2400 --stop-price 2450

  # Check account balances
  python cli.py balance

  # Symbol trading rules
  python cli.py info --symbol BTCUSDT
"""

from __future__ import annotations

import logging
import os
import sys
from typing import Optional

# Fix Windows console encoding — must happen before any Rich output
if sys.platform == "win32":
    os.environ.setdefault("PYTHONIOENCODING", "utf-8")
    try:
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        sys.stderr.reconfigure(encoding="utf-8", errors="replace")
    except Exception:
        pass

import typer
from rich import print as rprint
from rich.panel import Panel
from rich.table import Table

from bot.client import BinanceClient, BinanceClientError
from bot.logging_config import setup_logging
from bot.orders import place_limit_order, place_market_order, place_stop_limit_order
from bot.validators import (
    validate_order_type,
    validate_price,
    validate_quantity,
    validate_side,
    validate_stop_price,
    validate_symbol,
)

app = typer.Typer(
    name="trading-bot",
    help="Binance Futures Testnet Trading Bot — place MARKET, LIMIT, and STOP_LIMIT orders.",
    add_completion=False,
    rich_markup_mode="rich",
)

logger = logging.getLogger(__name__)


# ------------------------------------------------------------------
# Helpers
# ------------------------------------------------------------------


def _order_summary_panel(
    symbol: str,
    side: str,
    order_type: str,
    quantity: float,
    price: Optional[float],
    stop_price: Optional[float],
) -> Panel:
    """Build a Rich Panel summarising the order request."""
    table = Table(show_header=False, box=None, padding=(0, 2))
    table.add_column("Field", style="bold cyan")
    table.add_column("Value")
    table.add_row("Symbol", symbol)
    table.add_row("Side", f"[green]{side}[/green]" if side == "BUY" else f"[red]{side}[/red]")
    table.add_row("Type", order_type)
    table.add_row("Quantity", str(quantity))
    if price is not None:
        table.add_row("Price", str(price))
    if stop_price is not None:
        table.add_row("Stop Price", str(stop_price))
    return Panel(table, title="[bold]Order Request[/bold]", border_style="blue")


def _order_result_table(result: dict) -> Table:
    """Build a Rich Table from the order result dict."""
    table = Table(title="Order Response", show_lines=True)
    table.add_column("Field", style="bold cyan", min_width=14)
    table.add_column("Value", style="white")
    for key, value in result.items():
        if value is not None:
            table.add_row(key, str(value))
    return table


# ------------------------------------------------------------------
# Commands
# ------------------------------------------------------------------


@app.command()
def order(
    symbol: str = typer.Option(..., "--symbol", "-s", help="Trading pair (e.g. BTCUSDT)"),
    side: str = typer.Option(..., "--side", help="Order side: BUY or SELL"),
    order_type: str = typer.Option(..., "--type", "-t", help="Order type: MARKET, LIMIT, or STOP_LIMIT"),
    quantity: float = typer.Option(..., "--quantity", "-q", help="Order quantity"),
    price: Optional[float] = typer.Option(None, "--price", "-p", help="Limit price (required for LIMIT / STOP_LIMIT)"),
    stop_price: Optional[float] = typer.Option(None, "--stop-price", help="Stop price (required for STOP_LIMIT)"),
    yes: bool = typer.Option(False, "--yes", "-y", help="Skip confirmation prompt"),
) -> None:
    """Place an order on Binance Futures Testnet."""
    setup_logging()

    # --- Validate inputs ---
    try:
        symbol = validate_symbol(symbol)
        side = validate_side(side)
        order_type = validate_order_type(order_type)
        validate_quantity(quantity)
        validate_price(price, order_type)
        validate_stop_price(stop_price, order_type)
    except ValueError as exc:
        rprint(f"[bold red][X] Validation error:[/bold red] {exc}")
        logger.error("Validation failed: %s", exc)
        raise typer.Exit(code=1)

    # --- Show summary and confirm ---
    rprint(_order_summary_panel(symbol, side, order_type, quantity, price, stop_price))

    if not yes:
        confirm = typer.confirm("Place this order?", default=False)
        if not confirm:
            rprint("[yellow][!] Order cancelled by user.[/yellow]")
            raise typer.Exit()

    # --- Place order ---
    try:
        client = BinanceClient()

        if order_type == "MARKET":
            result = place_market_order(client, symbol, side, quantity)
        elif order_type == "LIMIT":
            assert price is not None  # guaranteed by validator
            result = place_limit_order(client, symbol, side, quantity, price)
        elif order_type == "STOP_LIMIT":
            assert price is not None and stop_price is not None
            result = place_stop_limit_order(client, symbol, side, quantity, price, stop_price)
        else:
            rprint(f"[bold red][X] Unsupported order type: {order_type}[/bold red]")
            raise typer.Exit(code=1)

        rprint()
        rprint(_order_result_table(result))
        rprint()

        status = result.get("status", "UNKNOWN")
        algo_id = result.get("algoId")
        success = result.get("success")

        if algo_id is not None:
            rprint(f"[bold green][OK] Algo order placed successfully! (algoId: {algo_id})[/bold green]")
        elif success is True:
            rprint("[bold green][OK] Order placed successfully![/bold green]")
        elif status in ("NEW", "FILLED", "PARTIALLY_FILLED"):
            rprint(f"[bold green][OK] Order placed successfully! (status: {status})[/bold green]")
        elif success is False:
            rprint(f"[bold red][X] Algo order failed: {result.get('msg', 'unknown error')}[/bold red]")
        else:
            rprint(f"[bold yellow][!] Order returned status: {status}[/bold yellow]")

        client.close()

    except BinanceClientError as exc:
        rprint(f"[bold red][X] Binance API error:[/bold red] {exc}")
        logger.error("API error: %s", exc)
        raise typer.Exit(code=1)
    except ConnectionError as exc:
        rprint(f"[bold red][X] Network error:[/bold red] {exc}")
        logger.error("Network error: %s", exc)
        raise typer.Exit(code=1)
    except ValueError as exc:
        rprint(f"[bold red][X] Configuration error:[/bold red] {exc}")
        logger.error("Config error: %s", exc)
        raise typer.Exit(code=1)


@app.command()
def balance() -> None:
    """Show non-zero account balances on Binance Futures Testnet."""
    setup_logging()

    try:
        client = BinanceClient()
        balances = client.get_balance()
        client.close()
    except (BinanceClientError, ConnectionError, ValueError) as exc:
        rprint(f"[bold red][X] Error:[/bold red] {exc}")
        logger.error("Balance check failed: %s", exc)
        raise typer.Exit(code=1)

    if not balances:
        rprint("[yellow]No non-zero balances found.[/yellow]")
        return

    table = Table(title="Account Balances")
    table.add_column("Asset", style="bold cyan")
    table.add_column("Wallet Balance", justify="right")
    table.add_column("Available Balance", justify="right")

    for b in balances:
        table.add_row(b["asset"], b["walletBalance"], b["availableBalance"])

    rprint(table)


@app.command()
def info(
    symbol: str = typer.Option(..., "--symbol", "-s", help="Trading pair to look up"),
) -> None:
    """Show trading rules for a symbol on Binance Futures Testnet."""
    setup_logging()

    try:
        symbol = validate_symbol(symbol)
        client = BinanceClient()
        sym_info = client.get_symbol_info(symbol)
        client.close()
    except (BinanceClientError, ConnectionError, ValueError) as exc:
        rprint(f"[bold red][X] Error:[/bold red] {exc}")
        logger.error("Info lookup failed: %s", exc)
        raise typer.Exit(code=1)

    if not sym_info:
        rprint(f"[bold red][X] Symbol '{symbol}' not found on the exchange.[/bold red]")
        raise typer.Exit(code=1)

    table = Table(title=f"{symbol} -- Trading Rules")
    table.add_column("Filter", style="bold cyan")
    table.add_column("Details", style="white")

    table.add_row("Status", sym_info.get("status", "-"))
    table.add_row("Base Asset", sym_info.get("baseAsset", "-"))
    table.add_row("Quote Asset", sym_info.get("quoteAsset", "-"))
    table.add_row("Price Precision", str(sym_info.get("pricePrecision", "-")))
    table.add_row("Quantity Precision", str(sym_info.get("quantityPrecision", "-")))

    for f in sym_info.get("filters", []):
        filter_type = f.get("filterType", "")
        if filter_type == "PRICE_FILTER":
            table.add_row("Min Price", f.get("minPrice", "-"))
            table.add_row("Max Price", f.get("maxPrice", "-"))
            table.add_row("Tick Size", f.get("tickSize", "-"))
        elif filter_type == "LOT_SIZE":
            table.add_row("Min Qty", f.get("minQty", "-"))
            table.add_row("Max Qty", f.get("maxQty", "-"))
            table.add_row("Step Size", f.get("stepSize", "-"))

    rprint(table)


if __name__ == "__main__":
    app()
